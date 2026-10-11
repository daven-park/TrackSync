"""Job-id routes answer alike for a missing job, someone else's job and a signed-out caller (specs/025)."""

from collections.abc import Generator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import sessionmaker

from setlister.api.auth import SESSION_COOKIE_NAME, issue_session_token
from setlister.api.main import app
from setlister.db.database import Base, get_db, make_engine
from setlister.db.models import SourceRecord, SourceStatus, UserRecord

pytestmark = pytest.mark.integration

JOB_MISSING = "no job with that id"
VIDEO_MISSING = "no video with that id"

# (method, path with {id}, JSON body, detail of the 404)
ROUTES = [
    ("GET", "/jobs/{id}", None, JOB_MISSING),
    ("GET", "/timeline/{id}", None, VIDEO_MISSING),
    ("POST", "/jobs/{id}/tracks", {"startTime": 1, "title": "x"}, JOB_MISSING),
    ("PATCH", "/jobs/{id}/tracks/1", {"title": "y"}, JOB_MISSING),
    ("DELETE", "/jobs/{id}/tracks/1", None, JOB_MISSING),
]


@pytest.fixture
def client_and_other_job() -> Generator[tuple[TestClient, int]]:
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
        me = UserRecord(google_sub="sub-me", email="me@example.com")
        other = UserRecord(google_sub="sub-other", email="other@example.com")
        session.add_all([me, other])
        session.commit()
        source = SourceRecord(user_id=other.id, status=SourceStatus.DONE)
        session.add(source)
        session.commit()
        my_id, other_job_id = me.id, source.id

    client = TestClient(app)
    client.cookies.set(SESSION_COOKIE_NAME, issue_session_token(my_id))
    yield client, other_job_id
    app.dependency_overrides.clear()


@pytest.mark.parametrize(("method", "path", "body", "detail"), ROUTES)
def test_job_routes_answer_404_with_their_detail_for_missing_and_foreign_jobs(
    client_and_other_job, method, path, body, detail
):
    client, other_job_id = client_and_other_job

    for job_id in (999999, other_job_id):
        response = client.request(method, path.format(id=job_id), json=body)

        assert response.status_code == 404
        assert response.json() == {"detail": detail}


@pytest.mark.parametrize(("method", "path", "body", "detail"), ROUTES)
def test_job_routes_answer_401_before_looking_at_the_job(client_and_other_job, method, path, body, detail):
    client, other_job_id = client_and_other_job
    client.cookies.clear()

    for job_id in (999999, other_job_id):
        response = client.request(method, path.format(id=job_id), json=body)

        assert response.status_code == 401
