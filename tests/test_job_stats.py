from __future__ import annotations

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine
from sqlalchemy.orm import Session, sessionmaker
from test_job_list import authed_client as authed_client

from setlister.db.models import SourceRecord, SourceStatus, TrackKind, TrackMethod, TrackRecord, UserRecord

pytestmark = pytest.mark.integration


def test_stats_count_only_my_jobs(authed_client: tuple[TestClient, sessionmaker[Session], Engine]) -> None:
    client, session_local, _ = authed_client
    empty = client.get("/jobs/stats")
    assert empty.status_code == 200
    assert empty.json() == {"videoCount": 0, "songCount": 0, "activeCount": 0}

    with session_local() as session:
        me = session.query(UserRecord).one()
        other = UserRecord(google_sub="sub-2", email="b@example.com")
        session.add(other)
        session.flush()
        mine = [
            SourceRecord(user_id=me.id, status=status)
            for status in (
                SourceStatus.DONE,
                SourceStatus.DONE,
                SourceStatus.PARTIAL,
                SourceStatus.FAILED,
                SourceStatus.SEGMENTING,
            )
        ]
        theirs = [
            SourceRecord(user_id=other.id, status=status)
            for status in (SourceStatus.DONE, SourceStatus.PARTIAL, SourceStatus.SEGMENTING)
        ]
        session.add_all([*mine, *theirs])
        session.flush()
        session.add_all(
            [
                TrackRecord(source_id=source.id, start_time=0, method=TrackMethod.SEGMENT)
                for source in mine[:4]
            ]
            + [
                TrackRecord(
                    source_id=mine[0].id, start_time=10, kind=TrackKind.CHAPTER, method=TrackMethod.MANUAL
                ),
                TrackRecord(source_id=theirs[0].id, start_time=0, method=TrackMethod.MANUAL),
            ]
        )
        session.commit()

    response = client.get("/jobs/stats")

    assert response.status_code == 200
    assert response.json() == {"videoCount": 3, "songCount": 4, "activeCount": 1}


def test_stats_require_login(authed_client: tuple[TestClient, sessionmaker[Session], Engine]) -> None:
    client, _, _ = authed_client
    client.cookies.clear()

    response = client.get("/jobs/stats")

    assert response.status_code == 401
    assert response.json() == {"detail": "not authenticated"}
