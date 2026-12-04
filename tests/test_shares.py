import re

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine
from sqlalchemy.orm import Session, sessionmaker
from test_job_list import authed_client as authed_client

from setlister.db.models import SourceRecord, SourceStatus, UserRecord

pytestmark = pytest.mark.integration


def test_create_share_is_idempotent_and_readable(
    authed_client: tuple[TestClient, sessionmaker[Session], Engine],
) -> None:
    client, session_local, _ = authed_client
    with session_local() as session:
        me = session.query(UserRecord).one()
        source = SourceRecord(user_id=me.id, status=SourceStatus.DONE)
        session.add(source)
        session.commit()
        job_id = source.id

    path = f"/jobs/{job_id}/share"
    before = client.get(path)
    assert before.status_code == 200
    assert before.json() == {"token": None}

    created = client.post(path)
    assert created.status_code == 200
    token = created.json()["token"]
    assert isinstance(token, str)
    assert len(token) == 32
    assert re.fullmatch(r"[A-Za-z0-9_-]{32}", token)
    assert created.json() == {"token": token}

    repeated = client.post(path)
    assert repeated.status_code == 200
    assert repeated.json() == {"token": token}
    fetched = client.get(path)
    assert fetched.status_code == 200
    assert fetched.json() == {"token": token}


def test_share_routes_require_owner(
    authed_client: tuple[TestClient, sessionmaker[Session], Engine],
) -> None:
    client, session_local, _ = authed_client
    with session_local() as session:
        me = session.query(UserRecord).one()
        other = UserRecord(google_sub="sub-2", email="b@example.com")
        session.add(other)
        session.flush()
        mine = SourceRecord(user_id=me.id, status=SourceStatus.DONE)
        theirs = SourceRecord(user_id=other.id, status=SourceStatus.DONE)
        session.add_all([mine, theirs])
        session.commit()
        mine_id, theirs_id = mine.id, theirs.id

    for method in (client.get, client.post):
        for job_id in (theirs_id, theirs_id + 1):
            response = method(f"/jobs/{job_id}/share")
            assert response.status_code == 404
            assert response.json() == {"detail": "no job with that id"}

    client.cookies.clear()
    for method in (client.get, client.post):
        for job_id in (mine_id, theirs_id, theirs_id + 1):
            response = method(f"/jobs/{job_id}/share")
            assert response.status_code == 401
            assert response.json() == {"detail": "not authenticated"}
