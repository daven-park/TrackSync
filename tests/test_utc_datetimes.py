"""Every datetime the API returns carries a UTC marker (specs/011 R8)."""

from collections.abc import Generator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import sessionmaker

from setlister.api.auth import SESSION_COOKIE_NAME, issue_session_token
from setlister.api.main import app
from setlister.db.database import Base, get_db, make_engine
from setlister.db.models import SourceRecord, SourceStatus, UserRecord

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


def _has_utc_marker(value: str) -> bool:
    return value.endswith(("Z", "+00:00"))


def test_job_status_and_job_list_timestamps_end_with_a_utc_marker(authed_client):
    client, session_local = authed_client
    with session_local() as session:
        user = session.query(UserRecord).one()
        source = SourceRecord(user_id=user.id, status=SourceStatus.QUEUED)
        session.add(source)
        session.commit()
        job_id = source.id

    status_body = client.get(f"/jobs/{job_id}").json()
    list_body = client.get("/jobs").json()

    assert _has_utc_marker(status_body["updatedAt"])
    assert [_has_utc_marker(job["createdAt"]) for job in list_body["jobs"]] == [True]
    assert [_has_utc_marker(job["updatedAt"]) for job in list_body["jobs"]] == [True]
