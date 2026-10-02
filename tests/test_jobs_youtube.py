from collections.abc import Generator
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import sessionmaker

from setlister.api.auth import SESSION_COOKIE_NAME, issue_session_token
from setlister.api.database import Base, get_db, make_engine
from setlister.api.main import app
from setlister.api.models import UserRecord

pytestmark = pytest.mark.integration


@pytest.fixture
def authed_client() -> Generator[TestClient]:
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

    yield client

    app.dependency_overrides.clear()


def test_submit_youtube_job_creates_a_queued_source(authed_client: TestClient) -> None:
    with (
        patch("setlister.api.routers.jobs.check_youtube_size", return_value=True),
        patch("setlister.api.routers.jobs.run_youtube_job"),
    ):
        response = authed_client.post("/jobs/youtube", json={"url": "https://youtube.com/watch?v=abc"})

    assert response.status_code == 202
    body = response.json()
    assert body["status"] == "queued"
    assert isinstance(body["jobId"], int)


def test_submit_youtube_job_rejects_oversized_video(authed_client: TestClient) -> None:
    with patch("setlister.api.routers.jobs.check_youtube_size", return_value=False):
        response = authed_client.post("/jobs/youtube", json={"url": "https://youtube.com/watch?v=huge"})

    assert response.status_code == 413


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

    response = client.post("/jobs/youtube", json={"url": "https://youtube.com/watch?v=abc"})

    assert response.status_code == 401
    app.dependency_overrides.clear()


def test_submit_youtube_job_schedules_background_processing(authed_client: TestClient) -> None:
    with (
        patch("setlister.api.routers.jobs.check_youtube_size", return_value=True),
        patch("setlister.api.routers.jobs.run_youtube_job") as mock_run,
    ):
        response = authed_client.post("/jobs/youtube", json={"url": "https://youtube.com/watch?v=abc"})

    job_id = response.json()["jobId"]
    mock_run.assert_called_once_with(job_id, "https://youtube.com/watch?v=abc")
