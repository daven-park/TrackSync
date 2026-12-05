from __future__ import annotations

import base64
import datetime
from http.cookies import SimpleCookie

import jwt
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine
from sqlalchemy.orm import Session, sessionmaker
from test_job_list import authed_client as authed_client

from setlister.api.auth import JWT_ALGORITHM, SESSION_COOKIE_NAME, decode_session_token, jwt_secret
from setlister.api.passwords import hash_password, verify_password
from setlister.api.routers.email_auth import DUMMY_PASSWORD_HASH
from setlister.db.models import PasswordCredentialRecord, UserRecord

pytestmark = pytest.mark.integration


@pytest.mark.unit
def test_dummy_login_hash_has_a_random_salt_and_does_not_match_a_known_password() -> None:
    assert DUMMY_PASSWORD_HASH.startswith("scrypt$16384$8$1$")
    salt = base64.b64decode(DUMMY_PASSWORD_HASH.split("$")[4], validate=True)
    assert len(salt) == 16
    assert salt != bytes(16)
    assert verify_password("abc12345", DUMMY_PASSWORD_HASH) is False


@pytest.mark.parametrize("remember", [True, False, None])
@pytest.mark.parametrize("secure", [False, True])
def test_email_login_sets_session_cookie_and_matching_token_lifetime(
    authed_client: tuple[TestClient, sessionmaker[Session], Engine],
    monkeypatch: pytest.MonkeyPatch,
    remember: bool | None,
    secure: bool,
) -> None:
    client, session_local, _ = authed_client
    client.cookies.clear()
    monkeypatch.setenv("SETLISTER_SECURE_COOKIES", "1" if secure else "0")
    with session_local() as db:
        user = db.query(UserRecord).one()
        user_id = user.id
        db.add(
            PasswordCredentialRecord(
                user_id=user_id, email=user.email, password_hash=hash_password("abc12345")
            )
        )
        db.commit()
    payload: dict[str, str | bool] = {"email": " A@EXAMPLE.COM ", "password": "abc12345"}
    if remember is not None:
        payload["remember"] = remember
    before = datetime.datetime.now(datetime.UTC).timestamp()
    response = client.post("/auth/login", json=payload)
    after = datetime.datetime.now(datetime.UTC).timestamp()
    assert response.status_code == 200
    assert response.json()["id"] == user_id
    assert response.json()["email"] == "a@example.com"
    header = response.headers["set-cookie"]
    assert "HttpOnly" in header and "SameSite=lax" in header
    cookie: SimpleCookie[str] = SimpleCookie()
    cookie.load(header)
    session = cookie[SESSION_COOKIE_NAME]
    assert bool(session["secure"]) == secure
    assert session["max-age"] == ("2592000" if remember else "")
    if not remember:
        assert "Max-Age" not in header
        assert "expires=" not in header.lower()
    token = session.value
    assert decode_session_token(token) == user_id
    claims = jwt.decode(token, jwt_secret(), algorithms=[JWT_ALGORITHM])
    ttl = datetime.timedelta(days=30 if remember else 7).total_seconds()
    assert before + ttl - 1 <= claims["exp"] <= after + ttl


def test_login_failures_hide_email_existence_and_verify_a_dummy_hash(
    authed_client: tuple[TestClient, sessionmaker[Session], Engine], monkeypatch: pytest.MonkeyPatch
) -> None:
    client, session_local, _ = authed_client
    client.cookies.clear()
    stored = hash_password("abc12345")
    with session_local() as db:
        user = db.query(UserRecord).one()
        db.add(PasswordCredentialRecord(user_id=user.id, email=user.email, password_hash=stored))
        db.commit()
    checked: list[str] = []

    def capture_verify(password: str, encoded: str) -> bool:
        checked.append(encoded)
        return verify_password(password, encoded)

    monkeypatch.setattr("setlister.api.routers.email_auth.verify_password", capture_verify, raising=False)
    for email in ["a@example.com", "unknown@example.com", "unknown@example.com"]:
        response = client.post("/auth/login", json={"email": email, "password": "wrong"})
        assert response.status_code == 401
        assert response.json() == {"detail": "invalid email or password"}
        assert "set-cookie" not in response.headers
    assert len(checked) == 3
    assert checked[0] == stored
    assert checked[1] == checked[2] != stored
    assert checked[1].startswith("scrypt$16384$8$1$")
    for payload in [
        {"email": "a@example.com"},
        {"email": 1, "password": "x"},
        {"email": "a@example.com", "password": "x", "remember": "maybe"},
    ]:
        response = client.post("/auth/login", json=payload)
        assert response.status_code == 422
