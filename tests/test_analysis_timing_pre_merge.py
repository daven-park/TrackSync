from unittest.mock import patch

import pytest
from analysis_snapshot_fixtures import capture_sql
from analysis_timing_fixtures import (
    SECRET,
    UP_WALL,
    InlineExecutor,
    add_queued_source,
    chunk_plan,
    pipeline_db,
    ticking,
    two_chunk_processor,
)
from sqlalchemy import select

from setlister.db.models import Platform, SegmentLabel, SegmentRecord, SourceRecord, SourceStatus
from setlister.ingest import pipeline as pipeline_module
from setlister.ingest.pipeline import AnalysisTimer, process_upload_job
from setlister.segmentation import store
from setlister.segmentation.spans import SegmentSpan

pytestmark = pytest.mark.unit


@pytest.fixture(autouse=True)
def isolated_pipeline(monkeypatch, tmp_path):
    monkeypatch.setattr(pipeline_module, "DATA_ROOT", tmp_path)
    monkeypatch.setattr(pipeline_module, "CHUNK_EXECUTOR_FACTORY", InlineExecutor)
    with (
        patch.object(pipeline_module, "extract_and_chunk", return_value=chunk_plan(tmp_path)),
        patch("setlister.ingest.orchestrator.as_completed", iter),
    ):
        yield


def upload(timer):
    with pipeline_db() as (engine, session, user):
        sid = add_queued_source(session, user, Platform.UPLOAD)
        sql = capture_sql(engine)
        process_upload_job(session, sid, SECRET, processor=two_chunk_processor, timer=timer)
        statements = tuple(sql)
        assert session.get(SourceRecord, sid).status == SourceStatus.DONE
        assert session.execute(select(SegmentRecord.start_time, SegmentRecord.end_time)).all() == [(0, 20)]
        return statements


def test_pre_merge_is_the_merge_input():
    timer = AnalysisTimer(wall_ms=ticking(*UP_WALL))
    with patch.object(store, "merge_segments", wraps=store.merge_segments) as merge:
        upload(timer)
    expected = tuple(
        SegmentSpan(start=start, end=end, label=SegmentLabel.SINGING, confidence=confidence, model="panns@1")
        for start, end, confidence in [(0, 5, 0.3), (8, 15, 0.8), (13, 20, 0.8)]
    )
    merge.assert_called_once_with(list(expected))
    assert timer.timing().pre_merge == expected

    failed = AnalysisTimer(wall_ms=ticking(*UP_WALL))
    with (
        patch.object(pipeline_module, "extract_and_chunk", side_effect=RuntimeError),
        pytest.raises(RuntimeError),
    ):
        upload(failed)
    assert failed.timing().pre_merge is None


def test_pre_merge_adds_one_select_without_private_columns():
    plain = upload(None)
    timed = upload(AnalysisTimer(wall_ms=ticking(*UP_WALL)))
    index = next(i for i, sql in enumerate(plain) if sql.startswith("SELECT") and "FROM segments" in sql)
    assert len(timed) == len(plain) + 1
    assert timed[:index] + timed[index + 1 :] == plain
    extra = timed[index].lower()
    assert extra.startswith("select segments.start_time") and "from segments" in extra
    assert "order by segments.start_time, segments.id" in extra
    for column in ("audio_path", "title", "source_url", "channel_name", "note", "artist"):
        assert column not in extra


@pytest.mark.parametrize("target", ["_read_pre_merge", "SegmentSpan"])
def test_pre_merge_failure_is_none_and_the_job_finishes(target, caplog):
    timer = AnalysisTimer(wall_ms=ticking(*UP_WALL))
    with patch.object(pipeline_module, target, side_effect=RuntimeError()):
        upload(timer)
    assert timer.timing().pre_merge is None
    assert timer.timing().terminal_ms == UP_WALL[-1]
    assert caplog.messages == ["Analysis timing skipped pre_merge for source 1"]
    assert caplog.records[0].levelname == "WARNING"
    assert caplog.records[0].exc_info is None


def test_untimed_finalize_reads_nothing_extra():
    sql = upload(None)
    reads = [s for s in sql if s.startswith("SELECT") and "FROM segments" in s]
    assert len(reads) == 1
    assert reads[0].startswith("SELECT segments.id")
