from collections.abc import Generator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import sessionmaker

from setlister.api.auth import SESSION_COOKIE_NAME, issue_session_token
from setlister.api.database import Base, get_db, make_engine
from setlister.api.main import app
from setlister.api.models import ChunkRecord, SourceRecord, UserRecord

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


def test_get_job_status_reports_progress_from_completed_chunk_count(authed_client):
    client, session_local = authed_client

    with session_local() as session:
        user = session.query(UserRecord).one()
        source = SourceRecord(user_id=user.id, status="segmenting")
        session.add(source)
        session.commit()
        for index, chunk_status in enumerate(("done", "done", "pending")):
            session.add(
                ChunkRecord(
                    source_id=source.id,
                    chunk_index=index,
                    status=chunk_status,
                    attempt_count=0,
                    audio_path=f"{index}.wav",
                )
            )
        session.commit()
        job_id = source.id

    response = client.get(f"/jobs/{job_id}")

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "segmenting"
    assert body["progressText"] == "처리 중 (2/3)"
    assert body["updatedAt"]
    assert [step["label"] for step in body["steps"]] == [
        "대기열 등록",
        "다운로드",
        "오디오 추출",
        "세그먼트 생성",
    ]
    assert [step["done"] for step in body["steps"]] == [True, True, True, True]


def test_get_job_status_marks_no_steps_done_for_a_still_queued_source(authed_client):
    client, session_local = authed_client

    with session_local() as session:
        user = session.query(UserRecord).one()
        source = SourceRecord(user_id=user.id, status="queued")
        session.add(source)
        session.commit()
        job_id = source.id

    response = client.get(f"/jobs/{job_id}")

    assert response.status_code == 200
    body = response.json()
    assert body["progressText"] == "대기 중"
    assert [step["done"] for step in body["steps"]] == [True, False, False, False]


def test_get_job_status_marks_every_step_done_for_a_finished_source(authed_client):
    client, session_local = authed_client

    with session_local() as session:
        user = session.query(UserRecord).one()
        source = SourceRecord(user_id=user.id, status="done")
        session.add(source)
        session.commit()
        job_id = source.id

    response = client.get(f"/jobs/{job_id}")

    assert response.status_code == 200
    body = response.json()
    assert body["progressText"] == "완료"
    assert [step["done"] for step in body["steps"]] == [True, True, True, True]


def test_get_job_status_marks_no_step_done_for_a_failed_source(authed_client):
    client, session_local = authed_client

    with session_local() as session:
        user = session.query(UserRecord).one()
        source = SourceRecord(user_id=user.id, status="failed")
        session.add(source)
        session.commit()
        job_id = source.id

    response = client.get(f"/jobs/{job_id}")

    assert response.status_code == 200
    body = response.json()
    assert body["progressText"] == "실패"
    assert [step["done"] for step in body["steps"]] == [False, False, False, False]


def test_get_job_status_returns_404_for_unknown_job_id(authed_client):
    client, _ = authed_client

    response = client.get("/jobs/999999")

    assert response.status_code == 404


def test_get_job_status_returns_404_for_another_users_job(authed_client):
    client, session_local = authed_client

    with session_local() as session:
        other_user = UserRecord(google_sub="sub-2", email="b@example.com")
        session.add(other_user)
        session.commit()
        source = SourceRecord(user_id=other_user.id, status="queued")
        session.add(source)
        session.commit()
        job_id = source.id

    response = client.get(f"/jobs/{job_id}")

    assert response.status_code == 404


def test_get_job_status_without_auth_returns_401():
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

    response = client.get("/jobs/1")

    assert response.status_code == 401
    app.dependency_overrides.clear()
