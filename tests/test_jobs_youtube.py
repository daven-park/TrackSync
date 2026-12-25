import subprocess
from collections.abc import Generator
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import sessionmaker

from setlister.api.auth import SESSION_COOKIE_NAME, issue_session_token
from setlister.api.main import app
from setlister.db.database import Base, get_db, make_engine
from setlister.db.models import SourceRecord, UserRecord
from setlister.ingest.orchestrator import CLASSIFIER_ENV, stub_processor
from setlister.ingest.size_check import YoutubeProbe, YoutubeProbeError

pytestmark = pytest.mark.integration


@pytest.fixture
def authed_client() -> Generator[tuple[TestClient, sessionmaker]]:
    engine = make_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    session_local = sessionmaker(bind=engine)

    def override_get_db() -> Generator[object]:
        db = session_local()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db

    with session_local() as session:
        user = UserRecord(google_sub="sub-1", email="a@example.com")
        session.add(user)
        session.commit()
        session.refresh(user)
        user_id = user.id

    client = TestClient(app)
    client.cookies.set(SESSION_COOKIE_NAME, issue_session_token(user_id))

    yield client, session_local

    app.dependency_overrides.clear()


def _probe(*, within_limit: bool = True) -> YoutubeProbe:
    return YoutubeProbe(
        title="240518 노래방송 다시보기",
        duration_seconds=15158.0,
        estimated_bytes=100 * 1024 * 1024,
        within_limit=within_limit,
        thumbnail_url="https://i.ytimg.com/vi/abc/hqdefault.jpg",
        channel_name="모던 아이돌 채널",
    )


def test_submit_youtube_job_creates_a_queued_source(authed_client) -> None:
    authed_client, _ = authed_client
    with (
        patch("setlister.api.routers.jobs.probe_youtube", return_value=_probe()),
        patch("setlister.api.routers.jobs.run_youtube_job"),
    ):
        response = authed_client.post(
            "/jobs/youtube", json={"url": "https://www.youtube.com/watch?v=YXcQtsZGdYc"}
        )

    assert response.status_code == 202
    body = response.json()
    assert body["status"] == "queued"
    assert isinstance(body["jobId"], int)


def test_submit_youtube_job_rejects_oversized_video(authed_client) -> None:
    authed_client, session_local = authed_client
    with patch("setlister.api.routers.jobs.probe_youtube", return_value=_probe(within_limit=False)):
        response = authed_client.post(
            "/jobs/youtube", json={"url": "https://www.youtube.com/watch?v=YXcQtsZGdYc"}
        )

    assert response.status_code == 413
    with session_local() as session:
        assert session.query(SourceRecord).count() == 0


def test_submit_youtube_job_without_auth_returns_401() -> None:
    engine = make_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    session_local = sessionmaker(bind=engine)

    def override_get_db() -> Generator[object]:
        db = session_local()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    client = TestClient(app)

    response = client.post("/jobs/youtube", json={"url": "https://www.youtube.com/watch?v=YXcQtsZGdYc"})

    assert response.status_code == 401
    app.dependency_overrides.clear()


def test_submit_youtube_job_schedules_background_processing(authed_client, monkeypatch) -> None:
    monkeypatch.setenv(CLASSIFIER_ENV, "stub")
    authed_client, _ = authed_client
    with (
        patch("setlister.api.routers.jobs.probe_youtube", return_value=_probe()),
        patch("setlister.api.routers.jobs.run_youtube_job") as mock_run,
    ):
        response = authed_client.post("/jobs/youtube", json={"url": "https://youtu.be/YXcQtsZGdYc?t=60"})

    job_id = response.json()["jobId"]
    mock_run.assert_called_once_with(
        job_id, "https://www.youtube.com/watch?v=YXcQtsZGdYc", processor=stub_processor
    )


def test_create_job_schedules_the_configured_processor(authed_client, monkeypatch) -> None:
    monkeypatch.setenv(CLASSIFIER_ENV, "stub")
    client, _ = authed_client
    with (
        patch("setlister.api.routers.jobs.probe_youtube", return_value=_probe()),
        patch("setlister.api.routers.jobs.run_youtube_job") as mock_run,
    ):
        client.post("/jobs/youtube", json={"url": "https://www.youtube.com/watch?v=YXcQtsZGdYc"})

    assert mock_run.call_args.kwargs == {"processor": stub_processor}


def test_submit_youtube_job_stores_video_metadata(authed_client) -> None:
    client, session_local = authed_client
    url = "https://www.youtube.com/watch?v=YXcQtsZGdYc"

    with (
        patch("setlister.api.routers.jobs.probe_youtube", return_value=_probe()) as mock_probe,
        patch("setlister.api.routers.jobs.run_youtube_job"),
    ):
        response = client.post("/jobs/youtube", json={"url": "https://youtu.be/YXcQtsZGdYc?t=60"})

    assert response.status_code == 202
    mock_probe.assert_called_once_with(url)
    with session_local() as session:
        source = session.get_one(SourceRecord, response.json()["jobId"])
        assert source.title == "240518 노래방송 다시보기"
        assert source.duration_seconds == 15158.0
        assert source.platform == "youtube"
        assert source.source_url == url
        assert source.thumbnail_url == "https://i.ytimg.com/vi/abc/hqdefault.jpg"
        assert source.channel_name == "모던 아이돌 채널"


