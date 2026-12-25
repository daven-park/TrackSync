import datetime
import signal
import subprocess
import sys
import threading
from pathlib import Path
from unittest.mock import Mock

import pytest
from sqlalchemy.orm import Session, sessionmaker
from test_stream_monitor_model import session as session

from setlister.db.models import (
    MonitorStopReason,
    NotificationKind,
    NotificationRecord,
    SegmentLabel,
    SourceRecord,
    SourceStatus,
    StreamMonitorRecord,
    UserRecord,
)
from setlister.ingest import monitor, pipeline
from setlister.ingest.live import MAX_RECORDING_SECONDS, POLL_SECONDS, recorder_command
from setlister.ingest.orchestrator import ChunkProcessor
from setlister.ingest.resume import recover_incomplete_sources
from setlister.segmentation.spans import SegmentSpan

pytestmark = pytest.mark.integration


@pytest.fixture
def isolated_data_root(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    root = tmp_path / "sources"
    monkeypatch.setattr(pipeline, "DATA_ROOT", root)
    return root


@pytest.fixture
def recording_monitor(session: Session) -> tuple[SourceRecord, StreamMonitorRecord]:
    user = UserRecord(google_sub="live-owner", email="live@example.com")
    session.add(user)
    session.flush()
    source = SourceRecord(user_id=user.id, status=SourceStatus.RECORDING)
    session.add(source)
    session.flush()
    record = StreamMonitorRecord(
        source_id=source.id,
        user_id=user.id,
        detected_segments=1,
        last_detected_seconds=20,
    )
    session.add(record)
    session.commit()
    return source, record


def test_check_window_counts_singing_and_notifies_once_per_window(
    session: Session,
    recording_monitor: tuple[SourceRecord, StreamMonitorRecord],
    isolated_data_root: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    source, record = recording_monitor
    recording = monitor.live_path(source.id)
    assert recording == isolated_data_root / str(source.id) / "live" / "live.ts"
    recording.parent.mkdir(parents=True)
    recording.write_bytes(b"recording")
    window = recording.parent / "window.wav"

    def fake_extract(path: Path, start: float, length: float, out_path: Path) -> Path:
        assert (path, start, length, out_path) == (recording, 600, 600, window)
        out_path.write_bytes(b"window")
        return out_path

    monkeypatch.setattr(monitor, "extract_window", fake_extract)
    singing = [
        SegmentSpan(start=100, end=120, label=SegmentLabel.SINGING, confidence=None, model="fake@1"),
        SegmentSpan(start=10, end=20, label=SegmentLabel.SINGING, confidence=None, model="fake@1"),
    ]
    talk = SegmentSpan(start=300, end=400, label=SegmentLabel.TALK, confidence=None, model="fake@1")

    def classify(path: str) -> list[SegmentSpan]:
        assert path == str(window)
        assert Path(path).read_bytes() == b"window"
        return [*singing, talk]

    monitor.check_window(session, source, record, recording, 600, 1200, classify)
    session.rollback()
    session.refresh(record)
    assert (record.detected_segments, record.last_detected_seconds) == (3, 700)
    notice = session.query(NotificationRecord).one()
    assert (notice.user_id, notice.source_id, notice.kind) == (
        source.user_id,
        source.id,
        NotificationKind.STREAM_SONG,
    )
    assert not window.exists()

    for spans in [[talk], []]:
        processor = Mock(return_value=spans)
        monitor.check_window(session, source, record, recording, 600, 1200, processor)
        processor.assert_called_once_with(str(window))
        session.refresh(record)
        assert (record.detected_segments, record.last_detected_seconds) == (3, 700)
        assert session.query(NotificationRecord).count() == 1
        assert not window.exists()
    assert source.status is SourceStatus.RECORDING
    assert recording.read_bytes() == b"recording"


@pytest.mark.parametrize("reason", list(MonitorStopReason))
@pytest.mark.parametrize("upload_fails", [False, True])
def test_finish_monitor_commits_the_stop_before_passing_the_recording_to_the_same_job(
    session: Session,
    recording_monitor: tuple[SourceRecord, StreamMonitorRecord],
    isolated_data_root: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    reason: MonitorStopReason,
    upload_fails: bool,
) -> None:
    source, record = recording_monitor
    recording = monitor.live_path(source.id)
    recording.parent.mkdir(parents=True)
    recording.write_bytes(b"recorded audio")
    processor = Mock(return_value=[])
    before = datetime.datetime.now(datetime.UTC)

    def upload(db: Session, source_id: int, path: str | Path, *, processor: ChunkProcessor) -> None:
        assert db is session
        assert source_id == source.id
        assert path == recording
        assert processor is expected_processor
        db.rollback()
        db.refresh(source)
        db.refresh(record)
        assert source.status is SourceStatus.QUEUED
        assert record.stop_reason is reason
        assert record.ended_at is not None
        assert before <= record.ended_at.replace(tzinfo=datetime.UTC) <= datetime.datetime.now(datetime.UTC)
        assert recording.read_bytes() == b"recorded audio"
        if upload_fails:
            source.status = SourceStatus.FAILED
            db.commit()
            raise RuntimeError("upload pipeline failed")

    expected_processor = processor
    upload_mock = Mock(side_effect=upload)
    monkeypatch.setattr(pipeline, "process_upload_job", upload_mock)
    monitor.finish_monitor(session, source, record, reason, processor)
    upload_mock.assert_called_once_with(session, source.id, recording, processor=processor)
    assert source.status is (SourceStatus.FAILED if upload_fails else SourceStatus.QUEUED)
    if upload_fails:
        assert "upload pipeline failed" in caplog.text


@pytest.mark.parametrize("empty_file", [False, True])
def test_finish_monitor_fails_and_notifies_when_there_is_no_recorded_audio(
    session: Session,
    recording_monitor: tuple[SourceRecord, StreamMonitorRecord],
    isolated_data_root: Path,
    monkeypatch: pytest.MonkeyPatch,
    empty_file: bool,
) -> None:
    source, record = recording_monitor
    recording = monitor.live_path(source.id)
    recording.parent.mkdir(parents=True)
    (recording.parent / "window.wav").write_bytes(b"leftover")
    if empty_file:
        recording.touch()
    upload_mock = Mock()
    monkeypatch.setattr(pipeline, "process_upload_job", upload_mock)
    monitor.finish_monitor(session, source, record, MonitorStopReason.STOPPED, Mock())
    session.rollback()
    session.refresh(source)
    session.refresh(record)
    assert source.status is SourceStatus.FAILED
    assert record.stop_reason is MonitorStopReason.STOPPED
    assert record.ended_at is not None
    notice = session.query(NotificationRecord).one()
    assert (notice.user_id, notice.source_id, notice.kind) == (
        source.user_id,
        source.id,
        NotificationKind.JOB_FAILED,
    )
    assert not (isolated_data_root / str(source.id)).exists()
    upload_mock.assert_not_called()


@pytest.mark.parametrize("stage", ["extract", "classify"])
def test_check_window_logs_failures_and_leaves_the_monitor_unchanged(
    session: Session,
    recording_monitor: tuple[SourceRecord, StreamMonitorRecord],
    isolated_data_root: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    stage: str,
) -> None:
    source, record = recording_monitor
    recording = monitor.live_path(source.id)
    recording.parent.mkdir(parents=True)
    window = recording.parent / "window.wav"

    def fake_extract(path: Path, start: float, length: float, out_path: Path) -> Path:
        out_path.write_bytes(b"partial window")
        if stage == "extract":
            raise RuntimeError("extract failed")
        return out_path

    monkeypatch.setattr(monitor, "extract_window", fake_extract)
    processor = Mock(side_effect=RuntimeError("classify failed"))
    monitor.check_window(session, source, record, recording, 600, 1200, processor)
    session.refresh(record)
    assert (record.detected_segments, record.last_detected_seconds) == (1, 20)
    assert session.query(NotificationRecord).count() == 0
    assert source.status is SourceStatus.RECORDING
    assert f"{stage} failed" in caplog.text
    assert not window.exists()


def test_recorder_gets_its_own_windows_process_group(monkeypatch: pytest.MonkeyPatch) -> None:
    popen = Mock()
    monkeypatch.setattr(subprocess, "Popen", popen)
    command = ["yt-dlp", "--quiet"]
    assert monitor._start_recorder(command) is popen.return_value
    flags = subprocess.CREATE_NEW_PROCESS_GROUP if sys.platform == "win32" else 0
    popen.assert_called_once_with(command, creationflags=flags)


@pytest.mark.parametrize("mode", ["ended", "stopped", "limit", "timeout"])
def test_run_monitor_finishes_on_end_stop_or_limit_and_kills_after_timeout(
    session: Session,
    recording_monitor: tuple[SourceRecord, StreamMonitorRecord],
    isolated_data_root: Path,
    monkeypatch: pytest.MonkeyPatch,
    mode: str,
) -> None:
    source, record = recording_monitor
    source_id = source.id
    factory = sessionmaker(bind=session.get_bind())
    monkeypatch.setattr(monitor, "SessionLocal", factory, raising=False)
    monkeypatch.delenv("SETLISTER_FAKE_LIVE", raising=False)
    process = Mock()
    process.poll.return_value = 0 if mode == "ended" else None
    if mode == "timeout":
        process.wait.side_effect = [subprocess.TimeoutExpired("yt-dlp", 30), 0]
    now = 0.0

    def sleep(seconds: float) -> None:
        nonlocal now
        assert seconds == POLL_SECONDS
        now = float(MAX_RECORDING_SECONDS) if mode == "limit" else seconds
        if mode in ("stopped", "timeout"):
            with factory() as db:
                saved = db.get_one(StreamMonitorRecord, source_id)
                saved.stop_requested = True
                db.commit()

    def popen(command: list[str]) -> subprocess.Popen[bytes]:
        assert command == recorder_command("https://youtu.be/live", monitor.live_path(source_id))
        assert monitor.live_path(source_id).parent.is_dir()
        return process

    processor = Mock(return_value=[])
    finish = Mock()
    monkeypatch.setattr(monitor, "finish_monitor", finish)
    sleep_mock = Mock(side_effect=sleep)
    monitor.run_monitor(
        source_id,
        "https://youtu.be/live",
        processor=processor,
        popen=popen,
        clock=lambda: now,
        sleep=sleep_mock,
    )
    finish.assert_called_once()
    db, saved_source, saved_monitor, reason, used_processor = finish.call_args.args
    assert db is not session
    assert saved_source.id == source_id
    assert saved_monitor.source_id == source_id
    assert used_processor is processor
    assert reason is (MonitorStopReason.STOPPED if mode == "timeout" else MonitorStopReason(mode))
    if mode == "ended":
        process.send_signal.assert_not_called()
        process.wait.assert_not_called()
        sleep_mock.assert_not_called()
    else:
        sleep_mock.assert_called_once_with(POLL_SECONDS)
        expected = signal.CTRL_BREAK_EVENT if sys.platform == "win32" else signal.SIGINT
        process.send_signal.assert_called_once_with(expected)
        if mode == "timeout":
            assert process.wait.call_args_list == [(((), {"timeout": 30})), (((), {}))]
            process.kill.assert_called_once_with()
        else:
            process.wait.assert_called_once_with(timeout=30)
    if mode != "timeout":
        process.kill.assert_not_called()


def test_run_monitor_checks_only_new_recorded_audio_and_skips_probe_failures(
    session: Session,
    recording_monitor: tuple[SourceRecord, StreamMonitorRecord],
    isolated_data_root: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    source, record = recording_monitor
    source_id = source.id
    monkeypatch.setattr(monitor, "SessionLocal", sessionmaker(bind=session.get_bind()), raising=False)
    process = Mock()
    process.poll.side_effect = [None, None, None, None, None, 0]
    probe = Mock(side_effect=[600.0, RuntimeError("duration unavailable"), 600.0, 1205.0])
    check = Mock()
    finish = Mock()
    monkeypatch.setattr(monitor, "probe_duration", probe, raising=False)
    monkeypatch.setattr(monitor, "check_window", check)
    monkeypatch.setattr(monitor, "finish_monitor", finish)
    now = 0.0

    def sleep(seconds: float) -> None:
        nonlocal now
        assert seconds == POLL_SECONDS
        now += 600

    processor = Mock(return_value=[])
    monitor.run_monitor(
        source_id,
        "https://youtu.be/live",
        processor=processor,
        popen=Mock(return_value=process),
        clock=lambda: now,
        sleep=sleep,
    )
    assert probe.call_args_list == [((monitor.live_path(source_id),), {})] * 4
    assert len(check.call_args_list) == 2
    for call, bounds in zip(check.call_args_list, [(0.0, 600.0), (600.0, 1205.0)], strict=True):
        db, saved_source, saved_monitor, recording, start, end, used_processor = call.args
        assert db is not session
        assert saved_source.id == source_id
        assert saved_monitor.source_id == source_id
        assert recording == monitor.live_path(source_id)
        assert (start, end) == bounds
        assert used_processor is processor
    assert "duration unavailable" in caplog.text
    assert finish.call_args.args[3] is MonitorStopReason.ENDED
    process.send_signal.assert_not_called()


def test_recover_monitors_returns_recordings_and_fails_jobs_without_a_monitor(
    session: Session,
    recording_monitor: tuple[SourceRecord, StreamMonitorRecord],
    isolated_data_root: Path,
) -> None:
    source, record = recording_monitor
    orphan = SourceRecord(user_id=source.user_id, status=SourceStatus.RECORDING)
    done = SourceRecord(user_id=source.user_id, status=SourceStatus.DONE)
    session.add_all([orphan, done])
    session.commit()
    assert recover_incomplete_sources(session) == []
    session.refresh(source)
    session.refresh(orphan)
    assert source.status is SourceStatus.RECORDING
    assert orphan.status is SourceStatus.RECORDING

    assert monitor.recover_monitors(session) == [source.id]
    session.rollback()
    session.refresh(source)
    session.refresh(orphan)
    session.refresh(done)
    assert source.status is SourceStatus.RECORDING
    assert orphan.status is SourceStatus.FAILED
    assert done.status is SourceStatus.DONE
    assert record.stop_reason is None


@pytest.mark.parametrize("has_recordings", [True, False])
def test_recover_monitors_on_startup_finishes_interrupted_jobs_in_a_daemon_thread(
    session: Session,
    recording_monitor: tuple[SourceRecord, StreamMonitorRecord],
    isolated_data_root: Path,
    monkeypatch: pytest.MonkeyPatch,
    has_recordings: bool,
) -> None:
    source, record = recording_monitor
    second = SourceRecord(user_id=source.user_id, status=SourceStatus.RECORDING)
    session.add(second)
    session.flush()
    session.add(StreamMonitorRecord(source_id=second.id, user_id=source.user_id))
    if not has_recordings:
        source.status = second.status = SourceStatus.DONE
    session.commit()
    expected_ids = [source.id, second.id] if has_recordings else []
    factory = Mock(wraps=sessionmaker(bind=session.get_bind()))
    monkeypatch.setattr(monitor, "SessionLocal", factory)
    processor = Mock(return_value=[])
    monkeypatch.setattr(monitor, "configured_processor", Mock(return_value=processor), raising=False)
    entered, release = threading.Event(), threading.Event()
    calls: list[int] = []

    def finish(
        db: Session,
        saved_source: SourceRecord,
        saved_monitor: StreamMonitorRecord,
        reason: MonitorStopReason,
        used_processor: ChunkProcessor,
    ) -> None:
        assert db is not session
        assert threading.current_thread() is not threading.main_thread()
        assert reason is MonitorStopReason.INTERRUPTED
        assert used_processor is processor
        assert saved_monitor.source_id == saved_source.id
        entered.set()
        assert release.wait(timeout=5)
        calls.append(saved_source.id)
        saved_monitor.stop_reason = reason
        db.commit()

    monkeypatch.setattr(monitor, "finish_monitor", finish)
    thread = monitor.recover_monitors_on_startup()
    try:
        assert thread.daemon is True
        if has_recordings:
            assert entered.wait(timeout=5)
            assert thread.is_alive()
    finally:
        release.set()
        thread.join(timeout=5)
    assert not thread.is_alive()
    assert calls == expected_ids
    assert factory.call_count == 2
    session.refresh(record)
    assert record.stop_reason is (MonitorStopReason.INTERRUPTED if has_recordings else None)


def test_run_monitor_finishes_interrupted_when_the_recorder_cannot_start(
    session: Session,
    recording_monitor: tuple[SourceRecord, StreamMonitorRecord],
    isolated_data_root: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    source, _ = recording_monitor
    source_id = source.id
    monkeypatch.setattr(monitor, "SessionLocal", sessionmaker(bind=session.get_bind()))
    popen = Mock(side_effect=FileNotFoundError("yt-dlp missing"))
    processor = Mock(return_value=[])
    clock, sleep = Mock(), Mock()

    def finish(
        db: Session,
        saved_source: SourceRecord,
        saved_monitor: StreamMonitorRecord,
        reason: MonitorStopReason,
        used_processor: ChunkProcessor,
    ) -> None:
        assert db is not session
        assert saved_source.id == saved_monitor.source_id == source_id
        assert reason is MonitorStopReason.INTERRUPTED
        assert used_processor is processor

    finish_mock = Mock(side_effect=finish)
    monkeypatch.setattr(monitor, "finish_monitor", finish_mock)
    monitor.run_monitor(
        source_id, "https://youtu.be/live", processor=processor, popen=popen, clock=clock, sleep=sleep
    )

    finish_mock.assert_called_once()
    assert "yt-dlp missing" in caplog.text
    clock.assert_not_called()
    sleep.assert_not_called()


@pytest.mark.parametrize("stage", ["refresh", "check"])
@pytest.mark.parametrize("already_exited", [False, True])
def test_run_monitor_reaps_a_live_recorder_before_finishing_after_an_unexpected_error(
    session: Session,
    recording_monitor: tuple[SourceRecord, StreamMonitorRecord],
    isolated_data_root: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    stage: str,
    already_exited: bool,
) -> None:
    source, _ = recording_monitor
    source_id = source.id
    worker_session = sessionmaker(bind=session.get_bind())()
    monkeypatch.setattr(monitor, "SessionLocal", Mock(return_value=worker_session))
    failure = RuntimeError(f"unexpected {stage} failure")
    if stage == "refresh":
        monkeypatch.setattr(worker_session, "refresh", Mock(side_effect=failure))
    else:
        monkeypatch.setattr(monitor, "probe_duration", Mock(return_value=600.0))
        monkeypatch.setattr(monitor, "check_window", Mock(side_effect=failure))
    process = Mock()
    process.poll.side_effect = [None, 0 if already_exited else None]
    processor = Mock(return_value=[])

    def finish(
        db: Session,
        saved_source: SourceRecord,
        saved_monitor: StreamMonitorRecord,
        reason: MonitorStopReason,
        used_processor: ChunkProcessor,
    ) -> None:
        assert db is worker_session
        assert saved_source.id == saved_monitor.source_id == source_id
        assert reason is MonitorStopReason.INTERRUPTED
        assert used_processor is processor
        if already_exited:
            process.kill.assert_not_called()
            process.wait.assert_not_called()
        else:
            process.kill.assert_called_once_with()
            process.wait.assert_called_once_with()
            assert process.method_calls[-2:] == [("kill", (), {}), ("wait", (), {})]

    finish_mock = Mock(side_effect=finish)
    monkeypatch.setattr(monitor, "finish_monitor", finish_mock)
    sleep = Mock()
    monitor.run_monitor(
        source_id,
        "https://youtu.be/live",
        processor=processor,
        popen=Mock(return_value=process),
        clock=Mock(side_effect=[0.0, 600.0, 600.0]),
        sleep=sleep,
    )
    finish_mock.assert_called_once()
    process.send_signal.assert_not_called()
    sleep.assert_not_called()
    assert str(failure) in caplog.text


def test_run_monitor_fails_the_source_when_recording_storage_cannot_be_prepared(
    session, recording_monitor, isolated_data_root, monkeypatch, caplog
):
    source, record = recording_monitor
    sid = source.id
    directory = monitor.live_path(sid).parent
    directory.parent.mkdir(parents=True)
    directory.write_bytes(b"occupied")
    monkeypatch.setattr(monitor, "SessionLocal", sessionmaker(bind=session.get_bind()))
    popen = Mock()

    monitor.run_monitor(sid, "https://youtu.be/live", processor=Mock(), popen=popen)

    popen.assert_not_called()
    session.refresh(record)
    session.refresh(source)
    assert record.stop_reason is MonitorStopReason.INTERRUPTED
    assert record.ended_at is not None
    assert source.status is SourceStatus.FAILED
    notice = session.query(NotificationRecord).one()
    assert (notice.source_id, notice.kind) == (sid, NotificationKind.JOB_FAILED)
    assert f"source {sid}" in caplog.text


def test_storage_failure_finishes_recording(
    session: Session,
    recording_monitor: tuple[SourceRecord, StreamMonitorRecord],
    isolated_data_root: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    source, record = recording_monitor
    monkeypatch.setattr(monitor, "SessionLocal", sessionmaker(bind=session.get_bind()))
    isolated_data_root.write_bytes(b"existing")
    popen = Mock()
    monitor.run_monitor(source.id, "https://youtu.be/live", processor=Mock(), popen=popen)
    session.expire_all()
    assert source.status is SourceStatus.FAILED
    assert record.stop_reason is MonitorStopReason.INTERRUPTED
    assert record.ended_at is not None
    assert session.query(NotificationRecord).one().kind is NotificationKind.JOB_FAILED
    assert isolated_data_root.read_bytes() == b"existing"
    popen.assert_not_called()


def test_polling_returns_connection_before_sleep(
    session: Session,
    recording_monitor: tuple[SourceRecord, StreamMonitorRecord],
    isolated_data_root: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    source, _ = recording_monitor
    worker = Session(bind=session.get_bind())
    monkeypatch.setattr(monitor, "SessionLocal", lambda: worker)
    process = Mock()
    process.poll.side_effect = [None, 0]
    states: list[bool] = []
    monitor.run_monitor(
        source.id,
        "https://youtu.be/live",
        processor=Mock(),
        popen=Mock(return_value=process),
        sleep=lambda _: states.append(worker.in_transaction()),
    )
    assert states == [False]
