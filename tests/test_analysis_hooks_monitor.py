import threading
from unittest.mock import ANY, Mock

import pytest
from analysis_hooks_fixtures import (
    SECRET,
    InlineExecutor,
    RecordedHooks,
    add_queued_source,
    chunk_plan,
    pipeline_db,
    run_recording,
    two_chunk_processor,
)
from sqlalchemy.orm import sessionmaker

from setlister.db.models import (
    ChunkRecord,
    ChunkStatus,
    MonitorStopReason,
    NotificationKind,
    NotificationRecord,
    Platform,
    SourceRecord,
    SourceStatus,
    StreamMonitorRecord,
)
from setlister.ingest import monitor, pipeline, resume

pytestmark = pytest.mark.unit


@pytest.fixture(autouse=True)
def recording(monkeypatch, tmp_path):
    monkeypatch.setattr(pipeline, "DATA_ROOT", tmp_path)
    monkeypatch.setattr(pipeline, "CHUNK_EXECUTOR_FACTORY", InlineExecutor)
    monkeypatch.setattr(pipeline, "ANALYSIS_HOOKS", None)
    monkeypatch.setattr(pipeline, "extract_and_chunk", Mock(return_value=chunk_plan(tmp_path)))
    with pipeline_db() as (engine, session, user):
        sessions = sessionmaker(bind=engine)
        monkeypatch.setattr(monitor, "SessionLocal", sessions)
        monkeypatch.setattr(pipeline, "SessionLocal", sessions)
        source = SourceRecord(user_id=user, status=SourceStatus.RECORDING)
        session.add(source)
        session.flush()
        record = StreamMonitorRecord(source_id=source.id, user_id=user)
        session.add(record)
        sid = source.id
        session.commit()
        path = monitor.live_path(sid)
        path.parent.mkdir(parents=True)
        yield session, source, record, sid, path
    assert not pipeline._ACTIVITY._active


@pytest.fixture
def hooks(monkeypatch):
    recorded = RecordedHooks()
    monkeypatch.setattr(pipeline, "ANALYSIS_HOOKS", recorded.hooks())
    return recorded


@pytest.fixture
def forbidden_timer(monkeypatch):
    factory = Mock(side_effect=AssertionError)
    constructor = Mock(side_effect=AssertionError)
    monkeypatch.setattr(pipeline, "fresh_analysis_timer", factory)
    monkeypatch.setattr(pipeline, "AnalysisTimer", constructor)
    yield factory
    factory.assert_not_called()
    constructor.assert_not_called()


def test_no_hooks_keeps_the_monitor_calls_unchanged(recording, monkeypatch, forbidden_timer):
    _, _, _, sid, path = recording
    path.write_bytes(b"audio")
    finish = Mock(wraps=monitor.finish_monitor)
    upload = Mock()
    monkeypatch.setattr(monitor, "finish_monitor", finish)
    monkeypatch.setattr(pipeline, "process_upload_job", upload)
    run_recording(sid)
    finish.assert_called_once_with(ANY, ANY, ANY, MonitorStopReason.ENDED, two_chunk_processor)
    upload.assert_called_once_with(ANY, sid, path, processor=two_chunk_processor)


def test_recording_end_hands_a_timer_factory_to_finish_monitor(
    recording, monkeypatch, hooks, forbidden_timer
):
    finish = Mock()
    monkeypatch.setattr(monitor, "finish_monitor", finish)
    run_recording(recording[3])
    finish.assert_called_once_with(
        ANY, ANY, ANY, MonitorStopReason.ENDED, two_chunk_processor, timer_factory=forbidden_timer
    )
    assert hooks.events == []


@pytest.mark.parametrize("enabled", [True, False])
def test_finished_recording_builds_the_timer_for_the_upload_job(recording, monkeypatch, hooks, enabled):
    session, source, record, sid, path = recording
    path.write_bytes(b"audio")
    timer = pipeline.fresh_analysis_timer() if enabled else None

    def build():
        assert not session.in_transaction()
        assert source.status is SourceStatus.QUEUED
        return timer

    factory = Mock(side_effect=build)
    upload = Mock()
    monkeypatch.setattr(pipeline, "process_upload_job", upload)
    monitor.finish_monitor(
        session, source, record, MonitorStopReason.ENDED, two_chunk_processor, timer_factory=factory
    )
    factory.assert_called_once_with()
    if enabled:
        assert timer is not None
        upload.assert_called_once_with(session, sid, path, processor=two_chunk_processor, timer=timer)
    else:
        upload.assert_called_once_with(session, sid, path, processor=two_chunk_processor)


