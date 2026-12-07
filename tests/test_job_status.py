from collections.abc import Generator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session, sessionmaker

from setlister.api.auth import SESSION_COOKIE_NAME, issue_session_token
from setlister.api.main import app
from setlister.db.database import Base, get_db, make_engine
from setlister.db.models import ChunkRecord, Platform, SourceRecord, SourceStatus, UserRecord

pytestmark = pytest.mark.integration


def test_recording_job_is_listed_and_has_no_completed_steps(
    authed_client: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, factory = authed_client
    with factory() as session:
        user = session.query(UserRecord).one()
        source = SourceRecord(user_id=user.id, status=SourceStatus.RECORDING, platform=Platform.YOUTUBE)
        session.add(source)
        session.commit()
        job_id = source.id

    response = client.get(f"/jobs/{job_id}")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "recording"
    assert body["progressText"] == "실시간 녹화 중"
    assert body["steps"] == [
        {"label": label, "done": False}
        for label in ["대기열 등록", "다운로드", "오디오 추출", "세그먼트 생성"]
    ]
    assert body["progress"] is None
    response = client.get("/jobs")
    assert response.status_code == 200
    assert response.json()["total"] == 1
    assert [(job["jobId"], job["status"]) for job in response.json()["jobs"]] == [(job_id, "recording")]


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
    assert body["progressText"] == "분석 중 (2/3)"
    assert body["progress"] == {"done": 2, "total": 3}
    assert body["updatedAt"]
    assert [step["label"] for step in body["steps"]] == [
        "대기열 등록",
        "다운로드",
        "오디오 추출",
        "세그먼트 생성",
    ]
    assert [step["done"] for step in body["steps"]] == [True, True, True, False]


@pytest.mark.parametrize(
    ("status", "text"),
    [
        (SourceStatus.QUEUED, "대기 중"),
        (SourceStatus.DOWNLOADING, "다운로드 중"),
        (SourceStatus.EXTRACTING_AUDIO, "오디오 추출 중"),
        (SourceStatus.SEGMENTING, "분석 중"),
        (SourceStatus.DONE, "완료"),
        (SourceStatus.PARTIAL, "부분 완료"),
        (SourceStatus.FAILED, "실패"),
    ],
)
def test_get_job_status_uses_the_shared_status_words(authed_client, status, text):
    client, session_local = authed_client

    with session_local() as session:
        user = session.query(UserRecord).one()
        source = SourceRecord(user_id=user.id, status=status)
        session.add(source)
        session.commit()
        job_id = source.id

    response = client.get(f"/jobs/{job_id}")

    assert response.status_code == 200
    assert response.json()["progressText"] == text


@pytest.mark.parametrize(
    ("status", "done_steps"),
    [
        (SourceStatus.QUEUED, [False, False, False, False]),
        (SourceStatus.DOWNLOADING, [True, False, False, False]),
        (SourceStatus.EXTRACTING_AUDIO, [True, True, False, False]),
        (SourceStatus.SEGMENTING, [True, True, True, False]),
        (SourceStatus.DONE, [True, True, True, True]),
        (SourceStatus.PARTIAL, [True, True, True, True]),
        (SourceStatus.FAILED, [False, False, False, False]),
    ],
)
def test_get_job_status_marks_a_step_done_only_after_its_stage_finished(authed_client, status, done_steps):
    client, session_local = authed_client

    with session_local() as session:
        user = session.query(UserRecord).one()
        source = SourceRecord(user_id=user.id, status=status)
        session.add(source)
        session.commit()
        job_id = source.id

    response = client.get(f"/jobs/{job_id}")

    assert response.status_code == 200
    steps = response.json()["steps"]
    assert [step["label"] for step in steps] == ["대기열 등록", "다운로드", "오디오 추출", "세그먼트 생성"]
    assert [step["done"] for step in steps] == done_steps


@pytest.mark.parametrize(
    ("status", "done_steps"),
    [
        (SourceStatus.QUEUED, [False, False, False]),
        (SourceStatus.DOWNLOADING, [True, False, False]),
        (SourceStatus.EXTRACTING_AUDIO, [True, False, False]),
        (SourceStatus.SEGMENTING, [True, True, False]),
        (SourceStatus.DONE, [True, True, True]),
        (SourceStatus.PARTIAL, [True, True, True]),
        (SourceStatus.FAILED, [False, False, False]),
    ],
)
def test_get_job_status_lists_three_steps_for_an_upload(authed_client, status, done_steps):
    client, session_local = authed_client

    with session_local() as session:
        user = session.query(UserRecord).one()
        source = SourceRecord(user_id=user.id, status=status, platform=Platform.UPLOAD)
        session.add(source)
        session.commit()
        job_id = source.id

    steps = client.get(f"/jobs/{job_id}").json()["steps"]

    assert [step["label"] for step in steps] == ["대기열 등록", "오디오 추출", "세그먼트 생성"]
    assert [step["done"] for step in steps] == done_steps


@pytest.mark.parametrize("platform", [Platform.YOUTUBE, None])
def test_get_job_status_keeps_four_steps_for_youtube_and_unknown_platform(authed_client, platform):
    client, session_local = authed_client

    with session_local() as session:
        user = session.query(UserRecord).one()
        source = SourceRecord(user_id=user.id, status=SourceStatus.EXTRACTING_AUDIO, platform=platform)
        session.add(source)
        session.commit()
        job_id = source.id

    steps = client.get(f"/jobs/{job_id}").json()["steps"]

    assert [step["label"] for step in steps] == ["대기열 등록", "다운로드", "오디오 추출", "세그먼트 생성"]
    assert [step["done"] for step in steps] == [True, True, False, False]


def test_get_job_status_reports_no_progress_without_chunks(authed_client):
    client, session_local = authed_client

    with session_local() as session:
        user = session.query(UserRecord).one()
        source = SourceRecord(user_id=user.id, status=SourceStatus.DOWNLOADING)
        session.add(source)
        session.commit()
        job_id = source.id

    response = client.get(f"/jobs/{job_id}")

    assert response.status_code == 200
    assert response.json()["progress"] is None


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
