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
from setlister.api.passwords import hash_password, verify_password
from setlister.api.routers.auth import FRONTEND_URL
from setlister.db.models import AuthTokenPurpose, AuthTokenRecord, PasswordCredentialRecord, UserRecord

pytestmark = pytest.mark.integration


@pytest.mark.parametrize("already_verified", [False, True])
def test_reset_password_from_mail_invalidates_remaining_reset_links(
    authed_client: tuple[TestClient, sessionmaker[Session], Engine],
    monkeypatch: pytest.MonkeyPatch,
    already_verified: bool,
) -> None:
    client, session_local, _ = authed_client
    client.cookies.clear()
    past = datetime.datetime(2026, 1, 1, tzinfo=datetime.UTC)
    with session_local() as db:
        user = db.query(UserRecord).one()
        user_id = user.id
        db.add(
            PasswordCredentialRecord(
                user_id=user_id,
                email=user.email,
                password_hash=hash_password("old12345"),
                verified_at=past if already_verified else None,
            )
        )
        verify_token = issue_token(db, user_id, AuthTokenPurpose.VERIFY)
        other = UserRecord(google_sub="other", email="other@example.com")
        db.add(other)
        db.flush()
        other_token = issue_token(db, other.id, AuthTokenPurpose.RESET)
        db.commit()
    mails: list[tuple[str, str, str]] = []

    def capture_mail(to: str, subject: str, body: str) -> None:
        mails.append((to, subject, body))

    monkeypatch.setattr("setlister.api.routers.email_auth.send_mail", capture_mail)
    tokens: list[str] = []
    for _ in range(2):
        response = client.post("/auth/password/forgot", json={"email": " A@EXAMPLE.COM "})
        assert response.status_code == 204 and response.content == b""
        to, subject, body = mails[-1]
        assert to == "a@example.com" and subject == "TrackSync 비밀번호 재설정"
        parsed = urlsplit(body.splitlines()[2])
        token = parse_qs(parsed.query)["token"][0]
        assert body == (
            "아래 링크에서 새 비밀번호를 정해 주세요(1시간 동안 유효).\n\n"
            f"{FRONTEND_URL}/password/reset?token={token}\n"
        )
        tokens.append(token)
    assert len(mails) == 2 and tokens[0] != tokens[1]
    before = datetime.datetime.now(datetime.UTC)
    response = client.post("/auth/password/reset", json={"token": tokens[1], "password": "new12345"})
    after = datetime.datetime.now(datetime.UTC)
    assert response.status_code == 204 and response.content == b""
    with session_local() as db:
        credential = db.get_one(PasswordCredentialRecord, user_id)
        assert credential.password_hash != "new12345"
        assert verify_password("new12345", credential.password_hash)
        assert not verify_password("old12345", credential.password_hash)
        assert credential.verified_at is not None
        verified = credential.verified_at.replace(tzinfo=datetime.UTC)
        assert verified == past if already_verified else before <= verified <= after
        for token in tokens:
            row = (
                db.query(AuthTokenRecord)
                .filter_by(token_hash=hashlib.sha256(token.encode()).hexdigest())
                .one()
            )
            assert row.purpose == AuthTokenPurpose.RESET and row.used_at is not None
        for token in [verify_token, other_token]:
            row = (
                db.query(AuthTokenRecord)
                .filter_by(token_hash=hashlib.sha256(token.encode()).hexdigest())
                .one()
            )
            assert row.used_at is None
    assert (
        client.post("/auth/login", json={"email": "a@example.com", "password": "new12345"}).status_code == 200
    )
    assert (
        client.post("/auth/login", json={"email": "a@example.com", "password": "old12345"}).status_code == 401
    )
    for token in tokens:
        reused = client.post("/auth/password/reset", json={"token": token, "password": "next12345"})
        assert reused.status_code == 400
        assert reused.json() == {"detail": "invalid or expired token"}
    assert len(mails) == 2


def test_forgot_hides_unknown_accounts_and_reset_rejects_invalid_inputs(
    authed_client: tuple[TestClient, sessionmaker[Session], Engine], monkeypatch: pytest.MonkeyPatch
) -> None:
    client, session_local, _ = authed_client
    client.cookies.clear()
    mails: list[tuple[str, str, str]] = []

    def capture_mail(to: str, subject: str, body: str) -> None:
        mails.append((to, subject, body))

    monkeypatch.setattr("setlister.api.routers.email_auth.send_mail", capture_mail)
    for email in ["unknown@example.com", "a@example.com"]:
        response = client.post("/auth/password/forgot", json={"email": email})
        assert response.status_code == 204 and response.content == b""
    assert mails == []
    response = client.post("/auth/password/forgot", json={"email": "x"})
    assert response.status_code == 422 and response.json()["detail"][0]["loc"][-1] == "email"
    with session_local() as db:
        user = db.query(UserRecord).one()
        db.add(
            PasswordCredentialRecord(
                user_id=user.id, email=user.email, password_hash=hash_password("old12345")
            )
        )
        valid = issue_token(db, user.id, AuthTokenPurpose.RESET)
        expired = issue_token(db, user.id, AuthTokenPurpose.RESET)
        wrong_purpose = issue_token(db, user.id, AuthTokenPurpose.VERIFY)
        row = (
            db.query(AuthTokenRecord).filter_by(token_hash=hashlib.sha256(expired.encode()).hexdigest()).one()
        )
        row.expires_at = datetime.datetime.now(datetime.UTC) - datetime.timedelta(seconds=1)
        db.commit()
    for password in ["abcdefgh", "1234567", "a1" + "x" * 127]:
        response = client.post("/auth/password/reset", json={"token": valid, "password": password})
        assert response.status_code == 422
        assert response.json()["detail"][0]["loc"][-1] == "password"
    for token in ["unknown", "", expired, wrong_purpose]:
        response = client.post("/auth/password/reset", json={"token": token, "password": "new12345"})
        assert response.status_code == 400 and response.json() == {"detail": "invalid or expired token"}
    with session_local() as db:
        assert verify_password("old12345", db.query(PasswordCredentialRecord).one().password_hash)
        assert all(row.used_at is None for row in db.query(AuthTokenRecord))
    assert mails == []
