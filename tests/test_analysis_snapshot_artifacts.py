import pytest
from analysis_snapshot_fixtures import (
    SECRET,
    add_source,
    backfill_facts,
    live_facts,
    memory_db,
    seed_s1,
    seed_s2,
    upload_live_facts,
)
from pydantic import ValidationError
from tracking_artifact_fixtures import LIVE_KEY

from setlister.db.models import SourceLoudnessRecord, SourceStatus
from setlister.pipeline.analysis_snapshot import (
    AnalysisSnapshot,
    read_analysis_snapshot,
    snapshot_artifact_facts,
)
from setlister.tracking.artifacts import build_artifact_bundle, decide_artifact_missing
from setlister.tracking.payload import build_run_payload

pytestmark = pytest.mark.unit


@pytest.fixture
def s1() -> AnalysisSnapshot:
    with memory_db() as (_, session, uid):
        snapshot = read_analysis_snapshot(session, seed_s1(session, uid))
        assert snapshot is not None
        return snapshot


@pytest.fixture
def s2() -> AnalysisSnapshot:
    with memory_db() as (_, session, uid):
        snapshot = read_analysis_snapshot(session, seed_s2(session, uid))
        assert snapshot is not None
        return snapshot


def test_artifact_missing_parts_follow_104(s1: AnalysisSnapshot, s2: AnalysisSnapshot) -> None:
    wall = "plots/distributions.svg#chunk_wall"
    for snapshot, analysis, expected in (
        (s1, live_facts(s1), {wall: "not_measured"}),
        (s1, backfill_facts(s1), {wall: "not_recorded_at_analysis_time"}),
        (
            s2,
            upload_live_facts(s2),
            {
                "loudness.json": "no_values",
                wall: "not_measured",
                "plots/label_timeline.svg": "duration_missing",
                "plots/waveform.svg": "no_values",
            },
        ),
    ):
        facts = snapshot_artifact_facts(snapshot, analysis, analysis_key=LIVE_KEY)
        assert decide_artifact_missing(facts, build_run_payload(analysis)) == expected


def test_rows_and_histogram_come_from_the_snapshot(s1: AnalysisSnapshot, s2: AnalysisSnapshot) -> None:
    facts = snapshot_artifact_facts(s1, live_facts(s1), analysis_key=LIVE_KEY)
    assert facts.analysis_key == LIVE_KEY
    assert facts.tracks == s1.tracks
    assert facts.loudness == s1.loudness
    assert len(facts.segments) == 8
    for row, span in zip(facts.segments, s1.segments, strict=True):
        assert type(row.label) is str
        assert (row.start_seconds, row.end_seconds, row.label, row.confidence, row.model) == (
            span.start,
            span.end,
            span.label.value,
            span.confidence,
            span.model,
        )
    histogram = facts.singing_score_histogram
    assert histogram is not None and histogram.missing == 0
    assert histogram.counts == tuple(int(i in (8, 18)) for i in range(20))
    empty = snapshot_artifact_facts(s2, upload_live_facts(s2), analysis_key=LIVE_KEY).singing_score_histogram
    assert empty is not None and empty.missing == 0
    assert empty.counts == (0,) * 20


def test_bundle_carries_no_private_text(s1: AnalysisSnapshot) -> None:
    bundle = build_artifact_bundle(snapshot_artifact_facts(s1, live_facts(s1), analysis_key=LIVE_KEY))
    assert len(bundle.files) == 11
    assert all(SECRET.encode() not in file.data for file in bundle.files)


def test_out_of_range_loudness_blocks_only_the_artifact() -> None:
    with memory_db() as (_, session, uid):
        sid = add_source(session, uid, SourceStatus.DONE, None, 2.0)
        session.add(SourceLoudnessRecord(source_id=sid, values=[50, 101]))
        session.commit()
        snapshot = read_analysis_snapshot(session, sid)
        assert snapshot is not None
    analysis = live_facts(snapshot)
    metrics = {m.key: m.value for m in build_run_payload(analysis).record.metrics}
    assert metrics["loudness.values"] == 2
    with pytest.raises(ValidationError) as exc:
        snapshot_artifact_facts(snapshot, analysis, analysis_key=LIVE_KEY)
    assert "101" not in str(exc.value)


def test_invalid_analysis_key_is_refused(s1: AnalysisSnapshot) -> None:
    with pytest.raises(ValidationError):
        snapshot_artifact_facts(s1, live_facts(s1), analysis_key="not-a-key")
