import datetime
from unittest.mock import Mock

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine
from sqlalchemy.orm import Session, sessionmaker
from test_job_list import authed_client as authed_client

from setlister.api.routers import monitors
from setlister.db.models import (
    PasswordCredentialRecord,
    Platform,
    SourceRecord,
    SourceStatus,
    StreamMonitorRecord,
    UserRecord,
)
from setlister.ingest.live import LiveProbe, LiveProbeError

pytestmark = pytest.mark.integration

URL = "https://www.youtube.com/watch?v=liveStream1"


def test_start_monitor_stores_canonical_recording_and_schedules_it(
    authed_client: tuple[TestClient, sessionmaker[Session], Engine],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    client, factory, _ = authed_client
    processor = Mock(return_value=[])
    monkeypatch.setattr(monitors, "configured_processor", Mock(return_value=processor))
    run = Mock()
    monkeypatch.setattr(monitors, "run_monitor", run)
    with factory() as db:
        other = UserRecord(google_sub="other", email="other@example.com")
        db.add(other)
        db.flush()
        db.add(SourceRecord(user_id=other.id, status=SourceStatus.RECORDING))
        db.commit()
    for metadata in [LiveProbe("노래방송", "방송인", "https://img/live.jpg"), LiveProbe(None, None, None)]:
        probe = Mock(return_value=metadata)
        monkeypatch.setattr(monitors, "probe_live", probe)
        response = client.post(
            "/monitors", json={"url": " https://youtu.be/liveStream1?t=10 ", "consent": True}
        )
        assert response.status_code == 201
        probe.assert_called_once_with(URL)
        body = response.json()
        with factory() as db:
            source = db.get_one(SourceRecord, body["jobId"])
            record = db.get_one(StreamMonitorRecord, source.id)
            owner = db.query(UserRecord).filter_by(google_sub="sub-1").one()
            assert source.user_id == record.user_id == owner.id
            assert source.status is SourceStatus.RECORDING
            assert source.platform is Platform.YOUTUBE
            assert source.source_url == URL
            assert source.duration_seconds is None
            assert (source.title, source.channel_name, source.thumbnail_url) == (
                metadata.title,
                metadata.channel_name,
                metadata.thumbnail_url,
            )
            assert record.consented_at is not None
            assert record.stop_requested is False
            assert body == {
                "jobId": source.id,
                "url": URL,
                "title": metadata.title,
                "channelName": metadata.channel_name,
                "thumbnailUrl": metadata.thumbnail_url,
                "status": "recording",
                "startedAt": source.created_at.replace(tzinfo=datetime.UTC)
                .isoformat()
                .replace("+00:00", "Z"),
                "endedAt": None,
                "stopReason": None,
                "detectedSegments": 0,
                "lastDetectedSeconds": None,
                "maxSeconds": 28800,
            }
            run.assert_called_once_with(source.id, URL, processor=processor)
            run.reset_mock()
            source.status = SourceStatus.DONE
            db.commit()


def test_start_monitor_checks_configuration_consent_url_busy_live_and_auth(
    authed_client: tuple[TestClient, sessionmaker[Session], Engine],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    client, factory, _ = authed_client
    configure = Mock(return_value=Mock(return_value=[]))
    probe, run = Mock(), Mock()
    monkeypatch.setattr(monitors, "configured_processor", configure)
    monkeypatch.setattr(monitors, "probe_live", probe)
    monkeypatch.setattr(monitors, "run_monitor", run)
    configure.side_effect = ValueError("bad classifier setting")
    with pytest.raises(ValueError, match="bad classifier setting"):
        client.post("/monitors", json={"url": URL, "consent": False})
    configure.side_effect = None
    for payload, detail in [
        ({"url": URL, "consent": False}, "consent is required"),
        ({"url": URL}, "consent is required"),
        ({"url": "", "consent": True}, "invalid YouTube URL"),
        ({"url": "https://evil.com/watch?v=liveStream1", "consent": True}, "invalid YouTube URL"),
        ({"url": "https://[invalid", "consent": True}, "invalid YouTube URL"),
    ]:
        response = client.post("/monitors", json=payload)
        assert response.status_code == 422
        assert response.json() == {"detail": detail}
    probe.assert_not_called()
    for detail in ["not a live stream", "the stream has not started yet", "could not read the stream"]:
        probe.side_effect = LiveProbeError(detail)
        response = client.post("/monitors", json={"url": URL, "consent": True})
        assert response.status_code == 422
        assert response.json() == {"detail": detail}
    with factory() as db:
        assert db.query(SourceRecord).count() == 0
        assert db.query(StreamMonitorRecord).count() == 0
        owner = db.query(UserRecord).one()
        source = SourceRecord(user_id=owner.id, status=SourceStatus.RECORDING)
        db.add(source)
        db.commit()
    probe.reset_mock()
    response = client.post("/monitors", json={"url": URL, "consent": True})
    assert response.status_code == 409
    assert response.json() == {"detail": "a monitor is already recording"}
    probe.assert_not_called()
    with factory() as db:
        owner = db.query(UserRecord).one()
        owner.google_sub = "email:" + owner.email
        db.add(
            PasswordCredentialRecord(
                user_id=owner.id, email=owner.email, password_hash="unused", verified_at=None
            )
        )
        db.commit()
    configure.reset_mock()
    response = client.post("/monitors", json={"url": URL, "consent": True})
    assert response.status_code == 403
    assert response.json() == {"detail": "email not verified"}
    client.cookies.clear()
    response = client.post("/monitors", json={"url": URL, "consent": True})
    assert response.status_code == 401
    assert response.json() == {"detail": "not authenticated"}
    configure.assert_not_called()
    run.assert_not_called()
