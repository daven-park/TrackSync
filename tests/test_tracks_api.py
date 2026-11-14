"""POST/PATCH/DELETE /jobs/{id}/tracks (specs/012)."""

from collections.abc import Generator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import sessionmaker

from setlister.api.auth import SESSION_COOKIE_NAME, issue_session_token
from setlister.api.main import app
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
from setlister.tracklist.schemas import TrackSnapshot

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
        "note": None,
        "confidence": None,
        "kind": "song",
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


def test_add_track_accepts_and_trims_a_note(authed_client):
    client, session_local = authed_client
    job_id = _add_source(session_local)

    response = client.post(
        f"/jobs/{job_id}/tracks",
        json={"startTime": 874, "title": "사건의 지평선", "note": " 감동 레전드 구간 😭 "},
    )

    assert response.status_code == 201
    assert response.json()["note"] == "감동 레전드 구간 😭"
    with session_local() as session:
        stored = session.get(TrackRecord, response.json()["id"])
        assert stored.note == "감동 레전드 구간 😭"


def test_add_and_update_track_normalize_a_blank_note_to_null(authed_client):
    client, session_local = authed_client
    job_id = _add_source(session_local)

    created = client.post(f"/jobs/{job_id}/tracks", json={"startTime": 1, "title": "x", "note": "   "})
    assert created.status_code == 201
    assert created.json()["note"] is None

    updated = client.patch(f"/jobs/{job_id}/tracks/{created.json()['id']}", json={"note": "   "})
    assert updated.status_code == 200
    assert updated.json()["note"] is None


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
        pytest.param({"startTime": 1, "title": "x", "note": "x" * 201}, None, id="note too long"),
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


def _add_track(session_local: sessionmaker, job_id: int, **fields: object) -> int:
    values = {
        "start_time": 874.0,
        "end_time": 1096.0,
        "title": "사건의 지평선",
        "artist": "윤하",
        "confidence": 0.8,
        "method": TrackMethod.SEGMENT,
        **fields,
    }
    with session_local() as session:
        track = TrackRecord(source_id=job_id, **values)
        session.add(track)
        session.commit()
        return track.id


def test_update_track_changes_only_sent_fields(authed_client):
    client, session_local = authed_client
    job_id = _add_source(session_local)
    track_id = _add_track(session_local, job_id)

    response = client.patch(f"/jobs/{job_id}/tracks/{track_id}", json={"title": "To. X"})

    assert response.status_code == 200
    assert response.json() == {
        "id": track_id,
        "startTime": 874.0,
        "endTime": 1096.0,
        "title": "To. X",
        "artist": "윤하",
        "note": None,
        "confidence": 0.8,
        "kind": "song",
        "method": "segment",
    }
    with session_local() as session:
        assert session.get(TrackRecord, track_id).title == "To. X"


def test_update_track_sets_and_clears_a_note(authed_client):
    client, session_local = authed_client
    job_id = _add_source(session_local)
    track_id = _add_track(session_local, job_id)

    set_response = client.patch(f"/jobs/{job_id}/tracks/{track_id}", json={"note": "감동 레전드 구간 😭"})
    assert set_response.status_code == 200
    assert set_response.json()["note"] == "감동 레전드 구간 😭"

    unchanged = client.patch(f"/jobs/{job_id}/tracks/{track_id}", json={})
    assert unchanged.json()["note"] == "감동 레전드 구간 😭"

    cleared = client.patch(f"/jobs/{job_id}/tracks/{track_id}", json={"note": None})
    assert cleared.status_code == 200
    assert cleared.json()["note"] is None


def test_update_track_of_another_job_returns_404(authed_client):
    client, session_local = authed_client
    mine = _add_source(session_local)
    other_job = _add_source(session_local)
    track_id = _add_track(session_local, other_job)

    wrong_job = client.patch(f"/jobs/{mine}/tracks/{track_id}", json={"title": "x"})
    missing = client.patch(f"/jobs/{mine}/tracks/999", json={"title": "x"})

    assert wrong_job.status_code == missing.status_code == 404
    assert wrong_job.json() == {"detail": "no track with that id"}


@pytest.mark.parametrize(
    ("body", "expected"),
    [
        pytest.param({"endTime": None}, {"endTime": None}, id="clear end"),
        pytest.param({"artist": None}, {"artist": None}, id="clear artist"),
        pytest.param({"artist": "  윤하 "}, {"artist": "윤하"}, id="trim artist"),
        pytest.param(
            {"startTime": 900, "endTime": 950}, {"startTime": 900.0, "endTime": 950.0}, id="move both"
        ),
        pytest.param({}, {}, id="empty body changes nothing"),
    ],
)
def test_update_track_applies_valid_results_including_nulls_that_clear(authed_client, body, expected):
    client, session_local = authed_client
    job_id = _add_source(session_local, duration=3600.0)
    track_id = _add_track(session_local, job_id)
    before = client.patch(f"/jobs/{job_id}/tracks/{track_id}", json={}).json()

    response = client.patch(f"/jobs/{job_id}/tracks/{track_id}", json=body)

    assert response.status_code == 200
    assert response.json() == {**before, **expected}