def test_recorded_analysis_runs_every_callback(recording, hooks):
    _, source, _, sid, path = recording
    path.write_bytes(b"audio")
    run_recording(sid)
    assert source.status is SourceStatus.DONE
    assert [(name, source_id) for name, source_id, _, _ in hooks.events] == [
        ("started", sid),
        ("progress", sid),
        ("finished", sid),
    ]


@pytest.mark.parametrize("empty_file", [True, False])
@pytest.mark.parametrize("direct", [True, False])
def test_missing_recording_has_no_callbacks(
    recording, monkeypatch, hooks, forbidden_timer, empty_file, direct
):
    session, source, record, sid, path = recording
    if empty_file:
        path.touch()
    upload = Mock()
    monkeypatch.setattr(pipeline, "process_upload_job", upload)
    if direct:
        monitor.finish_monitor(
            session,
            source,
            record,
            MonitorStopReason.ENDED,
            two_chunk_processor,
            timer_factory=forbidden_timer,
        )
    else:
        run_recording(sid)
    upload.assert_not_called()
    assert hooks.events == []
    session.refresh(source)
    assert source.status is SourceStatus.FAILED
    notice = session.query(NotificationRecord).one()
    assert (notice.source_id, notice.kind) == (sid, NotificationKind.JOB_FAILED)
    assert not (pipeline.DATA_ROOT / str(sid)).exists()


def test_recovery_paths_never_time_an_analysis(recording, monkeypatch, hooks, forbidden_timer):
    session, source, _, sid, path = recording
    path.write_bytes(b"audio")
    finish = Mock(wraps=monitor.finish_monitor)
    upload = Mock()
    monkeypatch.setattr(monitor, "configured_processor", lambda: two_chunk_processor)
    monkeypatch.setattr(monitor, "finish_monitor", finish)
    monkeypatch.setattr(pipeline, "process_upload_job", upload)
    thread = monitor.recover_monitors_on_startup()
    thread.join()
    finish.assert_called_once_with(ANY, ANY, ANY, MonitorStopReason.INTERRUPTED, two_chunk_processor)
    upload.assert_called_once_with(ANY, sid, path, processor=two_chunk_processor)
    upload.reset_mock()
    retry = add_queued_source(session, source.user_id, Platform.UPLOAD)
    published = pipeline.published_upload_path(retry)
    published.parent.mkdir(parents=True)
    published.write_bytes(b"audio")
    remaining = add_queued_source(session, source.user_id, Platform.UPLOAD)
    session.get_one(SourceRecord, remaining).status = SourceStatus.SEGMENTING
    chunk = ChunkRecord(
        source_id=remaining, chunk_index=0, status=ChunkStatus.PENDING, attempt_count=0, audio_path=SECRET
    )
    session.add(chunk)
    session.commit()
    processor = Mock(return_value=[])
    resume.reprocess_sources(session, [retry, remaining], processor=processor)
    upload.assert_called_once_with(session, retry, published, processor=processor)
    processor.assert_called_once_with(SECRET)
    assert chunk.status is ChunkStatus.DONE
    assert hooks.events == []


@pytest.mark.parametrize("enabled", [False, True])
def test_finished_recording_runs_on_the_analysis_pool_and_keeps_the_timer_contract(
    recording, monkeypatch, request, enabled
):
    request.getfixturevalue("hooks" if enabled else "forbidden_timer")
    _, _, _, sid, path = recording
    path.write_bytes(b"audio")
    threads = []
    upload = Mock(side_effect=lambda *args, **kwargs: threads.append(threading.current_thread().name))
    monkeypatch.setattr(pipeline, "process_upload_job", upload)

    run_recording(sid)

    upload.assert_called_once()
    assert threads[0].startswith("analysis")
    if enabled:
        assert isinstance(upload.call_args.kwargs["timer"], pipeline.AnalysisTimer)
    else:
        assert "timer" not in upload.call_args.kwargs
