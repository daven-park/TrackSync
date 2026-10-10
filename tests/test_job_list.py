"""GET /jobs (specs/010)."""

import datetime
from collections.abc import Generator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, event
from sqlalchemy.orm import sessionmaker

from setlister.api.auth import SESSION_COOKIE_NAME, issue_session_token
from setlister.api.main import app
from setlister.db.database import Base, get_db, make_engine
from setlister.db.models import ChunkRecord, ChunkStatus, Platform, SourceRecord, SourceStatus, UserRecord

pytestmark = pytest.mark.integration


@pytest.fixture
def authed_client() -> Generator[tuple[TestClient, sessionmaker, Engine]]:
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

    yield client, session_local, engine

    app.dependency_overrides.clear()


def _add_chunks(session, source_id: int, statuses: list[ChunkStatus]) -> None:
    for index, status in enumerate(statuses):
        session.add(
            ChunkRecord(
                source_id=source_id,
                chunk_index=index,
                status=status,
                attempt_count=0,
                audio_path=f"{index}.wav",
            )
        )


def test_list_jobs_returns_my_jobs_newest_first(authed_client):
    client, session_local, _ = authed_client
    first = datetime.datetime(2026, 10, 10, 12, 0, 0)
    with session_local() as session:
        user = session.query(UserRecord).one()
        old = SourceRecord(
            user_id=user.id,
            status=SourceStatus.DONE,
            title="old broadcast",
            platform=Platform.YOUTUBE,
            duration_seconds=15158.0,
            created_at=first,
            updated_at=first + datetime.timedelta(minutes=5),
        )
        # Same created_at as `old`: the higher id comes first.
        tied = SourceRecord(user_id=user.id, status=SourceStatus.QUEUED, created_at=first, updated_at=first)
        newest = SourceRecord(
            user_id=user.id,
            status=SourceStatus.SEGMENTING,
            title="song.wav",
            platform=Platform.UPLOAD,
            created_at=first + datetime.timedelta(hours=1),
            updated_at=first + datetime.timedelta(hours=1, seconds=10),
        )
        session.add_all([old, tied, newest])
        session.commit()
        _add_chunks(
            session, newest.id, [ChunkStatus.DONE, ChunkStatus.DONE, ChunkStatus.PENDING, ChunkStatus.FAILED]
        )
        session.commit()
        ids = [newest.id, tied.id, old.id]

    response = client.get("/jobs")

    assert response.status_code == 200
    body = response.json()
    assert body["total"] == 3
    assert [job["jobId"] for job in body["jobs"]] == ids
    assert body["jobs"][0] == {
        "jobId": ids[0],
        "title": "song.wav",
        "platform": "upload",
        "status": "segmenting",
        "progress": {"done": 2, "total": 4},
        "durationSeconds": None,
        "createdAt": "2026-10-10T13:00:00Z",
        "updatedAt": "2026-10-10T13:00:10Z",
    }
    assert body["jobs"][1]["title"] is None
    assert body["jobs"][1]["platform"] is None
    assert body["jobs"][1]["progress"] is None
    assert body["jobs"][2]["durationSeconds"] == 15158.0
    assert body["jobs"][2]["updatedAt"] == "2026-10-10T12:05:00Z"


def test_list_jobs_counts_chunk_progress_without_a_query_per_job(authed_client):
    client, session_local, engine = authed_client
    with session_local() as session:
        user = session.query(UserRecord).one()
        for _ in range(3):
            source = SourceRecord(user_id=user.id, status=SourceStatus.SEGMENTING)
            session.add(source)
            session.commit()
            _add_chunks(session, source.id, [ChunkStatus.DONE, ChunkStatus.PENDING])
        session.commit()

    chunk_queries: list[str] = []

    @event.listens_for(engine, "before_cursor_execute")
    def record(conn, cursor, statement, parameters, context, executemany):
        if "FROM chunks" in statement:
            chunk_queries.append(statement)

    response = client.get("/jobs")

    assert [job["progress"] for job in response.json()["jobs"]] == [{"done": 1, "total": 2}] * 3
    assert len(chunk_queries) == 1


def test_list_jobs_caps_at_twenty_and_reports_total(authed_client):
    client, session_local, _ = authed_client
    start = datetime.datetime(2026, 10, 10, 12, 0, 0)
    with session_local() as session:
        user = session.query(UserRecord).one()
        for minute in range(25):
            session.add(
                SourceRecord(
                    user_id=user.id,
                    status=SourceStatus.DONE,
                    created_at=start + datetime.timedelta(minutes=minute),
                )
            )
        session.commit()

    body = client.get("/jobs").json()

    assert body["total"] == 25
    assert len(body["jobs"]) == 20
    # The 20 newest: minutes 24 down to 5.
    assert body["jobs"][0]["createdAt"] == "2026-10-10T12:24:00Z"
    assert body["jobs"][-1]["createdAt"] == "2026-10-10T12:05:00Z"


def test_list_jobs_excludes_other_users_jobs(authed_client):
    client, session_local, _ = authed_client
    with session_local() as session:
        me = session.query(UserRecord).one()
        other = UserRecord(google_sub="sub-2", email="b@example.com")
        session.add(other)
        session.commit()
        mine = SourceRecord(user_id=me.id, status=SourceStatus.DONE, title="mine")
        session.add_all(
            [
                mine,
                SourceRecord(user_id=other.id, status=SourceStatus.DONE, title="theirs"),
                SourceRecord(user_id=other.id, status=SourceStatus.QUEUED, title="theirs too"),
            ]
        )
        session.commit()
        my_id = mine.id

    body = client.get("/jobs").json()

    assert body["total"] == 1
    assert [job["jobId"] for job in body["jobs"]] == [my_id]


def test_list_jobs_without_auth_returns_401(authed_client):
    client, _, _ = authed_client
    client.cookies.clear()

    response = client.get("/jobs")

    assert response.status_code == 401
