from __future__ import annotations

import hashlib
from urllib.parse import parse_qs, urlsplit

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine
from sqlalchemy.orm import Session, sessionmaker
from test_job_list import authed_client as authed_client

from setlister.api.passwords import verify_password
from setlister.db.models import AuthTokenPurpose, AuthTokenRecord, PasswordCredentialRecord, UserRecord

pytestmark = pytest.mark.integration


@pytest.mark.parametrize("existing_google", [False, True])
def test_signup_creates_unverified_credentials_and_sends_verification_mail(
    authed_client: tuple[TestClient, sessionmaker[Session], Engine],
    monkeypatch: pytest.MonkeyPatch,
    existing_google: bool,
) -> None:
    client, session_local, _ = authed_client
    client.cookies.clear()
    email = "a@example.com" if existing_google else "new@example.com"
    with session_local() as db:
        original_id = db.query(UserRecord).one().id
    mails: list[tuple[str, str, str]] = []

    def capture_mail(to: str, subject: str, body: str) -> None:
        with session_local() as db:
            assert db.query(PasswordCredentialRecord).count() == 1
            assert db.query(AuthTokenRecord).count() == 1
        mails.append((to, subject, body))

    monkeypatch.setattr("setlister.api.routers.email_auth.send_mail", capture_mail)
    password = "Abc12345"
    response = client.post("/auth/signup", json={"email": f" {email.upper()} ", "password": password})
    assert response.status_code == 201
    assert response.json() == {"status": "verification_sent"}
    assert len(mails) == 1
    to, subject, body = mails[0]
    assert to == email
    assert subject == "TrackSync 이메일 인증"
    link = body.splitlines()[2]
    parsed = urlsplit(link)
    assert parsed.scheme == "http"
    assert parsed.netloc == "testserver"
    assert parsed.path == "/auth/verify"
    token = parse_qs(parsed.query)["token"][0]
    assert (
        body
        == f"아래 링크를 누르면 TrackSync 이메일 인증이 끝나요(24시간 동안 유효).\n\nhttp://testserver/auth/verify?token={token}\n"
    )
    with session_local() as db:
        credential = db.query(PasswordCredentialRecord).one()
        user = db.get_one(UserRecord, credential.user_id)
        assert user.email == email
        assert credential.email == email
        assert credential.verified_at is None
        assert credential.password_hash != password
        assert verify_password(password, credential.password_hash)
        notice = db.query(AuthTokenRecord).one()
        assert notice.user_id == user.id
        assert notice.purpose == AuthTokenPurpose.VERIFY
        assert notice.token_hash == hashlib.sha256(token.encode()).hexdigest()
        assert notice.token_hash != token
        assert notice.used_at is None
        if existing_google:
            assert db.query(UserRecord).count() == 1
            assert user.id == original_id
            assert user.google_sub == "sub-1"
        else:
            assert db.query(UserRecord).count() == 2
            assert user.google_sub == "email:" + email
    duplicate = client.post("/auth/signup", json={"email": email.upper(), "password": password})
    assert duplicate.status_code == 409
    assert duplicate.json() == {"detail": "email already registered"}
    assert len(mails) == 1
    with session_local() as db:
        assert db.query(PasswordCredentialRecord).count() == 1
        assert db.query(AuthTokenRecord).count() == 1


@pytest.mark.parametrize(
    ("field", "value"),
    [("email", "x"), ("password", "abcdefgh"), ("password", "1234567"), ("password", "a1" + "x" * 127)],
    ids=["invalid-email", "no-digit", "too-short", "too-long"],
)
def test_signup_rejects_invalid_email_or_password(
    authed_client: tuple[TestClient, sessionmaker[Session], Engine],
    monkeypatch: pytest.MonkeyPatch,
    field: str,
    value: str,
) -> None:
    client, session_local, _ = authed_client
    client.cookies.clear()
    mails: list[tuple[str, str, str]] = []

    def capture_mail(to: str, subject: str, body: str) -> None:
        mails.append((to, subject, body))

    monkeypatch.setattr("setlister.api.routers.email_auth.send_mail", capture_mail)
    payload = {"email": "new@example.com", "password": "abc12345"}
    payload[field] = value
    response = client.post("/auth/signup", json=payload)
    assert response.status_code == 422
    assert response.json()["detail"][0]["loc"][-1] == field
    assert mails == []
    with session_local() as db:
        assert db.query(UserRecord).count() == 1
        assert db.query(PasswordCredentialRecord).count() == 0
        assert db.query(AuthTokenRecord).count() == 0
