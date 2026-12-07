import datetime
from collections.abc import Generator
from pathlib import Path

import pytest
from sqlalchemy import text
from sqlalchemy.orm import Session, sessionmaker

from setlister.db.database import Base, make_engine
from setlister.db.models import (
    MonitorStopReason,
    NotificationKind,
    NotificationRecord,
    Platform,
    SourceRecord,
    SourceStatus,
    StreamMonitorRecord,
    UserRecord,
)
from setlister.ingest.resume import INCOMPLETE_SOURCE_STATUSES

pytestmark = pytest.mark.integration


@pytest.fixture
def session(tmp_path: Path) -> Generator[Session]:
    engine = make_engine(f"sqlite:///{tmp_path / 'monitors.db'}")
    Base.metadata.create_all(engine)
    session_local = sessionmaker(bind=engine)
    with session_local() as session:
        yield session
    engine.dispose()


def test_stream_monitor_persists_defaults_detection_and_stop_reasons(session: Session) -> None:
    user = UserRecord(google_sub="monitor-owner", email="monitor@example.com")
    session.add(user)
    session.flush()
    source = SourceRecord(
        user_id=user.id,
        status=SourceStatus.RECORDING,
        platform=Platform.YOUTUBE,
        source_url="https://www.youtube.com/watch?v=liveStream1",
        title="노래방송",
        channel_name="Ine",
    )
    session.add(source)
    session.flush()
    source_id, user_id = source.id, user.id
    session.add(StreamMonitorRecord(source_id=source_id, user_id=user_id))
    session.commit()
    session.expunge_all()

    monitor = session.get_one(StreamMonitorRecord, source_id)
    assert monitor.user_id == user_id
    assert monitor.consented_at is not None
    assert monitor.stop_requested is False
    assert monitor.detected_segments == 0
    assert monitor.last_detected_seconds is None
    assert monitor.stop_reason is None
    assert monitor.ended_at is None
    reloaded_source = session.get_one(SourceRecord, source_id)
    assert reloaded_source.status is SourceStatus.RECORDING
    assert reloaded_source.duration_seconds is None
    assert reloaded_source.platform is Platform.YOUTUBE
    assert session.execute(text("select status from sources")).scalar_one() == "recording"
    assert SourceStatus.RECORDING not in INCOMPLETE_SOURCE_STATUSES
    assert list(SourceStatus)[0] is SourceStatus.RECORDING

    session.add(NotificationRecord(user_id=user_id, source_id=source_id, kind=NotificationKind.STREAM_SONG))
    monitor.detected_segments = 2
    monitor.last_detected_seconds = 1834.0
    monitor.stop_requested = True
    session.commit()
    session.expunge_all()
    notice = session.query(NotificationRecord).one()
    assert (notice.user_id, notice.source_id, notice.kind) == (
        user_id,
        source_id,
        NotificationKind.STREAM_SONG,
    )
    assert session.execute(text("select kind from notifications")).scalar_one() == "stream_song"
    assert notice.read_at is None

    assert [reason.value for reason in MonitorStopReason] == ["ended", "stopped", "limit", "interrupted"]
    ended_at = datetime.datetime(2026, 12, 5, 12, tzinfo=datetime.UTC)
    for reason in MonitorStopReason:
        monitor = session.get_one(StreamMonitorRecord, source_id)
        monitor.stop_reason = reason
        monitor.ended_at = ended_at
        session.commit()
        session.expunge_all()
        monitor = session.get_one(StreamMonitorRecord, source_id)
        assert monitor.stop_reason is reason
        assert monitor.ended_at is not None
        assert monitor.ended_at.replace(tzinfo=datetime.UTC) == ended_at
        assert monitor.stop_requested is True
        assert monitor.detected_segments == 2
        assert monitor.last_detected_seconds == 1834.0
        assert session.execute(text("select stop_reason from stream_monitors")).scalar_one() == reason.value