@pytest.mark.parametrize(
    ("body", "detail"),
    [
        pytest.param({"title": None}, None, id="null title"),
        pytest.param({"startTime": None}, None, id="null start"),
        pytest.param({"title": "  "}, None, id="blank title"),
        pytest.param({"artist": ""}, None, id="empty artist"),
        pytest.param({"note": "x" * 201}, None, id="note too long"),
        pytest.param({"startTime": -1}, None, id="negative start"),
        pytest.param({"method": "manual"}, None, id="unknown key"),
        pytest.param(
            {"startTime": 1096}, "endTime must be greater than startTime", id="start moves past stored end"
        ),
        pytest.param(
            {"endTime": 874}, "endTime must be greater than startTime", id="end moves to stored start"
        ),
        pytest.param(
            {"startTime": 3600, "endTime": None},
            "startTime must be less than the video duration",
            id="start at duration",
        ),
        pytest.param({"endTime": 3601}, "endTime must not exceed the video duration", id="end past duration"),
    ],
)
def test_update_track_clears_optional_fields_and_rejects_invalid_results(authed_client, body, detail):
    client, session_local = authed_client
    job_id = _add_source(session_local, duration=3600.0)
    track_id = _add_track(session_local, job_id)
    before = client.patch(f"/jobs/{job_id}/tracks/{track_id}", json={}).json()

    response = client.patch(f"/jobs/{job_id}/tracks/{track_id}", json=body)

    assert response.status_code == 422
    if detail is None:
        assert isinstance(response.json()["detail"], list)
    else:
        assert response.json() == {"detail": detail}
    assert client.patch(f"/jobs/{job_id}/tracks/{track_id}", json={}).json() == before


def test_delete_track_removes_it(authed_client):
    client, session_local = authed_client
    job_id = _add_source(session_local)
    track_id = _add_track(session_local, job_id)
    kept_id = _add_track(session_local, job_id, start_time=10.0)

    response = client.delete(f"/jobs/{job_id}/tracks/{track_id}")

    assert response.status_code == 204
    assert response.content == b""
    with session_local() as session:
        assert [track.id for track in session.query(TrackRecord).all()] == [kept_id]
    assert client.delete(f"/jobs/{job_id}/tracks/{track_id}").status_code == 404


CASES = [
    ("someone else's job", 404, "no job with that id"),
    ("missing job", 404, "no job with that id"),
    ("another job's track", 404, "no track with that id"),
    ("not logged in", 401, "not authenticated"),
]


@pytest.mark.parametrize(
    ("method", "case", "status", "detail"),
    [
        (method, *case)
        for method in ("POST", "PATCH", "DELETE")
        for case in CASES
        if not (method == "POST" and case[0] == "another job's track")  # a POST names no track
    ],
)
def test_track_endpoints_hide_jobs_and_tracks_the_user_does_not_own(
    authed_client, method, case, status, detail
):
    client, session_local = authed_client
    mine = _add_source(session_local)
    other_job = _add_source(session_local)
    with session_local() as session:
        stranger = UserRecord(google_sub="sub-2", email="b@example.com")
        session.add(stranger)
        session.commit()
        theirs = SourceRecord(user_id=stranger.id, status=SourceStatus.DONE)
        session.add(theirs)
        session.commit()
        theirs_id = theirs.id
    their_track = _add_track(session_local, theirs_id)
    other_track = _add_track(session_local, other_job)
    job_id, track_id = {
        "someone else's job": (theirs_id, their_track),
        "missing job": (999, 1),
        "another job's track": (mine, other_track),
        "not logged in": (mine, other_track),
    }[case]
    if case == "not logged in":
        client.cookies.clear()
    path = f"/jobs/{job_id}/tracks" + ("" if method == "POST" else f"/{track_id}")

    response = client.request(
        method, path, json=None if method == "DELETE" else {"startTime": 1, "title": "x", "kind": "chapter"}
    )

    assert (response.status_code, response.json()["detail"]) == (status, detail)
    with session_local() as session:
        assert session.get(TrackRecord, their_track).title == "사건의 지평선"
        assert session.get(TrackRecord, other_track).title == "사건의 지평선"
        assert session.query(TrackRecord).count() == 2


