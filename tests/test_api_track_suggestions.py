from collections.abc import Generator
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session, sessionmaker

from setlister.api.auth import SESSION_COOKIE_NAME, issue_session_token
from setlister.api.main import app
from setlister.api.schemas import TrackSuggestionOut
from setlister.catalog.models import Song
from setlister.db.database import Base, get_db, make_engine
from setlister.db.models import (
    CorrectionAction,
    SourceRecord,
    SourceStatus,
    TrackCorrectionRecord,
    TrackMethod,
    TrackRecord,
    UserRecord,
)
from setlister.recognition.bundle import SUGGESTION_CONFIDENCE
from setlister.tracklist.service import list_track_suggestions, save_track_suggestions

pytestmark = pytest.mark.integration


@pytest.fixture
def jobs() -> Generator[tuple[TestClient, sessionmaker[Session], str, str, int, str]]:
    engine = make_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    sessions = sessionmaker(bind=engine)

    def override() -> Generator[Session]:
        with sessions() as session:
            yield session

    with sessions() as session:
        owner = UserRecord(google_sub="suggestions-1", email="owner@example.test")
        outsider = UserRecord(google_sub="suggestions-2", email="outsider@example.test")
        session.add_all([owner, outsider])
        session.flush()
        mine = SourceRecord(user_id=owner.id, status=SourceStatus.DONE)
        other = SourceRecord(user_id=outsider.id, status=SourceStatus.DONE)
        session.add_all([mine, other])
        session.flush()
        track = TrackRecord(
            source_id=mine.id, start_time=0, end_time=45, method=TrackMethod.SEGMENT, confidence=0.8
        )
        other_track = TrackRecord(source_id=other.id, start_time=0, end_time=45, method=TrackMethod.SEGMENT)
        session.add_all([track, other_track])
        session.flush()
        first = Song(song_id="song-a", title="첫 번째 곡", artist="Artist A")
        second = Song(song_id="song-b", title="두 번째 곡", artist="Artist B")
        save_track_suggestions(session, track, [first, second])
        save_track_suggestions(session, other_track, [second])
        session.commit()
        path = f"/jobs/{mine.id}/tracks/{track.id}/confirm-suggestion"
        foreign = f"/jobs/{other.id}/tracks/{other_track.id}/confirm-suggestion"
        foreign_id = list_track_suggestions(session, other.id)[other_track.id][0].id
        job_id = mine.id
        token = issue_session_token(owner.id)

    app.dependency_overrides[get_db] = override
    try:
        client = TestClient(app)
        client.cookies.set(SESSION_COOKIE_NAME, token)
        yield client, sessions, path, foreign, job_id, foreign_id
    finally:
        app.dependency_overrides.pop(get_db)
        engine.dispose()


def test_owner_confirms_once(jobs) -> None:
    client, sessions, path, _, job_id, _ = jobs
    [track] = client.get(f"/timeline/{job_id}").json()["tracks"]
    first, second = track["suggestions"]
    assert (first["title"], second["title"]) == ("첫 번째 곡", "두 번째 곡")
    assert set(first) == {"id", "title", "artist", "score", "lowConfidence"} and track["title"] is None
    assert first["score"] is None and first["lowConfidence"] is False

    response = client.post(path, json={"suggestionId": second["id"]})
    assert response.status_code == 200, response.text
    saved = response.json()
    assert (saved["title"], saved["artist"], saved["confidence"], saved["method"]) == (
        "두 번째 곡",
        "Artist B",
        None,
        "segment",
    )
    assert "suggestions" not in saved
    assert client.get(f"/timeline/{job_id}").json()["tracks"] == [saved]
    assert client.post(path, json={"suggestionId": first["id"]}).status_code == 409
    assert client.post(path, json={"suggestionId": second["id"]}).status_code == 409

    with sessions() as session:
        log = session.query(TrackCorrectionRecord).one()
        assert log.action is CorrectionAction.UPDATE and log.source_id == job_id
        assert log.before_json["title"] is None
        assert log.after_json is not None and log.after_json["title"] == saved["title"]


def test_rejects_invalid_access(jobs) -> None:
    client, _, path, foreign, _, foreign_id = jobs
    assert client.post(foreign, json={"suggestionId": foreign_id}).status_code == 404
    assert client.post(path, json={"suggestionId": foreign_id}).status_code == 409
    assert client.post(path, json={"suggestionId": str(uuid4())}).status_code == 409
    assert client.post(path, json={"suggestionId": "bad"}).status_code == 422
    client.cookies.clear()
    assert client.post(path, json={"suggestionId": str(uuid4())}).status_code == 401


def test_timeline_suggestions_carry_score_and_low_confidence(jobs) -> None:
    client, sessions, _, _, job_id, _ = jobs
    with sessions() as session:
        track = TrackRecord(source_id=job_id, start_time=50, end_time=80, method=TrackMethod.SEGMENT)
        session.add(track)
        session.flush()
        songs = [Song(song_id=key, title=f"Song {key}", artist="Artist") for key in "ABC"]
        save_track_suggestions(session, track, songs, [0.9, 0.7, 0.5])
        session.commit()
        track_id = track.id
    response = client.get(f"/timeline/{job_id}")
    assert response.status_code == 200
    tracks = response.json()["tracks"]
    scored = next(item for item in tracks if item["id"] == track_id)
    assert [item["score"] for item in scored["suggestions"]] == [0.9, 0.7, 0.5]
    assert [item["lowConfidence"] for item in scored["suggestions"]] == [False, False, True]
    assert [item["title"] for item in scored["suggestions"]] == ["Song A", "Song B", "Song C"]
    legacy = next(item for item in tracks if item["id"] != track_id)
    for item in legacy["suggestions"]:
        assert item["score"] is None
        assert item["lowConfidence"] is False


@pytest.mark.parametrize(
    "score, expected",
    [(None, False), (0.5, True), (0.69, True), (SUGGESTION_CONFIDENCE, False), (0.9, False)],
)
def test_low_confidence_is_recalculated_from_score(score: float | None, expected: bool) -> None:
    suggestion = TrackSuggestionOut(
        id="a", title="Title", artist="Artist", score=score, lowConfidence=not expected
    )
    assert suggestion.low_confidence is expected
    assert suggestion.model_dump(by_alias=True)["lowConfidence"] is expected


@pytest.mark.parametrize("timing", [{"startTime": 4.0}, {"endTime": 40.0}])
def test_timing_change_invalidates_old_suggestions(jobs, timing: dict[str, float]) -> None:
    client, _, confirm_path, _, job_id, _ = jobs
    edit_path = confirm_path.removesuffix("/confirm-suggestion")
    before = client.get(f"/timeline/{job_id}").json()["tracks"][0]["suggestions"]
    assert client.patch(edit_path, json={"note": "메모"}).status_code == 200
    assert client.get(f"/timeline/{job_id}").json()["tracks"][0]["suggestions"] == before

    assert client.patch(edit_path, json=timing).status_code == 200
    [edited] = client.get(f"/timeline/{job_id}").json()["tracks"]
    assert "suggestions" not in edited and edited["title"] is None
    assert client.post(confirm_path, json={"suggestionId": before[0]["id"]}).status_code == 409
