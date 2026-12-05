import datetime
from pathlib import Path
from unittest.mock import Mock

import pytest
from sqlalchemy.orm import Session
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
from setlister.ingest.orchestrator import ChunkProcessor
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
