from datetime import datetime, timedelta, timezone

import pytest
from analysis_snapshot_fixtures import (
    CREATED,
    SECRET,
    T0,
    add_source,
    backfill_facts,
    live_facts,
    memory_db,
    seed_s1,
    seed_s2,
    upload_live_facts,
)
from pydantic import ValidationError

from setlister.db.models import SegmentLabel, SegmentRecord, SourceStatus
from setlister.pipeline.analysis_snapshot import (
    AnalysisSnapshot,
    UnmergedSegmentsError,
    epoch_ms,
    read_analysis_snapshot,
)
from setlister.tracking.payload import build_run_payload

pytestmark = pytest.mark.unit

UNSTORED = {
    "classifier.checkpoint_sha256",
    "threshold.singing",
    "threshold.speech",
    "smooth_seconds",
    "merge_gap_seconds",
    "min_candidate_seconds",
    "chunk_seconds",
    "chunk_overlap_seconds",
    "chunk_workers",
    "device",
    "recognition.mode",
    "recognition.model",
    "recognition.top_k",
    "catalog",
    "recognition.runtime",
    "time.queue_seconds",
    "time.download_seconds",
    "time.extract_seconds",
    "time.segmenting_seconds",
    "time.finalize_seconds",
    "time.wall_seconds",
    "time.speed_x",
    "chunks.wall",
    "recovery.restarts",
    "chunks.retries",
    "resource",
    "seg.pre_merge",
    "recognition.candidates",
    "recognition.counts",
    "recognition.window",
    "recognition.load_seconds",
    "recognition.memory_mib_after_load",
}


@pytest.fixture
def s1() -> AnalysisSnapshot:
    with memory_db() as (_, session, uid):
        snapshot = read_analysis_snapshot(session, seed_s1(session, uid))
        assert snapshot is not None
        return snapshot


def test_live_s1_payload_marks_unstored_measurements_not_measured(s1: AnalysisSnapshot) -> None:
    facts = live_facts(s1)
    assert facts.tracks.candidate_scores == (0.42, 0.9)
    payload = build_run_payload(facts)
    assert payload.missing == dict.fromkeys(UNSTORED, "not_measured")
    assert payload.record.params == {"classifier.model": "panns@1"}
    assert len(payload.record.tags) == 39
    assert len(payload.record.metrics) == 66
    metrics = {m.key: m.value for m in payload.record.metrics}
    expected = {
        "media.duration_seconds": 25.4,
        "chunks.total": 2,
        "chunks.done": 1,
        "chunks.failed": 1,
        "chunks.other": 0,
        "tracks.candidates": 2,
        "tracks.auto_titled": 0,
        "tracks.with_suggestions": 1,
        "suggestions.total": 3,
        "score.singing.count": 2,
        "score.singing.null_count": 0,
        "loudness.values": 26,
        "seg_loudness_delta": 0,
    }
    for key, value in expected.items():
        assert metrics[key] == value
    for key, value in {
        "seg_failed_chunk_s": 10.4,
        "seg_processed_unclassified_s": 1.5,
        "seg_covered_s": 23.9,
        "score.singing.p50": 0.66,
    }.items():
        assert metrics[key] == pytest.approx(value, abs=1e-9, rel=0)
    assert payload.opening_tags["tracksync.analysis_created_at"] == "2026-01-01T00:00:00.000+00:00"
    assert SECRET not in payload.model_dump_json()


def test_backfill_s1_payload_has_the_same_values_and_backfill_reasons(s1: AnalysisSnapshot) -> None:
    payload = build_run_payload(backfill_facts(s1))
    assert payload.missing == dict.fromkeys(UNSTORED, "not_recorded_at_analysis_time")
    assert payload.record.metrics == build_run_payload(live_facts(s1)).record.metrics
    assert payload.record.tags["tracksync.terminal_at_source"] == "sources.updated_at"
    assert payload.record.tags["tracksync.analysis_terminal_at"] == "2026-01-01T00:04:30.000+00:00"
    assert SECRET not in payload.model_dump_json()


def test_upload_failure_payload_missing_reasons() -> None:
    with memory_db() as (_, session, uid):
        snapshot = read_analysis_snapshot(session, seed_s2(session, uid))
        assert snapshot is not None
    payload = build_run_payload(upload_live_facts(snapshot))
    unmeasured = UNSTORED - {"time.download_seconds", "time.speed_x", "seg.pre_merge", "resource"}
    duration = {
        "media.duration_seconds",
        "time.speed_x",
        "seg.range",
        "seg.loudness_delta",
        "seg.failed_chunk",
        "seg.processed_unclassified",
        "seg.pre_merge",
    }
    empty = {
        "classifier.model",
        "loudness.values",
        "score.singing.stats",
        "seg.len.singing",
        "seg.len.humming",
        "seg.len.bgm",
        "seg.len.talk",
    }
    assert len(payload.missing) == 44
    assert payload.missing == {
        **dict.fromkeys(unmeasured, "not_measured"),
        **dict.fromkeys(duration, "duration_missing"),
        **dict.fromkeys(empty, "no_values"),
        "time.download_seconds": "not_applicable",
        "resource": "unavailable_on_platform",
    }
    assert payload.opening_tags["tracksync.platform"] == "upload"
    assert payload.opening_tags["tracksync.git_sha"] == "unknown"
    assert SECRET not in payload.model_dump_json()


def _snapshot_with_segments(rows: list[tuple[int | None, str]]) -> AnalysisSnapshot:
    with memory_db() as (_, session, uid):
        sid = add_source(session, uid, SourceStatus.DONE, None, None)
        for index, model in rows:
            session.add(
                SegmentRecord(
                    source_id=sid,
                    chunk_index=index,
                    start_time=0.0,
                    end_time=1.0,
                    label=SegmentLabel.TALK,
                    model=model,
                )
            )
        session.commit()
        snapshot = read_analysis_snapshot(session, sid)
        assert snapshot is not None
        return snapshot


@pytest.mark.parametrize("indices", [(0,), (0, None)])
def test_unmerged_segments_are_refused(indices: tuple[int | None, ...]) -> None:
    snapshot = _snapshot_with_segments([(index, "panns@1") for index in indices])
    with pytest.raises(UnmergedSegmentsError) as exc:
        live_facts(snapshot)
    assert isinstance(exc.value, ValueError)
    assert str(exc.value) == "stored segments are not a merged result"


def test_structural_violations_raise_validation_error() -> None:
    invalid = _snapshot_with_segments([(None, "PANNs@1.0")])
    with pytest.raises(ValidationError):
        live_facts(invalid)
    excessive = _snapshot_with_segments([(None, f"{letter}@1") for letter in "abcde"])
    with pytest.raises(ValidationError, match="classifier models must be at most 4 distinct ids"):
        live_facts(excessive)


def test_epoch_ms_reads_naive_as_utc_and_drops_sub_milliseconds() -> None:
    assert epoch_ms(CREATED) == T0
    assert epoch_ms(datetime(2026, 1, 1, 9, tzinfo=timezone(timedelta(hours=9)))) == T0
    assert epoch_ms(CREATED.replace(microsecond=999)) == T0
    assert epoch_ms(CREATED.replace(microsecond=123999)) == T0 + 123
