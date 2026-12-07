from __future__ import annotations

import datetime
import logging
import os
from typing import Literal

import httpx
from authlib.integrations.starlette_client import OAuthError
from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse, RedirectResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from setlister.api.auth import (
    SESSION_COOKIE_NAME,
    get_current_user,
    google_configured,
    oauth,
    parse_google_profile,
    set_session_cookie,
)
from setlister.api.auth import (
    secure_cookies as secure_cookies,
)
from setlister.api.email_auth import normalize_email, user_out
from setlister.api.schemas import StatusOut, UserOut
from setlister.db.database import get_db
from setlister.db.models import PasswordCredentialRecord, UserRecord

router = APIRouter(prefix="/auth", tags=["auth"])

FRONTEND_URL = os.environ.get("SETLISTER_FRONTEND_URL", "http://localhost:3000")

logger = logging.getLogger("setlister.auth")

LoginError = Literal["not_configured", "denied", "failed"]


def login_error_redirect(code: LoginError) -> RedirectResponse:
    """Back to the login page, which says what to do for `code` (specs/031). Only the code is logged."""
    logger.warning("google login failed: %s", code)
    return RedirectResponse(f"{FRONTEND_URL}/login?error={code}")


@router.get("/google/login")
async def google_login(request: Request) -> RedirectResponse:
    if not google_configured():
        return login_error_redirect("not_configured")
    redirect_uri = request.url_for("google_callback")
    try:
        # authlib ships no type stubs: pin its documented return type here so `Any` stops at the boundary.
        response: RedirectResponse = await oauth.google.authorize_redirect(request, redirect_uri)
    except (OAuthError, httpx.HTTPError):  # Google's discovery document could not be fetched
        return login_error_redirect("failed")
    return response


@router.get("/google/callback", name="google_callback")
async def google_callback(request: Request, db: Session = Depends(get_db)) -> RedirectResponse:
    try:
        token = await oauth.google.authorize_access_token(request)
    except OAuthError as error:  # the user cancelled on Google's page, or the state/code did not check out
        return login_error_redirect("denied" if error.error == "access_denied" else "failed")
    profile = parse_google_profile(token.get("userinfo"))

    user = db.scalar(select(UserRecord).where(UserRecord.google_sub == profile.sub))
    if user is None:
        credential = db.scalar(
            select(PasswordCredentialRecord).where(
                PasswordCredentialRecord.email == normalize_email(profile.email)
            )
        )
        if credential is None:
            user = UserRecord(google_sub=profile.sub, email=profile.email)
            db.add(user)
        else:
            user = db.get_one(UserRecord, credential.user_id)
            user.google_sub = profile.sub
            if credential.verified_at is None:
                credential.verified_at = datetime.datetime.now(datetime.UTC)
        db.commit()
        db.refresh(user)

    response = RedirectResponse(FRONTEND_URL)
    set_session_cookie(response, user.id, remember=True)
    return response


@router.get("/me", response_model=UserOut)
def me(user: UserRecord = Depends(get_current_user), db: Session = Depends(get_db)) -> UserOut:
    return user_out(db, user)


@router.post("/logout", response_model=StatusOut)
def logout() -> JSONResponse:
    # Returns a raw Response (not a StatusOut instance) because clearing the
    # session cookie needs direct access to `delete_cookie` -- response_model
    # here only documents the JSON shape for OpenAPI, FastAPI doesn't re-validate
    # a Response subclass returned directly (see CONTRIBUTING.md 4.1).
    response = JSONResponse(StatusOut(status="logged_out").model_dump())
    response.delete_cookie(SESSION_COOKIE_NAME, httponly=True, secure=secure_cookies())
    return response
