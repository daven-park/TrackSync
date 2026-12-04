"""GET /jobs (specs/010)."""

import datetime
from collections.abc import Generator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, event
from sqlalchemy.orm import Session, sessionmaker

from setlister.api.auth import SESSION_COOKIE_NAME, issue_session_token
from setlister.api.main import app
from setlister.db.database import Base, get_db, make_engine
from setlister.db.models import (
    ChunkRecord,
    ChunkStatus,
    Platform,
    SourceRecord,
    SourceStatus,
    TrackKind,
    TrackMethod,
    TrackRecord,
    UserRecord,
)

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
        "thumbnailUrl": None,
        "status": "segmenting",
        "progress": {"done": 2, "total": 4},
        "trackCount": 0,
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
            session.add(TrackRecord(source_id=source.id, start_time=0.0, method=TrackMethod.MANUAL))
        session.commit()

    chunk_queries: list[str] = []
    track_queries: list[str] = []

    @event.listens_for(engine, "before_cursor_execute")
    def record(conn, cursor, statement, parameters, context, executemany):
        if "FROM chunks" in statement:
            chunk_queries.append(statement)
        if "FROM tracks" in statement:
            track_queries.append(statement)

    response = client.get("/jobs")

    jobs = response.json()["jobs"]
    assert [job["progress"] for job in jobs] == [{"done": 1, "total": 2}] * 3
    assert [job["trackCount"] for job in jobs] == [1] * 3
    assert len(chunk_queries) == 1
    assert len(track_queries) == 1


def test_list_jobs_includes_track_count(authed_client):
    client, session_local, _ = authed_client
    with session_local() as session:
        user = session.query(UserRecord).one()
        other = UserRecord(google_sub="sub-2", email="b@example.com")
        session.add(other)
        session.commit()
        two, none, theirs = (
            SourceRecord(user_id=owner, status=SourceStatus.DONE) for owner in (user.id, user.id, other.id)
        )
        session.add_all([two, none, theirs])
        session.commit()
        session.add_all(
            [
                TrackRecord(source_id=two.id, start_time=1.0, title="song", method=TrackMethod.MANUAL),
                TrackRecord(
                    source_id=two.id, start_time=2.0, method=TrackMethod.SEGMENT
                ),  # candidate counts too
                TrackRecord(source_id=theirs.id, start_time=1.0, method=TrackMethod.MANUAL),
            ]
        )
        session.commit()
        two_id, none_id = two.id, none.id

    counts = {job["jobId"]: job["trackCount"] for job in client.get("/jobs").json()["jobs"]}

    assert counts == {two_id: 2, none_id: 0}


def test_list_jobs_includes_thumbnail_url(authed_client):
    client, session_local, _ = authed_client
    with session_local() as session:
        user = session.query(UserRecord).one()
        with_thumbnail = SourceRecord(
            user_id=user.id,
            status=SourceStatus.DONE,
            thumbnail_url="https://i.ytimg.com/vi/abc/hqdefault.jpg",
        )
        without_thumbnail = SourceRecord(user_id=user.id, status=SourceStatus.DONE)
        session.add_all([with_thumbnail, without_thumbnail])
        session.commit()
        with_id, without_id = with_thumbnail.id, without_thumbnail.id

    urls = {job["jobId"]: job["thumbnailUrl"] for job in client.get("/jobs").json()["jobs"]}

    assert urls == {with_id: "https://i.ytimg.com/vi/abc/hqdefault.jpg", without_id: None}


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


def test_list_pages_with_limit_and_offset(
    authed_client: tuple[TestClient, sessionmaker[Session], Engine],
) -> None:
    client, session_local, _ = authed_client
    start = datetime.datetime(2026, 10, 10, 12, 0, 0)
    with session_local() as session:
        me = session.query(UserRecord).one()
        sources = [
            SourceRecord(
                user_id=me.id,
                status=SourceStatus.SEGMENTING,
                created_at=start + datetime.timedelta(minutes=minute),
            )
            for minute in range(25)
        ]
        session.add_all(sources)
        other = UserRecord(google_sub="sub-2", email="b@example.com")
        session.add(other)
        session.flush()
        session.add(SourceRecord(user_id=other.id, status=SourceStatus.DONE))
        _add_chunks(session, sources[4].id, [ChunkStatus.DONE, ChunkStatus.PENDING])
        session.add(TrackRecord(source_id=sources[4].id, start_time=0, method=TrackMethod.MANUAL))
        session.commit()
        ids = [source.id for source in reversed(sources)]

    response = client.get("/jobs?limit=10&offset=20")

    assert response.status_code == 200
    body = response.json()
    assert body["total"] == 25
    assert [job["jobId"] for job in body["jobs"]] == ids[20:]
    assert body["jobs"][0]["progress"] == {"done": 1, "total": 2}
    assert body["jobs"][0]["trackCount"] == 1
    default = client.get("/jobs").json()
    assert default["total"] == 25
    assert [job["jobId"] for job in default["jobs"]] == ids[:20]
    assert len(client.get("/jobs?limit=100&offset=0").json()["jobs"]) == 25
    assert client.get("/jobs?limit=1&offset=25").json() == {"total": 25, "jobs": []}


@pytest.mark.parametrize("query", ["limit=0", "limit=101", "offset=-1"])
def test_list_rejects_out_of_range_paging(
    authed_client: tuple[TestClient, sessionmaker[Session], Engine], query: str
) -> None:
    client, _, _ = authed_client

    response = client.get(f"/jobs?{query}")

    assert response.status_code == 422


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


def test_job_track_count_excludes_chapters(authed_client):
    client, session_local, _ = authed_client
    with session_local() as session:
        user = session.query(UserRecord).one()
        mixed = SourceRecord(user_id=user.id, status=SourceStatus.DONE)
        only_chapters = SourceRecord(user_id=user.id, status=SourceStatus.DONE)
        session.add_all([mixed, only_chapters])
        session.flush()
        session.add_all(
            [
                TrackRecord(
                    source_id=mixed.id,
                    start_time=0,
                    title="오프닝",
                    kind=TrackKind.CHAPTER,
                    method=TrackMethod.MANUAL,
                ),
                TrackRecord(source_id=mixed.id, start_time=30, method=TrackMethod.SEGMENT),
                TrackRecord(
                    source_id=only_chapters.id,
                    start_time=0,
                    title="오프닝",
                    kind=TrackKind.CHAPTER,
                    method=TrackMethod.MANUAL,
                ),
            ]
        )
        session.commit()
        mixed_id, only_chapters_id = mixed.id, only_chapters.id

    jobs = client.get("/jobs").json()["jobs"]

    assert {job["jobId"]: job["trackCount"] for job in jobs} == {mixed_id: 1, only_chapters_id: 0}
