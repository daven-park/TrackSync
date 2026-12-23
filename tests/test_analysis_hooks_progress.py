from unittest.mock import Mock, patch

import pytest
from analysis_hooks_fixtures import (
    MONO,
    SECRET,
    UP_HOOK_WALL,
    UP_WALL,
    YT_HOOK_WALL,
    InlineExecutor,
    RecordedHooks,
    add_queued_source,
    chunk_plan,
    pipeline_db,
    rows_after_upload,
    ticking,
    two_chunk_processor,
    upload_events,
)
from sqlalchemy import select
from sqlalchemy.orm import Session

from setlister.db.models import ChunkRecord, ChunkStatus, Platform, SourceRecord, SourceStatus
from setlister.ingest import pipeline

pytestmark = pytest.mark.unit


@pytest.fixture(autouse=True)
def isolated_pipeline(monkeypatch, tmp_path):
    monkeypatch.setattr(pipeline, "DATA_ROOT", tmp_path)
    monkeypatch.setattr(pipeline, "CHUNK_EXECUTOR_FACTORY", InlineExecutor)
    monkeypatch.setattr(pipeline, "ANALYSIS_HOOKS", None)
    with (
        patch.object(pipeline, "extract_and_chunk", return_value=chunk_plan(tmp_path)),
        patch.object(pipeline, "download_youtube_audio", return_value=tmp_path / SECRET),
        patch("setlister.ingest.orchestrator.as_completed", iter),
    ):
        yield
    assert not pipeline._ACTIVITY._active


def measured(recorded, wall=UP_HOOK_WALL, mono=MONO):
    return pipeline.AnalysisTimer(wall_ms=ticking(*wall), monotonic_ns=ticking(*mono), hooks=recorded.hooks())


@pytest.mark.parametrize("youtube", [True, False])
def test_started_once_after_the_first_stage_commit(youtube):
    with pipeline_db() as (engine, session, user):
        sid = add_queued_source(session, user, Platform.YOUTUBE if youtube else Platform.UPLOAD)
        observed = []

        def observe(event):
            if event == "started":
                with Session(engine) as other:
                    observed.append((session.in_transaction(), other.get(SourceRecord, sid).status))

        recorded = RecordedHooks(observe)
        wall = YT_HOOK_WALL if youtube else UP_HOOK_WALL
        timer = measured(recorded, wall)
        process = pipeline.process_youtube_job if youtube else pipeline.process_upload_job
        process(session, sid, SECRET, processor=two_chunk_processor, timer=timer)
        assert observed == [(False, SourceStatus.DOWNLOADING if youtube else SourceStatus.EXTRACTING_AUDIO)]
        assert recorded.events == [
            ("started", sid, wall[0], None),
            ("progress", sid, 2, wall[-3]),
            ("finished", sid, None, None),
        ]
        timing = timer.timing()
        assert (timing.download_started_ms if youtube else timing.extract_started_ms) == wall[0]
        assert timing.finalize_started_ms == wall[-2]


def test_progress_after_the_chunk_commit_counts_done_chunks():
    with pipeline_db() as (engine, session, user):
        sid = add_queued_source(session, user, Platform.UPLOAD)
        observed = []

        def observe(event):
            if event == "progress":
                with Session(engine) as other:
                    observed.append(
                        (
                            session.in_transaction(),
                            other.get(SourceRecord, sid).status,
                            other.scalars(select(ChunkRecord.status)).all(),
                            timer.timing().finalize_started_ms,
                        )
                    )

        recorded = RecordedHooks(observe)
        timer = measured(recorded)
        pipeline.process_upload_job(session, sid, SECRET, processor=two_chunk_processor, timer=timer)
        assert observed == [(False, SourceStatus.SEGMENTING, [ChunkStatus.DONE] * 2, None)]
        assert recorded.events == upload_events(sid)


@pytest.mark.parametrize("index,step", [(0, "extract"), (2, "progress")])
def test_unmeasured_start_or_progress_is_skipped(index, step, caplog):
    wall = list(UP_HOOK_WALL)
    wall[index] = RuntimeError(SECRET)
    recorded = RecordedHooks()
    rows_after_upload(measured(recorded, wall))
    expected = upload_events(1)
    del expected[index // 2]
    assert recorded.events == expected
    assert caplog.messages == [f"Analysis timing skipped {step} for source 1"]


def test_chunk_count_survives_a_failed_chunk_clock():
    recorded = RecordedHooks()
    timer = measured(recorded, mono=(RuntimeError(), 12_500_000_000, 20_000_000_000))
    rows_after_upload(timer)
    assert timer.timing().chunk_wall_seconds is None
    assert recorded.events == upload_events(1)


def test_callback_failures_do_not_stop_the_next(caplog):
    def fail(event):
        if event != "finished":
            raise RuntimeError(SECRET)

    recorded = RecordedHooks(fail)
    assert rows_after_upload(measured(recorded)) == rows_after_upload(
        pipeline.AnalysisTimer(wall_ms=ticking(*UP_WALL), monotonic_ns=ticking(*MONO))
    )
    assert recorded.events == upload_events(1)
    assert caplog.messages == [
        f"Analysis hook skipped {step} for source 1" for step in ("started", "progress")
    ]
    assert all(r.exc_info is None and r.levelname == "WARNING" for r in caplog.records)
    assert SECRET not in caplog.text


def test_hooked_run_issues_the_same_sql():
    recorded = RecordedHooks()
    baseline = pipeline.AnalysisTimer(wall_ms=ticking(*UP_WALL), monotonic_ns=ticking(*MONO))
    assert rows_after_upload(measured(recorded)) == rows_after_upload(baseline)
    assert recorded.events == upload_events(1)


def test_failed_future_inspection_does_not_lose_chunk_time(caplog):
    timer = measured(RecordedHooks())
    future = Mock()
    future.add_done_callback.side_effect = lambda callback: callback(future)
    future.cancelled.return_value = False
    future.exception.side_effect = RuntimeError(SECRET)
    inner = Mock()
    inner.submit.return_value = future
    timer._executor_factory(lambda: inner)().submit(lambda: None)
    assert timer.timing().chunk_wall_seconds is not None
    assert caplog.messages == ["Analysis timing skipped chunk_wall for source None"]
