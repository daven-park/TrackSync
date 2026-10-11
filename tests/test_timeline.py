"""
GET /timeline/{videoId} (specs/001 ING-9).

Design decision (per the task's explicit "결정해서 테스트에 명시" instruction):
segments include *every* chunk, not just completed ones, distinguished by
their own `status` field. Task 7/8's chunk processing hasn't landed a
segment-by-segment UI yet, and hiding in-progress chunks would make it
impossible for the frontend to show incremental progress on the timeline
itself while Task 12's status poll is still running.
"""

from collections.abc import Generator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import sessionmaker

from setlister.api.auth import SESSION_COOKIE_NAME, issue_session_token
from setlister.api.main import app
from setlister.db.database import Base, get_db, make_engine
from setlister.db.models import ChunkRecord, SourceRecord, TrackMethod, TrackRecord, UserRecord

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


def test_get_timeline_returns_all_chunks_in_time_order(authed_client):
    client, session_local = authed_client

    with session_local() as session:
        user = session.query(UserRecord).one()
        source = SourceRecord(user_id=user.id, status="segmenting")
        session.add(source)
        session.commit()
        # Inserted out of order to prove the response is sorted by chunk_index.
        for index, (chunk_status, start, end) in (
            (1, ("pending", 615.0, 1215.0)),
            (0, ("done", 0.0, 615.0)),
        ):
            session.add(
                ChunkRecord(
                    source_id=source.id,
                    chunk_index=index,
                    status=chunk_status,
                    attempt_count=0,
                    audio_path=f"{index}.wav",
                    start_time=start,
                    end_time=end,
                )
            )
        session.commit()
        video_id = source.id

    response = client.get(f"/timeline/{video_id}")

    assert response.status_code == 200
    body = response.json()
    assert [s["status"] for s in body["segments"]] == ["done", "pending"]
    assert body["segments"][0] == {"startTime": 0.0, "endTime": 615.0, "status": "done"}
    assert body["segments"][1] == {"startTime": 615.0, "endTime": 1215.0, "status": "pending"}


def test_get_timeline_returns_empty_segments_before_chunking_completes(authed_client):
    client, session_local = authed_client

    with session_local() as session:
        user = session.query(UserRecord).one()
        source = SourceRecord(user_id=user.id, status="downloading")
        session.add(source)
        session.commit()
        video_id = source.id

    response = client.get(f"/timeline/{video_id}")

    assert response.status_code == 200
    assert response.json()["segments"] == []


def test_get_timeline_returns_404_for_unknown_video_id(authed_client):
    client, _ = authed_client

    response = client.get("/timeline/999999")

    assert response.status_code == 404


def test_get_timeline_returns_404_for_another_users_video(authed_client):
    client, session_local = authed_client

    with session_local() as session:
        other_user = UserRecord(google_sub="sub-2", email="b@example.com")
        session.add(other_user)
        session.commit()
        source = SourceRecord(user_id=other_user.id, status="queued")
        session.add(source)
        session.commit()
        video_id = source.id

    response = client.get(f"/timeline/{video_id}")

    assert response.status_code == 404


def test_get_timeline_without_auth_returns_401():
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

    response = client.get("/timeline/1")

    assert response.status_code == 401
    app.dependency_overrides.clear()


def test_get_timeline_includes_video_metadata(authed_client):
    client, session_local = authed_client

    with session_local() as session:
        user = session.query(UserRecord).one()
        source = SourceRecord(
            user_id=user.id,
            status="queued",
            title="240518 노래방송 다시보기",
            platform="youtube",
            source_url="https://www.youtube.com/watch?v=abc",
            duration_seconds=15158.0,
        )
        session.add(source)
        session.commit()
        video_id = source.id

    response = client.get(f"/timeline/{video_id}")

    assert response.status_code == 200
    assert response.json() == {
        "segments": [],
        "sourceTitle": "240518 노래방송 다시보기",
        "platform": "youtube",
        "sourceUrl": "https://www.youtube.com/watch?v=abc",
        "thumbnailUrl": None,
        "durationSeconds": 15158.0,
        "tracks": [],
    }


def test_get_timeline_includes_tracks_in_order(authed_client):
    client, session_local = authed_client

    with session_local() as session:
        user = session.query(UserRecord).one()
        source = SourceRecord(user_id=user.id, status="done")
        other = SourceRecord(user_id=user.id, status="done")
        session.add_all([source, other])
        session.commit()
        # Inserted out of order; the other job's track must not show up.
        session.add_all(
            [
                TrackRecord(
                    source_id=source.id,
                    start_time=874.0,
                    end_time=1096.0,
                    title="사건의 지평선",
                    artist="윤하",
                    method=TrackMethod.MANUAL,
                ),
                TrackRecord(source_id=source.id, start_time=10.0, confidence=0.4, method=TrackMethod.SEGMENT),
                TrackRecord(source_id=other.id, start_time=0.0, method=TrackMethod.MANUAL),
            ]
        )
        session.commit()
        video_id = source.id

    tracks = client.get(f"/timeline/{video_id}").json()["tracks"]

    assert [track["startTime"] for track in tracks] == [10.0, 874.0]
    assert tracks[0] == {
        "id": tracks[0]["id"],
        "startTime": 10.0,
        "endTime": None,
        "title": None,
        "artist": None,
        "confidence": 0.4,
        "method": "segment",
    }
    assert tracks[1]["title"] == "사건의 지평선"
    assert tracks[1]["method"] == "manual"
