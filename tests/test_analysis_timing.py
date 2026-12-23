from unittest.mock import Mock, patch

import pytest
from analysis_snapshot_fixtures import capture_sql
from analysis_timing_fixtures import (
    SECRET,
    T0,
    UP_WALL,
    YT_WALL,
    InlineExecutor,
    add_queued_source,
    chunk_plan,
    pipeline_db,
    ticking,
    two_chunk_processor,
)
from sqlalchemy import event, select

from setlister.db.models import ChunkRecord, Platform, SegmentRecord, SourceRecord, SourceStatus, TrackRecord
from setlister.ingest import pipeline as pipeline_module
from setlister.ingest.pipeline import process_upload_job, process_youtube_job

pytestmark = pytest.mark.unit


@pytest.fixture(autouse=True)
def isolated_pipeline(monkeypatch, tmp_path):
    monkeypatch.setattr(pipeline_module, "DATA_ROOT", tmp_path)
    monkeypatch.setattr(pipeline_module, "CHUNK_EXECUTOR_FACTORY", InlineExecutor)
    with (
        patch.object(pipeline_module, "download_youtube_audio", return_value=tmp_path / SECRET),
        patch.object(pipeline_module, "extract_and_chunk", return_value=chunk_plan(tmp_path)),
    ):
        yield


def stages(timer):
    t = timer.timing()
    assert timer.timing() == t
    return (
        t.download_started_ms,
        t.extract_started_ms,
        t.segmenting_started_ms,
        t.finalize_started_ms,
        t.terminal_ms,
    )


def test_youtube_run_records_each_stage_after_its_commit():
    with pipeline_db() as (_, session, user):
        sid = add_queued_source(session, user, Platform.YOUTUBE)
        source = session.get(SourceRecord, sid)
        committed = []

        @event.listens_for(session, "after_commit")
        def record_status(_):
            # Chunk-only commits can leave the source expired. Never refresh it here.
            if "status" in vars(source):
                committed.append(source.status)

        observed = []
        tick = ticking(*YT_WALL)

        def clock():
            observed.append(committed[-1])
            return tick()

        timer = pipeline_module.AnalysisTimer(wall_ms=clock)
        process_youtube_job(session, sid, SECRET, processor=two_chunk_processor, timer=timer)
        assert stages(timer) == YT_WALL
        assert observed == [
            SourceStatus.DOWNLOADING,
            SourceStatus.EXTRACTING_AUDIO,
            SourceStatus.SEGMENTING,
            SourceStatus.SEGMENTING,
            SourceStatus.DONE,
        ]
        assert source.status == SourceStatus.DONE


def upload(timer, processor=two_chunk_processor):
    with pipeline_db() as (engine, session, user):
        sid = add_queued_source(session, user, Platform.UPLOAD)
        sql = capture_sql(engine)
        process_upload_job(session, sid, SECRET, processor=processor, timer=timer)
        statements = tuple(sql)
        assert session.get(SourceRecord, sid).status == SourceStatus.DONE
        rows = []
        for model in (SourceRecord, ChunkRecord, SegmentRecord, TrackRecord):
            columns = [c for c in model.__table__.columns if c.name not in {"created_at", "updated_at"}]
            rows.append(
                session.execute(select(*columns).order_by(*model.__table__.primary_key.columns)).all()
            )
        return statements, rows


def test_upload_run_has_no_download_stage():
    timer = pipeline_module.AnalysisTimer(wall_ms=ticking(*UP_WALL))
    upload(timer)
    assert stages(timer) == (None, *UP_WALL)