def test_manual_track_changes_are_not_recorded(authed_client):
    client, session_local = authed_client
    job_id = _add_source(session_local)
    edited_id = _add_track(session_local, job_id, method=TrackMethod.MANUAL)
    deleted_id = _add_track(session_local, job_id, method=TrackMethod.MANUAL, start_time=10.0)

    assert client.patch(f"/jobs/{job_id}/tracks/{edited_id}", json={"title": "고친 곡명"}).status_code == 200
    assert client.delete(f"/jobs/{job_id}/tracks/{deleted_id}").status_code == 204

    with session_local() as session:
        assert session.query(TrackCorrectionRecord).count() == 0


def _corrections(session_local: sessionmaker) -> list[TrackCorrectionRecord]:
    with session_local() as session:
        return session.query(TrackCorrectionRecord).order_by(TrackCorrectionRecord.id).all()


def test_updating_a_machine_track_records_a_correction(authed_client):
    client, session_local = authed_client
    job_id = _add_source(session_local)
    track_id = _add_track(session_local, job_id, title=None, artist=None)

    response = client.patch(f"/jobs/{job_id}/tracks/{track_id}", json={"title": "사건의 지평선"})

    assert response.status_code == 200
    (correction,) = _corrections(session_local)
    with session_local() as session:
        user_id = session.query(UserRecord).filter_by(google_sub="sub-1").one().id
    assert (correction.action, correction.track_id, correction.source_id, correction.user_id) == (
        CorrectionAction.UPDATE,
        track_id,
        job_id,
        user_id,
    )
    before = TrackSnapshot.model_validate(correction.before_json)
    after = TrackSnapshot.model_validate(correction.after_json)
    assert (before.title, before.start_time, before.end_time) == (None, 874.0, 1096.0)
    assert (before.confidence, before.method) == (0.8, TrackMethod.SEGMENT)
    assert after == before.model_copy(update={"title": "사건의 지평선"})


def test_updating_a_machine_tracks_note_records_a_correction(authed_client):
    client, session_local = authed_client
    job_id = _add_source(session_local)
    track_id = _add_track(session_local, job_id)

    response = client.patch(f"/jobs/{job_id}/tracks/{track_id}", json={"note": "감동 레전드 구간 😭"})

    assert response.status_code == 200
    (correction,) = _corrections(session_local)
    before = TrackSnapshot.model_validate(correction.before_json)
    after = TrackSnapshot.model_validate(correction.after_json)
    assert before.note is None
    assert after.note == "감동 레전드 구간 😭"
    assert after == before.model_copy(update={"note": "감동 레전드 구간 😭"})


def test_deleting_a_machine_track_records_a_correction(authed_client):
    client, session_local = authed_client
    job_id = _add_source(session_local)
    track_id = _add_track(session_local, job_id, title=None, artist=None)

    assert client.delete(f"/jobs/{job_id}/tracks/{track_id}").status_code == 204

    (correction,) = _corrections(session_local)
    assert (correction.action, correction.track_id, correction.source_id) == (
        CorrectionAction.DELETE,
        None,
        job_id,
    )
    assert correction.after_json is None
    before = TrackSnapshot.model_validate(correction.before_json)
    assert (before.start_time, before.end_time, before.title, before.method) == (
        874.0,
        1096.0,
        None,
        TrackMethod.SEGMENT,
    )


def test_rejected_update_leaves_no_correction(authed_client):
    client, session_local = authed_client
    job_id = _add_source(session_local)
    track_id = _add_track(session_local, job_id)

    response = client.patch(f"/jobs/{job_id}/tracks/{track_id}", json={"title": "고친 곡명", "endTime": 100})

    assert response.status_code == 422
    assert _corrections(session_local) == []
    with session_local() as session:
        assert session.get(TrackRecord, track_id).title == "사건의 지평선"


@pytest.mark.parametrize("body", [{}, {"title": "사건의 지평선", "endTime": 1096}])
def test_unchanged_update_leaves_no_correction(authed_client, body):
    client, session_local = authed_client
    job_id = _add_source(session_local)
    track_id = _add_track(session_local, job_id)

    assert client.patch(f"/jobs/{job_id}/tracks/{track_id}", json=body).status_code == 200

    assert _corrections(session_local) == []


