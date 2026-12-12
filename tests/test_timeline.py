"""
GET /timeline/{videoId} (specs/001 ING-9; `segments` became the classified segments in specs/015).
"""

from collections.abc import Generator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import sessionmaker

from setlister.api.auth import SESSION_COOKIE_NAME, issue_session_token
from setlister.api.main import app
from setlister.db.database import Base, get_db, make_engine
from setlister.db.models import (
    SegmentLabel,
    SegmentRecord,
    SourceLoudnessRecord,
    SourceRecord,
    SourceStatus,
    TrackMethod,
    TrackRecord,
    UserRecord,
)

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


def test_get_timeline_returns_classified_segments(authed_client):
    client, session_local = authed_client

    with session_local() as session:
        user = session.query(UserRecord).one()
        source = SourceRecord(user_id=user.id, status="done")
        other = SourceRecord(user_id=user.id, status="done")
        session.add_all([source, other])
        session.commit()
        # Inserted out of order; the other job's segment must not show up.
        for job_id, start, end, label, confidence in (
            (source.id, 1094.5, 1680.0, SegmentLabel.TALK, None),
            (source.id, 872.0, 1094.5, SegmentLabel.SINGING, 0.91),
            (other.id, 0.0, 30.0, SegmentLabel.BGM, 0.5),
        ):
            session.add(
                SegmentRecord(
                    source_id=job_id,
                    chunk_index=None,
                    start_time=start,
                    end_time=end,
                    label=label,
                    confidence=confidence,
                    model="fake@1",
                )
            )
        session.commit()
        video_id = source.id

    response = client.get(f"/timeline/{video_id}")

    assert response.status_code == 200
    # Only these four keys: the model and chunk bookkeeping stay inside.
    assert response.json()["segments"] == [
        {"startTime": 872.0, "endTime": 1094.5, "label": "singing", "confidence": 0.91},
        {"startTime": 1094.5, "endTime": 1680.0, "label": "talk", "confidence": None},
    ]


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
        "channelName": None,
        "durationSeconds": 15158.0,
        "tracks": [],
        "loudness": None,
    }


def test_get_timeline_leaves_pre_metadata_job_thumbnail_and_channel_null(authed_client):
    client, session_local = authed_client

    with session_local() as session:
        user = session.query(UserRecord).one()
        source = SourceRecord(user_id=user.id, status=SourceStatus.DONE)
        session.add(source)
        session.commit()
        video_id = source.id

    response = client.get(f"/timeline/{video_id}")

    assert response.status_code == 200
    body = response.json()
    assert body["platform"] is None
    assert body["thumbnailUrl"] is None
    assert body["channelName"] is None


def test_get_timeline_includes_thumbnail_and_channel_name(authed_client):
    client, session_local = authed_client

    with session_local() as session:
        user = session.query(UserRecord).one()
        source = SourceRecord(
            user_id=user.id,
            status="queued",
            thumbnail_url="https://i.ytimg.com/vi/abc/hqdefault.jpg",
            channel_name="모던 아이돌 채널",
        )
        session.add(source)
        session.commit()
        video_id = source.id

    response = client.get(f"/timeline/{video_id}")

    assert response.status_code == 200
    body = response.json()
    assert body["thumbnailUrl"] == "https://i.ytimg.com/vi/abc/hqdefault.jpg"
    assert body["channelName"] == "모던 아이돌 채널"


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
                    note="감동 레전드 구간 😭",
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
        "note": None,
        "confidence": 0.4,
        "kind": "song",
        "method": "segment",
    }
    assert tracks[1]["title"] == "사건의 지평선"
    assert tracks[1]["note"] == "감동 레전드 구간 😭"
    assert tracks[1]["method"] == "manual"


@pytest.mark.parametrize("values", [None, [], [0, 1, 85, 100]])
def test_timeline_includes_loudness_when_saved(authed_client, values):
    client, session_local = authed_client
    with session_local() as session:
        user = session.query(UserRecord).one()
        source = SourceRecord(user_id=user.id, status=SourceStatus.DONE)
        other = SourceRecord(user_id=user.id, status=SourceStatus.DONE)
        session.add_all([source, other])
        session.flush()
        session.add(SourceLoudnessRecord(source_id=other.id, values=[42]))
        if values is not None:
            session.add(SourceLoudnessRecord(source_id=source.id, values=values))
        session.commit()
        source_id = source.id

    response = client.get(f"/timeline/{source_id}")

    assert response.status_code == 200
    assert response.json()["loudness"] == values
