from __future__ import annotations

import datetime
import os

import jwt
from authlib.integrations.starlette_client import OAuth
from fastapi import Depends, HTTPException, Request, Response
from pydantic import BaseModel, ConfigDict, ValidationError
from sqlalchemy.orm import Session

from setlister.api.email_auth import user_out
from setlister.db.database import get_db
from setlister.db.models import UserRecord

JWT_ALGORITHM = "HS256"
SESSION_COOKIE_NAME = "setlister_session"
SESSION_TTL = datetime.timedelta(days=7)
REMEMBER_TTL = datetime.timedelta(days=30)


JWT_SECRET_ENV = "SETLISTER_JWT_SECRET"
# RFC 7518 3.2: an HS256 key must be at least as long as the hash output (32 bytes).
MIN_JWT_SECRET_BYTES = 32


def jwt_secret() -> str:
    """
    No default: a server that forgot the env var would otherwise sign sessions
    with a public key, letting anyone forge a session for any user id.
    """
    secret = os.environ.get(JWT_SECRET_ENV)
    if not secret:
        raise RuntimeError(f"{JWT_SECRET_ENV} must be set (e.g. `openssl rand -hex 32` in .env)")
    if len(secret.encode()) < MIN_JWT_SECRET_BYTES:
        raise RuntimeError(f"{JWT_SECRET_ENV} must be at least {MIN_JWT_SECRET_BYTES} bytes")
    return secret


oauth = OAuth()
oauth.register(
    name="google",
    server_metadata_url="https://accounts.google.com/.well-known/openid-configuration",
    client_id=os.environ.get("GOOGLE_CLIENT_ID", ""),
    client_secret=os.environ.get("GOOGLE_CLIENT_SECRET", ""),
    client_kwargs={"scope": "openid email"},
)


def google_configured() -> bool:
    """Both Google credentials are set; otherwise the login would send Google an empty client id (031)."""
    return bool(oauth.google.client_id and oauth.google.client_secret)


class GoogleProfile(BaseModel):
    """The subset of Google's OpenID Connect userinfo claims we rely on."""

    model_config = ConfigDict(frozen=True)

    sub: str
    email: str


def parse_google_profile(userinfo: object) -> GoogleProfile:
    """
    Validates Google's OAuth response before we trust it. A malformed or
    unexpected payload (e.g. a Google API change, or a misconfigured scope
    that omits email) raises a clear 502 instead of a bare KeyError deep
    in the callback handler.
    """
    try:
        return GoogleProfile.model_validate(userinfo)
    except ValidationError as exc:
        raise HTTPException(status_code=502, detail="invalid profile response from Google") from exc


def issue_session_token(user_id: int, ttl: datetime.timedelta = SESSION_TTL) -> str:
    payload = {
        "sub": str(user_id),
        "exp": datetime.datetime.now(datetime.UTC) + ttl,
    }
    return jwt.encode(payload, jwt_secret(), algorithm=JWT_ALGORITHM)


def decode_session_token(token: str) -> int:
    try:
        payload = jwt.decode(
            token, jwt_secret(), algorithms=[JWT_ALGORITHM], options={"require": ["sub", "exp"]}
        )
        subject = payload["sub"]
        user_id = int(subject)
        if type(payload["exp"]) is not int or not 0 < user_id < 2**63 or str(user_id) != subject:
            raise ValueError("invalid session claims")
        return user_id
    except (jwt.PyJWTError, ValueError, TypeError, OverflowError) as exc:
        raise HTTPException(status_code=401, detail="invalid or expired session") from exc


def get_current_user(request: Request, db: Session = Depends(get_db)) -> UserRecord:
    token = request.cookies.get(SESSION_COOKIE_NAME)
    if token is None:
        raise HTTPException(status_code=401, detail="not authenticated")
    user = db.get(UserRecord, decode_session_token(token))
    if user is None:
        raise HTTPException(status_code=401, detail="user not found")
    return user


def secure_cookies() -> bool:
    return os.environ.get("SETLISTER_SECURE_COOKIES") == "1"


def set_session_cookie(response: Response, user_id: int, remember: bool) -> None:
    """
    remember → 30-day cookie and token; else a browser-session cookie with the usual 7-day token (specs/085).
    """
    ttl = REMEMBER_TTL if remember else SESSION_TTL
    response.set_cookie(
        SESSION_COOKIE_NAME,
        issue_session_token(user_id, ttl),
        httponly=True,
        secure=secure_cookies(),
        samesite="lax",
        max_age=int(REMEMBER_TTL.total_seconds()) if remember else None,
    )


def require_verified_user(
    user: UserRecord = Depends(get_current_user), db: Session = Depends(get_db)
) -> UserRecord:
    if not user_out(db, user).email_verified:
        raise HTTPException(status_code=403, detail="email not verified")
    return user