@pytest.mark.parametrize(
    ("target", "expected"),
    [
        ("download_youtube_audio", (YT_WALL[0], None, None, None, T0 + 65000)),
        ("extract_and_chunk", (None, UP_WALL[0], None, None, T0 + 31000)),
        ("merge_stored_segments", (None, *UP_WALL[:3], T0 + 85000)),
    ],
)
def test_failures_end_at_the_failed_commit(target, expected):
    youtube = target == "download_youtube_audio"
    run = process_youtube_job if youtube else process_upload_job
    timer = pipeline_module.AnalysisTimer(wall_ms=ticking(*(v for v in expected if v is not None)))
    for measurement in (None, timer):
        with (
            pipeline_db() as (_, session, user),
            patch.object(pipeline_module, target, side_effect=RuntimeError),
        ):
            sid = add_queued_source(session, user, Platform.YOUTUBE if youtube else Platform.UPLOAD)
            with pytest.raises(RuntimeError):
                run(session, sid, SECRET, processor=two_chunk_processor, timer=measurement)
            assert session.get(SourceRecord, sid).status == SourceStatus.FAILED
    assert stages(timer) == expected
    if target == "extract_and_chunk":
        assert timer.timing().chunk_seconds is None


def test_terminal_is_the_last_terminal_commit():
    timer = pipeline_module.AnalysisTimer(wall_ms=ticking(*UP_WALL, T0 + 95000))
    with (
        pipeline_db() as (_, session, user),
        patch.object(pipeline_module, "remove_source_dir", side_effect=[OSError(), None]) as remove,
    ):
        sid = add_queued_source(session, user, Platform.UPLOAD)
        with pytest.raises(OSError):
            process_upload_job(session, sid, SECRET, processor=two_chunk_processor, timer=timer)
        assert remove.call_count == 2
        assert session.get(SourceRecord, sid).status == SourceStatus.FAILED
        assert stages(timer) == (None, *UP_WALL[:3], T0 + 95000)


def test_clock_failure_leaves_the_job_unchanged(caplog):
    timer = pipeline_module.AnalysisTimer(wall_ms=ticking(UP_WALL[0], RuntimeError(SECRET), *UP_WALL[2:]))
    assert upload(timer)[1] == upload(None)[1]
    assert stages(timer) == (None, UP_WALL[0], None, *UP_WALL[2:])
    assert caplog.messages == ["Analysis timing skipped segmenting for source 1"]
    assert caplog.records[0].levelname == "WARNING"
    assert caplog.records[0].exc_info is None
    assert SECRET not in caplog.text
    assert SECRET not in repr(timer.timing())


def test_untimed_run_is_unchanged():
    # Both futures are already done. Fix their tie order for exact INSERT sequence comparison.
    with patch("setlister.ingest.orchestrator.as_completed", iter):
        plain, rows = upload(None)
        timed, timed_rows = upload(pipeline_module.AnalysisTimer(wall_ms=ticking(*UP_WALL)))
    assert timed_rows == rows
    index = next(i for i, sql in enumerate(plain) if sql.startswith("SELECT") and "FROM segments" in sql)
    assert timed[index].startswith("SELECT segments.start_time")
    assert timed[:index] + timed[index + 1 :] == plain


@pytest.mark.parametrize(
    ("processor", "name", "stub"),
    [
        (two_chunk_processor, "analysis_timing_fixtures.two_chunk_processor", False),
        (pipeline_module.stub_processor, "setlister.ingest.orchestrator.stub_processor", True),
        (Mock(return_value=[]), None, False),
    ],
)
def test_classifier_identity(processor, name, stub):
    with patch.object(pipeline_module.time, "time_ns", return_value=T0 * 1000000 + 999999):
        timer = pipeline_module.AnalysisTimer()
        upload(timer, processor)
    assert timer.timing().classifier == name
    assert timer.timing().classifier_is_stub is stub
    assert timer.timing().terminal_ms == T0


def test_bad_classifier_metadata_and_terminal_clock_are_isolated(caplog):
    class Processor:
        def __getattribute__(self, name):
            if name == "__module__":
                raise RuntimeError(SECRET)
            return super().__getattribute__(name)

        def __call__(self, path):
            return two_chunk_processor(path)

    timer = pipeline_module.AnalysisTimer(wall_ms=ticking(*UP_WALL[:3], RuntimeError(SECRET)))
    upload(timer, Processor())
    assert stages(timer) == (None, *UP_WALL[:3], None)
    assert caplog.messages == [
        "Analysis timing skipped begin for source 1",
        "Analysis timing skipped terminal for source 1",
    ]