def test_submit_youtube_job_rejects_unreadable_link_with_422(authed_client) -> None:
    client, session_local = authed_client

    with (
        patch(
            "setlister.api.routers.jobs.probe_youtube",
            side_effect=YoutubeProbeError("could not read the YouTube video"),
        ),
        patch("setlister.api.routers.jobs.run_youtube_job") as mock_run,
    ):
        response = client.post("/jobs/youtube", json={"url": "https://www.youtube.com/watch?v=YXcQtsZGdYc"})

    assert response.status_code == 422
    assert response.json() == {"detail": "could not read the YouTube video"}
    mock_run.assert_not_called()
    with session_local() as session:
        assert session.query(SourceRecord).count() == 0


def test_submit_youtube_job_timeout_does_not_queue_a_job(authed_client) -> None:
    client, session_local = authed_client
    with (
        patch(
            "setlister.ingest.size_check.subprocess.run", side_effect=subprocess.TimeoutExpired("yt-dlp", 30)
        ),
        patch("setlister.api.routers.jobs.run_youtube_job") as run_job,
    ):
        response = client.post("/jobs/youtube", json={"url": "https://www.youtube.com/watch?v=YXcQtsZGdYc"})

    assert response.status_code == 422
    assert response.json() == {"detail": "YouTube video lookup timed out"}
    run_job.assert_not_called()
    with session_local() as session:
        assert session.query(SourceRecord).count() == 0


@pytest.mark.parametrize("url", ["  ", "https://example.com/video", "https://www.youtube.com/watch?v=short"])
def test_submit_youtube_job_rejects_invalid_url_before_probe(authed_client, url: str) -> None:
    client, session_local = authed_client
    with (
        patch("setlister.api.routers.jobs.probe_youtube", return_value=_probe()) as probe,
        patch("setlister.api.routers.jobs.run_youtube_job") as run_job,
    ):
        response = client.post("/jobs/youtube", json={"url": url})
    assert response.status_code == 422
    assert response.json() == {"detail": "invalid YouTube video URL"}
    probe.assert_not_called()
    run_job.assert_not_called()
    with session_local() as session:
        assert session.query(SourceRecord).count() == 0


def _failed_lookup(authed_client, title: str | None):
    client, sessions = authed_client
    with (
        patch("setlister.api.routers.jobs.probe_youtube", side_effect=YoutubeProbeError("unreadable")),
        patch("setlister.api.routers.jobs.lookup_title", return_value=title, create=True) as lookup,
    ):
        response = client.post("/jobs/youtube", json={"url": "https://www.youtube.com/watch?v=YXcQtsZGdYc"})
    assert response.status_code == 422
    with sessions() as session:
        assert session.query(SourceRecord).count() == 0
    return response.json(), lookup


def test_failed_lookup_with_a_title_is_audio_unavailable(authed_client) -> None:
    body, lookup = _failed_lookup(authed_client, "공연")
    assert body == {"detail": {"code": "audio_unavailable", "title": "공연"}}
    lookup.assert_called_once()


def test_failed_lookup_without_a_title_keeps_the_string_detail(authed_client) -> None:
    body, lookup = _failed_lookup(authed_client, None)
    assert body == {"detail": "unreadable"}
    lookup.assert_called_once()


@pytest.mark.parametrize("scenario", ["found", "missing", "mismatch", "quota", "timeout", "invalid"])
def test_metadata_after_audio_failure(authed_client, monkeypatch: pytest.MonkeyPatch, scenario: str) -> None:
    import httpx

    client, factory = authed_client
    monkeypatch.setenv("SETLISTER_YOUTUBE_API_KEY", "fixture")
    video_id = "YXcQtsZGdYc"
    response = httpx.Response(
        403 if scenario == "quota" else 200,
        request=httpx.Request("GET", "https://www.googleapis.com/youtube/v3/videos"),
        json={
            "items": []
            if scenario == "missing"
            else [{"id": "other" if scenario == "mismatch" else video_id, "snippet": {"title": "테스트"}}]
        }
        if scenario != "invalid"
        else {},
    )
    with (
        patch("setlister.api.routers.jobs.probe_youtube", side_effect=YoutubeProbeError("failed")),
        patch(
            "httpx.get",
            return_value=response,
            side_effect=httpx.TimeoutException("timeout") if scenario == "timeout" else None,
        ) as get,
    ):
        result = client.post("/jobs/youtube", json={"url": "https://youtu.be/" + video_id})
    assert result.status_code == 422
    assert result.json()["detail"] == (
        {"code": "audio_unavailable", "title": "테스트"} if scenario == "found" else "failed"
    )
    get.assert_called_once_with(
        "https://www.googleapis.com/youtube/v3/videos",
        params={"part": "snippet", "id": video_id, "fields": "items(id,snippet/title)"},
        headers={"X-Goog-Api-Key": "fixture"},
        timeout=3.0,
    )
    with factory() as db:
        assert db.query(SourceRecord).count() == 0
