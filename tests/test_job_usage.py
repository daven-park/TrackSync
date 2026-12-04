from __future__ import annotations

import datetime

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine
from sqlalchemy.orm import Session, sessionmaker
from test_job_list import authed_client as authed_client

from setlister.db.models import SourceRecord, SourceStatus, UserRecord

pytestmark = pytest.mark.integration


def test_usage_sums_this_months_finished_jobs(
    authed_client: tuple[TestClient, sessionmaker[Session], Engine],
) -> None:
    client, session_local, _ = authed_client
    empty = client.get("/jobs/usage")
    assert empty.status_code == 200
    assert empty.json() == {"monthSeconds": 0.0}
    now = datetime.datetime.now(datetime.UTC)
    month_start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    with session_local() as session:
        me = session.query(UserRecord).one()
        other = UserRecord(google_sub="other", email="other@example.com")
        session.add(other)
        session.flush()
        session.add_all(
            [
                SourceRecord(
                    user_id=me.id, status=SourceStatus.DONE, duration_seconds=3600, created_at=month_start
                ),
                SourceRecord(
                    user_id=me.id, status=SourceStatus.PARTIAL, duration_seconds=600, created_at=now
                ),
                SourceRecord(user_id=me.id, status=SourceStatus.DONE, duration_seconds=None, created_at=now),
                SourceRecord(
                    user_id=me.id,
                    status=SourceStatus.DONE,
                    duration_seconds=1200,
                    created_at=month_start - datetime.timedelta(microseconds=1),
                ),
                SourceRecord(
                    user_id=other.id, status=SourceStatus.DONE, duration_seconds=9999, created_at=now
                ),
                SourceRecord(
                    user_id=other.id, status=SourceStatus.PARTIAL, duration_seconds=8888, created_at=now
                ),
                *[
                    SourceRecord(user_id=me.id, status=status, duration_seconds=900, created_at=now)
                    for status in (
                        SourceStatus.FAILED,
                        SourceStatus.QUEUED,
                        SourceStatus.DOWNLOADING,
                        SourceStatus.EXTRACTING_AUDIO,
                        SourceStatus.SEGMENTING,
                    )
                ],
            ]
        )
        session.commit()
    response = client.get("/jobs/usage")
    assert response.status_code == 200
    assert response.json() == {"monthSeconds": 4200.0}


def test_usage_requires_login(authed_client: tuple[TestClient, sessionmaker[Session], Engine]) -> None:
    client, _, _ = authed_client
    client.cookies.clear()
    response = client.get("/jobs/usage")
    assert response.status_code == 401
    assert response.json() == {"detail": "not authenticated"}
