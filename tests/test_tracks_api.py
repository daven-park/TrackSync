"""POST/PATCH/DELETE /jobs/{id}/tracks (specs/012)."""

from collections.abc import Generator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import sessionmaker

from setlister.api.auth import SESSION_COOKIE_NAME, issue_session_token
from setlister.api.main import app
from setlister.db.database import Base, get_db, make_engine
from setlister.db.models import SourceRecord, SourceStatus, TrackMethod, TrackRecord, UserRecord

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


def _add_source(session_local: sessionmaker, duration: float | None = None) -> int:
    with session_local() as session:
        user = session.query(UserRecord).filter_by(google_sub="sub-1").one()
        source = SourceRecord(user_id=user.id, status=SourceStatus.DONE, duration_seconds=duration)
        session.add(source)
        session.commit()
        return source.id


def test_add_track_creates_a_manual_track(authed_client):
    client, session_local = authed_client
    job_id = _add_source(session_local)

    response = client.post(
        f"/jobs/{job_id}/tracks", json={"startTime": 874, "title": "사건의 지평선", "artist": "윤하"}
    )

    assert response.status_code == 201
    body = response.json()
    assert body == {
        "id": body["id"],
        "startTime": 874.0,
        "endTime": None,
        "title": "사건의 지평선",
        "artist": "윤하",
        "confidence": None,
        "method": "manual",
    }
    with session_local() as session:
        stored = session.get(TrackRecord, body["id"])
        assert (stored.source_id, stored.start_time, stored.title, stored.method) == (
            job_id,
            874.0,
            "사건의 지평선",
            TrackMethod.MANUAL,
        )


def test_add_track_to_a_job_that_does_not_exist_returns_404(authed_client):
    client, _ = authed_client

    response = client.post("/jobs/999/tracks", json={"startTime": 1, "title": "x"})

    assert response.status_code == 404
    assert response.json() == {"detail": "no job with that id"}


@pytest.mark.parametrize(
    ("body", "detail"),
    [
        pytest.param({"startTime": 1}, None, id="missing title"),
        pytest.param({"startTime": -1, "title": "x"}, None, id="negative start"),
        pytest.param(
            {"startTime": 100, "endTime": 100, "title": "x"},
            "endTime must be greater than startTime",
            id="end equals start",
        ),
        pytest.param(
            {"startTime": 100, "endTime": 50, "title": "x"},
            "endTime must be greater than startTime",
            id="end before start",
        ),
        pytest.param(
            {"startTime": 3600, "title": "x"},
            "startTime must be less than the video duration",
            id="start at duration",
        ),
        pytest.param(
            {"startTime": 100, "endTime": 3601, "title": "x"},
            "endTime must not exceed the video duration",
            id="end past duration",
        ),
        pytest.param({"startTime": 1, "title": "   "}, None, id="blank title"),
        pytest.param({"startTime": 1, "title": "x" * 201}, None, id="title too long"),
        pytest.param({"startTime": 1, "title": "x", "artist": " "}, None, id="blank artist"),
        pytest.param({"startTime": 1, "title": "x", "artist": ""}, None, id="empty artist"),
        pytest.param({"startTime": 1, "title": None}, None, id="null title"),
        pytest.param({"startTime": 1, "title": "x", "method": "segment"}, None, id="unknown key"),
    ],
)
def test_add_track_rejects_invalid_values(authed_client, body, detail):
    client, session_local = authed_client
    job_id = _add_source(session_local, duration=3600.0)

    response = client.post(f"/jobs/{job_id}/tracks", json=body)

    assert response.status_code == 422
    if detail is None:
        assert isinstance(response.json()["detail"], list)
    else:
        assert response.json() == {"detail": detail}
    with session_local() as session:
        assert session.query(TrackRecord).count() == 0


def test_add_track_trims_text_and_skips_duration_rules_when_the_length_is_unknown(authed_client):
    client, session_local = authed_client
    job_id = _add_source(session_local, duration=None)

    response = client.post(
        f"/jobs/{job_id}/tracks",
        json={"startTime": 99999, "endTime": 100000, "title": "  사건의 지평선 ", "artist": " 윤하 "},
    )

    assert response.status_code == 201
    assert (response.json()["title"], response.json()["artist"]) == ("사건의 지평선", "윤하")


def test_add_track_accepts_an_end_time_exactly_at_the_video_length(authed_client):
    client, session_local = authed_client
    job_id = _add_source(session_local, duration=3600.0)

    response = client.post(f"/jobs/{job_id}/tracks", json={"startTime": 3000, "endTime": 3600, "title": "x"})

    assert response.status_code == 201
    assert response.json()["endTime"] == 3600.0