def test_deleting_a_track_detaches_its_earlier_corrections(authed_client):
    client, session_local = authed_client
    job_id = _add_source(session_local)
    track_id = _add_track(session_local, job_id, title=None, artist=None)
    other_id = _add_track(session_local, job_id, title=None, artist=None, start_time=10.0, end_time=20.0)
    assert client.patch(f"/jobs/{job_id}/tracks/{track_id}", json={"title": "고친 곡명"}).status_code == 200
    assert client.patch(f"/jobs/{job_id}/tracks/{other_id}", json={"title": "남는 트랙"}).status_code == 200

    assert client.delete(f"/jobs/{job_id}/tracks/{track_id}").status_code == 204

    assert [(c.action, c.track_id, c.source_id) for c in _corrections(session_local)] == [
        (CorrectionAction.UPDATE, None, job_id),  # its track is gone, the row stays
        (CorrectionAction.UPDATE, other_id, job_id),  # another track's correction is untouched
        (CorrectionAction.DELETE, None, job_id),
    ]


@pytest.mark.parametrize("kind", [None, "song", "chapter"])
def test_create_track_kind(authed_client, kind):
    client, session_local = authed_client
    job_id = _add_source(session_local)
    body = {"startTime": 0, "title": " 오프닝 "}
    if kind is not None:
        body["kind"] = kind

    response = client.post(f"/jobs/{job_id}/tracks", json=body)

    assert response.status_code == 201
    saved = response.json()
    assert saved["kind"] == (kind or "song")
    assert (saved["title"], saved["artist"], saved["confidence"], saved["method"]) == (
        "오프닝",
        None,
        None,
        "manual",
    )
    assert client.get(f"/timeline/{job_id}").json()["tracks"] == [saved]
    with session_local() as session:
        assert session.get(TrackRecord, saved["id"]).kind.value == (kind or "song")


@pytest.mark.parametrize(
    "fields,detail",
    [
        ({"artist": "가수"}, "chapter artist must be null"),
        ({"title": " "}, None),
        ({"title": None}, None),
        ({"kind": "talk"}, None),
        ({"kind": None}, None),
        ({"title": "x" * 201}, None),
    ],
)
def test_create_chapter_rejects_invalid_values(authed_client, fields, detail):
    client, session_local = authed_client
    job_id = _add_source(session_local)

    response = client.post(
        f"/jobs/{job_id}/tracks", json={"startTime": 0, "title": "오프닝", "kind": "chapter", **fields}
    )

    assert response.status_code == 422
    if detail is None:
        assert isinstance(response.json()["detail"], list)
    else:
        assert response.json() == {"detail": detail}
    with session_local() as session:
        assert session.query(TrackRecord).count() == 0


@pytest.mark.parametrize(
    "fields,expected,detail",
    [
        (
            {"kind": "chapter", "artist": None},
            {"kind": "chapter", "artist": None, "method": "manual", "confidence": None},
            None,
        ),
        ({"kind": "song"}, {"kind": "song"}, None),
        ({}, {}, None),
        ({"kind": "chapter"}, None, "chapter artist must be null"),
        ({"kind": None}, None, None),
        ({"kind": "talk"}, None, None),
    ],
)
def test_patch_track_kind(authed_client, fields, expected, detail):
    client, session_local = authed_client
    job_id = _add_source(session_local)
    track_id = _add_track(session_local, job_id)
    path = f"/jobs/{job_id}/tracks/{track_id}"
    before = client.get(f"/timeline/{job_id}").json()["tracks"][0]

    response = client.patch(path, json=fields)

    if expected is None:
        assert response.status_code == 422
        if detail is None:
            assert isinstance(response.json()["detail"], list)
        else:
            assert response.json() == {"detail": detail}
        assert client.get(f"/timeline/{job_id}").json()["tracks"] == [before]
        assert _corrections(session_local) == []
    else:
        assert response.status_code == 200
        assert response.json() == {**before, **expected}
        if fields.get("kind") == "chapter":
            assert client.patch(path, json={"note": "메모"}).json()["kind"] == "chapter"
            assert client.patch(path, json={"artist": "가수"}).status_code == 422
            assert client.patch(path, json={"kind": "song"}).json()["method"] == "manual"


def test_kind_conversion_records_a_correction(authed_client):
    client, session_local = authed_client
    job_id = _add_source(session_local)
    track_id = _add_track(session_local, job_id, title=None, artist=None)
    path = f"/jobs/{job_id}/tracks/{track_id}"

    assert client.patch(path, json={"kind": "chapter"}).json() == {"detail": "chapter title is required"}
    assert _corrections(session_local) == []
    response = client.patch(path, json={"kind": "chapter", "title": "토크"})

    assert response.status_code == 200
    (record,) = _corrections(session_local)
    before = TrackSnapshot.model_validate(record.before_json)
    after = TrackSnapshot.model_validate(record.after_json)
    assert (before.kind.value, before.method, before.confidence) == ("song", TrackMethod.SEGMENT, 0.8)
    assert (after.kind.value, after.method, after.confidence, after.title) == (
        "chapter",
        TrackMethod.MANUAL,
        None,
        "토크",
    )
