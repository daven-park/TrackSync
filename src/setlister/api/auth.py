from __future__ import annotations

import datetime
import os

import jwt
from authlib.integrations.starlette_client import OAuth
from fastapi import Depends, HTTPException, Request
from pydantic import BaseModel, ConfigDict, ValidationError
from sqlalchemy.orm import Session

from setlister.api.database import get_db
from setlister.api.models import UserRecord

JWT_ALGORITHM = "HS256"
SESSION_COOKIE_NAME = "setlister_session"
SESSION_TTL = datetime.timedelta(days=7)


def _jwt_secret() -> str:
    """
    Falls back to an obviously-insecure dev default so tests and local runs
    don't require env setup just to import this module. Production MUST set
    SETLISTER_JWT_SECRET to a real secret.
    """
    return os.environ.get("SETLISTER_JWT_SECRET", "dev-insecure-secret-change-me")


oauth = OAuth()
oauth.register(
    name="google",
    server_metadata_url="https://accounts.google.com/.well-known/openid-configuration",
    client_id=os.environ.get("GOOGLE_CLIENT_ID", ""),
    client_secret=os.environ.get("GOOGLE_CLIENT_SECRET", ""),
    client_kwargs={"scope": "openid email"},
)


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


def issue_session_token(user_id: int) -> str:
    payload = {
        "sub": str(user_id),
        "exp": datetime.datetime.now(datetime.UTC) + SESSION_TTL,
    }
    return jwt.encode(payload, _jwt_secret(), algorithm=JWT_ALGORITHM)


def decode_session_token(token: str) -> int:
    try:
        payload = jwt.decode(token, _jwt_secret(), algorithms=[JWT_ALGORITHM])
    except jwt.PyJWTError as exc:
        raise HTTPException(status_code=401, detail="invalid or expired session") from exc
    return int(payload["sub"])


def get_current_user(request: Request, db: Session = Depends(get_db)) -> UserRecord:
    token = request.cookies.get(SESSION_COOKIE_NAME)
    if token is None:
        raise HTTPException(status_code=401, detail="not authenticated")
    user = db.get(UserRecord, decode_session_token(token))
    if user is None:
        raise HTTPException(status_code=401, detail="user not found")
    return user
