import threading
from unittest.mock import Mock

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import sessionmaker
from starlette.responses import Response

from setlister.api import auth_limits, main
from setlister.api.auth import SESSION_COOKIE_NAME, issue_session_token
from setlister.api.routers import jobs
from setlister.db.database import Base, get_db, make_engine
from setlister.db.models import SourceRecord, UserRecord
from setlister.ingest import pipeline
from setlister.ingest.orchestrator import CLASSIFIER_ENV, stub_processor
from setlister.ingest.size_check import YoutubeProbeError

pytestmark = pytest.mark.integration


@pytest.fixture
def smoke(monkeypatch, tmp_path):
    monkeypatch.setattr(pipeline, "DATA_ROOT", tmp_path)
    monkeypatch.setenv(CLASSIFIER_ENV, "stub")
    engine = make_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    sessions = sessionmaker(bind=engine)
    with sessions() as db:
        user = UserRecord(google_sub="smoke", email="smoke@example.com")
        db.add(user)
        db.commit()
        token = issue_session_token(user.id)

    closed = []

    def override_db():
        with sessions() as session:
            close = Mock(wraps=session.close)
            session.close = close
            closed.append(close)
            yield session

    monkeypatch.setitem(main.app.dependency_overrides, get_db, override_db)
    client = TestClient(main.app)
    client.cookies.set(SESSION_COOKIE_NAME, token)
    yield client, sessions, closed
    client.close()
    engine.dispose()


def test_upload_runs_on_the_analysis_pool(smoke, monkeypatch):
    client, _, closed = smoke
    threads = []
    upload = Mock(side_effect=lambda *args, **kwargs: threads.append(threading.current_thread().name))
    monkeypatch.setattr(jobs, "run_upload_job", upload)
    send = Response.__call__
    before_response = []

    async def observe(response, scope, receive, send_message):
        before_response.append(closed[0].called)
        await send(response, scope, receive, send_message)

    monkeypatch.setattr(Response, "__call__", observe)
    response = client.post("/jobs/video", files={"file": ("clip.wav", b"audio", "audio/wav")})

    assert response.status_code == 202
    sid = response.json()["jobId"]
    path = pipeline.published_upload_path(sid)
    assert path.read_bytes() == b"audio"
    upload.assert_called_once_with(sid, path, processor=stub_processor)
    assert threads[0].startswith("analysis")
    assert before_response == [True]


def test_unreadable_youtube_audio_names_the_title(smoke, monkeypatch):
    client, sessions, _ = smoke
    monkeypatch.setattr(jobs, "probe_youtube", Mock(side_effect=YoutubeProbeError("unreadable")))
    monkeypatch.setattr(jobs, "lookup_title", lambda url: "지난 공연", raising=False)
    response = client.post("/jobs/youtube", json={"url": "https://www.youtube.com/watch?v=YXcQtsZGdYc"})
    assert response.status_code == 422
    assert response.json() == {"detail": {"code": "audio_unavailable", "title": "지난 공연"}}
    with sessions() as session:
        assert session.query(SourceRecord).count() == 0


def test_login_is_rate_limited_with_retry_after(smoke, monkeypatch):
    client, _, _ = smoke
    monkeypatch.setattr(auth_limits, "monotonic", lambda: 123.0)
    body = {"email": "unknown@example.com", "password": "invalid-password"}
    for _ in range(10):
        assert client.post("/auth/login", json=body).status_code == 401
    response = client.post("/auth/login", json=body)
    assert response.status_code == 429
    assert 1 <= int(response.headers["Retry-After"]) <= 60
