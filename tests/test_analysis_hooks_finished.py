from unittest.mock import patch

import pytest
from analysis_hooks_fixtures import (
    MONO,
    SECRET,
    T0,
    UP_WALL,
    YT_WALL,
    InlineExecutor,
    RecordedHooks,
    add_queued_source,
    capture_sql,
    chunk_plan,
    failing_second_processor,
    pipeline_db,
    ticking,
    two_chunk_processor,
)
from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from setlister.db.models import ChunkRecord, Platform, SegmentRecord, SourceRecord, SourceStatus, TrackRecord
from setlister.ingest import pipeline

pytestmark = pytest.mark.unit


@pytest.fixture(autouse=True)
def isolated_pipeline(monkeypatch, tmp_path):
    monkeypatch.setattr(pipeline, "DATA_ROOT", tmp_path)
    monkeypatch.setattr(pipeline, "CHUNK_EXECUTOR_FACTORY", InlineExecutor)
    monkeypatch.setattr(pipeline, "ANALYSIS_HOOKS", None)
    with patch.object(pipeline, "extract_and_chunk", return_value=chunk_plan(tmp_path)):
        yield
    assert not pipeline._ACTIVITY._active


def measured(recorded=None, wall=UP_WALL):
    return pipeline.AnalysisTimer(
        wall_ms=ticking(*wall), monotonic_ns=ticking(*MONO), hooks=recorded.hooks() if recorded else None
    )


def upload(session, sid, timer, processor=two_chunk_processor):
    pipeline.process_upload_job(session, sid, SECRET, processor=processor, timer=timer)


@pytest.mark.parametrize(
    "processor,status",
    [(two_chunk_processor, SourceStatus.DONE), (failing_second_processor, SourceStatus.PARTIAL)],
)
def test_finished_follows_terminal_commit_and_cleanup(tmp_path, processor, status):
    with pipeline_db() as (engine, session, user):
        sid = add_queued_source(session, user, Platform.UPLOAD)
        folder = tmp_path / str(sid)
        folder.mkdir()
        observed = []

        def observe(event):
            if event == "finished":
                with Session(engine) as other:
                    observed.append(
                        (
                            other.get(SourceRecord, sid).status,
                            folder.exists(),
                            bool(pipeline._ACTIVITY._active),
                        )
                    )

        recorded = RecordedHooks(observe)
        timer = measured(recorded)
        upload(session, sid, timer, processor)
        assert observed == [(status, False, False)]
        timer._finish()
        assert recorded.events == [("finished", sid, None, None)]
        assert recorded.timings == [timer.timing()]
        assert recorded.timings[0].terminal_ms == UP_WALL[-1]


@pytest.mark.parametrize(
    "target,wall",
    [
        ("download_youtube_audio", (YT_WALL[0], T0 + 65000)),
        ("extract_and_chunk", (UP_WALL[0], T0 + 31000)),
        ("merge_stored_segments", (*UP_WALL[:3], T0 + 85000)),
    ],
)
def test_failures_finish_once_before_the_error_propagates(target, wall):
    youtube = target == "download_youtube_audio"
    process = pipeline.process_youtube_job if youtube else pipeline.process_upload_job
    recorded = RecordedHooks()
    for hooks in (None, recorded):
        with (
            pipeline_db() as (_, session, user),
            patch.object(pipeline, target, side_effect=RuntimeError(SECRET)),
        ):
            sid = add_queued_source(session, user, Platform.YOUTUBE if youtube else Platform.UPLOAD)
            timer = measured(hooks, wall)
            with pytest.raises(RuntimeError) as error:
                process(session, sid, SECRET, processor=two_chunk_processor, timer=timer)
            assert type(error.value) is RuntimeError
            assert session.get(SourceRecord, sid).status == SourceStatus.FAILED
            assert recorded.events == ([("finished", sid, None, None)] if hooks else [])
    assert recorded.timings == [timer.timing()]
    assert recorded.timings[0].terminal_ms == wall[-1]


