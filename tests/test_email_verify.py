from __future__ import annotations

import datetime
import hashlib
from urllib.parse import parse_qs, urlsplit

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine
from sqlalchemy.orm import Session, sessionmaker
from test_job_list import authed_client as authed_client

from setlister.api.email_auth import issue_token
from setlister.api.routers.auth import FRONTEND_URL
from setlister.db.models import AuthTokenPurpose, AuthTokenRecord, PasswordCredentialRecord, UserRecord

pytestmark = pytest.mark.integration


@pytest.mark.parametrize("already_verified", [False, True])
def test_verify_redirects_and_only_consumes_valid_tokens(
    authed_client: tuple[TestClient, sessionmaker[Session], Engine], already_verified: bool
) -> None:
    client, session_local, _ = authed_client
    client.cookies.clear()
    past = datetime.datetime(2026, 1, 1, tzinfo=datetime.UTC)
    with session_local() as db:
        user_id = db.query(UserRecord).one().id
        db.add(
            PasswordCredentialRecord(
                user_id=user_id,
                email="a@example.com",
                password_hash="test-hash",
                verified_at=past if already_verified else None,
            )
        )
        token = issue_token(db, user_id, AuthTokenPurpose.VERIFY)
        expired = issue_token(db, user_id, AuthTokenPurpose.VERIFY)
        reset = issue_token(db, user_id, AuthTokenPurpose.RESET)
        record = (
            db.query(AuthTokenRecord).filter_by(token_hash=hashlib.sha256(expired.encode()).hexdigest()).one()
        )
        record.expires_at = datetime.datetime.now(datetime.UTC) - datetime.timedelta(seconds=1)
        db.commit()
    for invalid in ["", "unknown", expired, reset]:
        response = client.get("/auth/verify", params={"token": invalid}, follow_redirects=False)
        assert response.status_code == 307
        assert response.headers["location"] == f"{FRONTEND_URL}/login?error=invalid_token"
    before = datetime.datetime.now(datetime.UTC)
    response = client.get("/auth/verify", params={"token": token}, follow_redirects=False)
    after = datetime.datetime.now(datetime.UTC)
    assert response.status_code == 307
    assert response.headers["location"] == f"{FRONTEND_URL}/login?verified=1"
    with session_local() as db:
        credential = db.get_one(PasswordCredentialRecord, user_id)
        assert credential.verified_at is not None
        verified = credential.verified_at.replace(tzinfo=datetime.UTC)
        if already_verified:
            assert verified == past
        else:
            assert before <= verified <= after
        record = (
            db.query(AuthTokenRecord).filter_by(token_hash=hashlib.sha256(token.encode()).hexdigest()).one()
        )
        assert record.used_at is not None
        assert before <= record.used_at.replace(tzinfo=datetime.UTC) <= after
        for invalid in [expired, reset]:
            record = (
                db.query(AuthTokenRecord)
                .filter_by(token_hash=hashlib.sha256(invalid.encode()).hexdigest())
                .one()
            )
            assert record.used_at is None
    reused = client.get("/auth/verify", params={"token": token}, follow_redirects=False)
    assert reused.status_code == 307
    assert reused.headers["location"] == f"{FRONTEND_URL}/login?error=invalid_token"


@pytest.mark.parametrize("state", ["unverified", "verified", "google", "signed-out"])
def test_resend_only_mails_signed_in_unverified_credentials(
    authed_client: tuple[TestClient, sessionmaker[Session], Engine],
    monkeypatch: pytest.MonkeyPatch,
    state: str,
) -> None:
    client, session_local, _ = authed_client
    with session_local() as db:
        user_id = db.query(UserRecord).one().id
        if state != "google":
            db.add(
                PasswordCredentialRecord(
                    user_id=user_id,
                    email="a@example.com",
                    password_hash="test-hash",
                    verified_at=datetime.datetime.now(datetime.UTC) if state == "verified" else None,
                )
            )
            db.commit()
    if state == "signed-out":
        client.cookies.clear()
    mails: list[tuple[str, str, str]] = []

    def capture_mail(to: str, subject: str, body: str) -> None:
        mails.append((to, subject, body))

    monkeypatch.setattr("setlister.api.routers.email_auth.send_mail", capture_mail)
    response = client.post("/auth/verify/resend")
    assert response.status_code == (401 if state == "signed-out" else 204)
    if state == "signed-out":
        assert response.json() == {"detail": "not authenticated"}
    else:
        assert response.content == b""
    with session_local() as db:
        if state == "unverified":
            assert len(mails) == 1
            to, subject, body = mails[0]
            assert to == "a@example.com"
            assert subject == "TrackSync 이메일 인증"
            parsed = urlsplit(body.splitlines()[2])
            assert parsed.scheme == "http" and parsed.netloc == "testserver"
            assert parsed.path == "/auth/verify"
            token = parse_qs(parsed.query)["token"][0]
            assert body == (
                "아래 링크를 누르면 TrackSync 이메일 인증이 끝나요(24시간 동안 유효).\n\n"
                f"http://testserver/auth/verify?token={token}\n"
            )
            record = db.query(AuthTokenRecord).one()
            assert record.token_hash == hashlib.sha256(token.encode()).hexdigest()
            assert record.user_id == user_id and record.purpose == AuthTokenPurpose.VERIFY
            assert db.get_one(PasswordCredentialRecord, user_id).verified_at is None
        else:
            assert mails == []
            assert db.query(AuthTokenRecord).count() == 0
