from __future__ import annotations

import datetime
from pathlib import Path
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine
from sqlalchemy.orm import Session, sessionmaker
from test_job_list import authed_client as authed_client

from setlister.api.passwords import hash_password
from setlister.db.models import PasswordCredentialRecord, SourceRecord, UserRecord
from setlister.ingest import pipeline
from setlister.ingest.size_check import YoutubeProbe

pytestmark = pytest.mark.integration


@pytest.mark.parametrize(
    ("has_credential", "verified", "google", "expected_verified"),
    [
        (True, False, False, False),
        (True, True, False, True),
        (False, False, True, True),
        (True, False, True, True),
        (True, True, True, True),
    ],
)
def test_email_verified_state_controls_submission_and_matches_login(
    authed_client: tuple[TestClient, sessionmaker[Session], Engine],
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    has_credential: bool,
    verified: bool,
    google: bool,
    expected_verified: bool,
) -> None:
    client, session_local, _ = authed_client
    monkeypatch.setattr(pipeline, "DATA_ROOT", tmp_path / "sources")
    with session_local() as db:
        user = db.query(UserRecord).one()
        user_id = user.id
        user.google_sub = "google-sub" if google else "email:" + user.email
        if has_credential:
            db.add(
                PasswordCredentialRecord(
                    user_id=user.id,
                    email=user.email,
                    password_hash=hash_password("abc12345"),
                    verified_at=datetime.datetime.now(datetime.UTC) if verified else None,
                )
            )
        db.commit()
    expected = {"id": user_id, "email": "a@example.com", "emailVerified": expected_verified}
    response = client.get("/auth/me")
    assert response.status_code == 200
    assert response.json() == expected
    if has_credential:
        response = client.post("/auth/login", json={"email": "a@example.com", "password": "abc12345"})
        assert response.status_code == 200
        assert response.json() == expected
    probe = YoutubeProbe(title="clip", duration_seconds=1, estimated_bytes=100, within_limit=True)
    with (
        patch("setlister.api.routers.jobs.probe_youtube", return_value=probe) as probe_mock,
        patch("setlister.api.routers.jobs.run_youtube_job") as youtube_mock,
        patch("setlister.api.routers.jobs.run_upload_job") as upload_mock,
    ):
        responses = [
            client.post("/jobs/youtube", json={"url": "https://youtube.com/watch?v=YXcQtsZGdYc"}),
            client.post("/jobs/video", files={"file": ("clip.wav", b"audio", "audio/wav")}),
        ]
        for response in responses:
            assert response.status_code == (202 if expected_verified else 403)
            if expected_verified:
                assert response.json()["status"] == "queued"
            else:
                assert response.json() == {"detail": "email not verified"}
        assert probe_mock.call_count == int(expected_verified)
        assert youtube_mock.call_count == int(expected_verified)
        assert upload_mock.call_count == int(expected_verified)
    with session_local() as db:
        assert db.query(SourceRecord).count() == (2 if expected_verified else 0)
    assert (tmp_path / "sources").exists() == expected_verified