def cleanup_failure(second):
    recorded = RecordedHooks()
    timer = measured(recorded, (*UP_WALL, T0 + 95000))
    with (
        pipeline_db() as (_, session, user),
        patch.object(pipeline, "remove_source_dir", side_effect=[OSError(), second]) as remove,
    ):
        sid = add_queued_source(session, user, Platform.UPLOAD)
        with pytest.raises(OSError):
            upload(session, sid, timer)
        assert remove.call_count == 2
        assert session.get(SourceRecord, sid).status == SourceStatus.FAILED
        return recorded, sid, timer


def test_failed_cleanup_after_terminal_finishes_with_the_recommit():
    recorded, sid, timer = cleanup_failure(None)
    assert recorded.events == [("finished", sid, None, None)]
    assert recorded.timings == [timer.timing()]
    assert recorded.timings[0].terminal_ms == T0 + 95000


def test_failed_final_cleanup_sends_nothing(caplog):
    recorded, _, _ = cleanup_failure(OSError())
    assert recorded.events == []
    assert not caplog.records


def rows_after_upload(timer):
    with pipeline_db() as (engine, session, user):
        sid = add_queued_source(session, user, Platform.UPLOAD)
        sql = capture_sql(engine)
        upload(session, sid, timer)
        statements = tuple(sql)
        assert session.get(SourceRecord, sid).status == SourceStatus.DONE
        rows = []
        for model in (SourceRecord, ChunkRecord, SegmentRecord, TrackRecord):
            columns = [c for c in model.__table__.columns if c.name not in {"created_at", "updated_at"}]
            rows.append(
                session.execute(select(*columns).order_by(*model.__table__.primary_key.columns)).all()
            )
        return statements, rows


def assert_warning(caplog):
    assert caplog.messages == ["Analysis hook skipped finished for source 1"]
    assert caplog.records[0].levelname == "WARNING"
    assert caplog.records[0].exc_info is None
    assert SECRET not in caplog.text


def test_finished_failure_leaves_the_job_unchanged(caplog):
    def fail(event):
        if event == "finished":
            raise RuntimeError(SECRET)

    recorded = RecordedHooks(fail)
    with patch("setlister.ingest.orchestrator.as_completed", iter):
        assert rows_after_upload(measured(recorded)) == rows_after_upload(measured())
    assert recorded.events == [("finished", 1, None, None)]
    assert_warning(caplog)


def test_invalid_timing_skips_finished(caplog):
    recorded = RecordedHooks()
    rows_after_upload(measured(recorded, (*UP_WALL[:-1], -1)))
    assert recorded.events == []
    assert_warning(caplog)
    assert "-1" not in caplog.text


def test_hooks_swapped_mid_job_keep_the_first(monkeypatch):
    first, second = RecordedHooks(), RecordedHooks()
    monkeypatch.setattr(pipeline, "ANALYSIS_HOOKS", first.hooks())

    def swap(path):
        monkeypatch.setattr(pipeline, "ANALYSIS_HOOKS", second.hooks())
        return two_chunk_processor(path)

    with pipeline_db() as (engine, session, user):
        monkeypatch.setattr(pipeline, "SessionLocal", sessionmaker(bind=engine))
        sid = add_queued_source(session, user, Platform.UPLOAD)
        pipeline.run_upload_job(sid, SECRET, processor=swap)
        assert first.events == [("finished", sid, None, None)]
        assert second.events == []


def test_timer_without_hooks_sends_nothing(monkeypatch):
    recorded = RecordedHooks()
    monkeypatch.setattr(pipeline, "ANALYSIS_HOOKS", recorded.hooks())
    timer = measured()
    rows_after_upload(timer)
    assert recorded.events == []
    assert timer.timing().terminal_ms == UP_WALL[-1]
