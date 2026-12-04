from __future__ import annotations

import datetime

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine
from sqlalchemy.orm import Session, sessionmaker
from test_job_list import authed_client as authed_client

from setlister.db.models import NotificationKind, NotificationRecord, SourceRecord, SourceStatus, UserRecord

pytestmark = pytest.mark.integration


@pytest.mark.parametrize("signed_in", [True, False])
def test_list_notifications_newest_first_with_unread_count(
    authed_client: tuple[TestClient, sessionmaker[Session], Engine], signed_in: bool
) -> None:
    client, session_local, _ = authed_client
    if not signed_in:
        client.cookies.clear()
        response = client.get("/notifications")
        assert response.status_code == 401
        assert response.json() == {"detail": "not authenticated"}
        return
    empty = client.get("/notifications")
    assert empty.status_code == 200
    assert empty.json() == {"unreadCount": 0, "items": []}
    first = datetime.datetime(2026, 12, 5, 1, 2, 3, tzinfo=datetime.UTC)
    with session_local() as session:
        me = session.query(UserRecord).one()
        other = UserRecord(google_sub="other", email="other@example.com")
        session.add(other)
        session.flush()
        mine = SourceRecord(user_id=me.id, status=SourceStatus.DONE, title="240518 노래방송")
        untitled = SourceRecord(user_id=me.id, status=SourceStatus.DONE)
        theirs = SourceRecord(user_id=other.id, status=SourceStatus.DONE, title="private")
        session.add_all([mine, untitled, theirs])
        session.flush()
        kinds = [NotificationKind.JOB_DONE, NotificationKind.JOB_PARTIAL, NotificationKind.JOB_FAILED]
        notices = [
            NotificationRecord(
                user_id=me.id,
                source_id=mine.id if i % 2 == 0 else untitled.id,
                kind=kinds[i % 3],
                created_at=first + datetime.timedelta(seconds=i // 2),
                read_at=None if i in (0, 1, 24) else first,
            )
            for i in range(25)
        ]
        session.add_all(notices)
        session.add(
            NotificationRecord(
                user_id=other.id,
                source_id=theirs.id,
                kind=NotificationKind.JOB_DONE,
                created_at=first + datetime.timedelta(days=1),
            )
        )
        session.commit()
        expected = [
            {
                "id": notices[i].id,
                "kind": kinds[i % 3].value,
                "jobId": mine.id if i % 2 == 0 else untitled.id,
                "jobTitle": "240518 노래방송" if i % 2 == 0 else None,
                "createdAt": (first + datetime.timedelta(seconds=i // 2)).isoformat().replace("+00:00", "Z"),
                "read": i not in (0, 1, 24),
            }
            for i in range(24, 4, -1)
        ]
    response = client.get("/notifications")
    assert response.status_code == 200
    assert response.json() == {"unreadCount": 3, "items": expected}


@pytest.mark.parametrize("signed_in", [True, False])
def test_read_all_marks_only_my_notifications(
    authed_client: tuple[TestClient, sessionmaker[Session], Engine], signed_in: bool
) -> None:
    client, session_local, _ = authed_client
    if not signed_in:
        client.cookies.clear()
        response = client.post("/notifications/read-all")
        assert response.status_code == 401
        assert response.json() == {"detail": "not authenticated"}
        return
    past = datetime.datetime(2026, 1, 1)
    with session_local() as session:
        me = session.query(UserRecord).one()
        other = UserRecord(google_sub="other", email="other@example.com")
        session.add(other)
        session.flush()
        mine = SourceRecord(user_id=me.id, status=SourceStatus.DONE)
        theirs = SourceRecord(user_id=other.id, status=SourceStatus.DONE)
        session.add_all([mine, theirs])
        session.flush()
        notices = [
            NotificationRecord(
                user_id=user_id, source_id=source_id, kind=NotificationKind.JOB_DONE, read_at=read_at
            )
            for user_id, source_id, read_at in [
                (me.id, mine.id, None),
                (me.id, mine.id, past),
                (other.id, theirs.id, None),
                (other.id, theirs.id, past),
            ]
        ]
        session.add_all(notices)
        session.commit()
        ids = [notice.id for notice in notices]
    before = datetime.datetime.now(datetime.UTC).replace(tzinfo=None)
    response = client.post("/notifications/read-all")
    after = datetime.datetime.now(datetime.UTC).replace(tzinfo=None)
    assert response.status_code == 204
    assert response.content == b""
    assert client.get("/notifications").json()["unreadCount"] == 0
    with session_local() as session:
        dates = [session.get_one(NotificationRecord, key).read_at for key in ids]
        assert dates[0] is not None and before <= dates[0] <= after
        assert dates[1:] == [past, None, past]
    assert client.post("/notifications/read-all").status_code == 204
    with session_local() as session:
        assert [session.get_one(NotificationRecord, key).read_at for key in ids] == dates
