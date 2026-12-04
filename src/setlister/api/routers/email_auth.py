from __future__ import annotations

import datetime

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.responses import RedirectResponse
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from setlister.api.auth import get_current_user, set_session_cookie
from setlister.api.email_auth import EMAIL_SUB_PREFIX, consume_token, issue_token, normalize_email
from setlister.api.mailer import send_mail
from setlister.api.passwords import hash_password, verify_password
from setlister.api.routers.auth import FRONTEND_URL
from setlister.api.schemas import AuthStatusOut, SignupIn, UserOut
from setlister.db.database import get_db
from setlister.db.models import AuthTokenPurpose, PasswordCredentialRecord, UserRecord

router = APIRouter(prefix="/auth", tags=["auth"])

DUMMY_PASSWORD_HASH = "scrypt$16384$8$1$AAAAAAAAAAAAAAAAAAAAAA==$Mse03rFfFDdwkSEr5qUmGt8mfOxsjUqVTGwu/c2vwdk="


@router.post("/signup", status_code=201, response_model=AuthStatusOut)
def signup(body: SignupIn, request: Request, db: Session = Depends(get_db)) -> AuthStatusOut:
    if (
        db.scalar(select(PasswordCredentialRecord).where(PasswordCredentialRecord.email == body.email))
        is not None
    ):
        raise HTTPException(status_code=409, detail="email already registered")
    user = db.scalar(select(UserRecord).where(UserRecord.email == body.email))
    if user is None:
        user = UserRecord(google_sub=EMAIL_SUB_PREFIX + body.email, email=body.email)
        db.add(user)
        db.flush()
    db.add(
        PasswordCredentialRecord(
            user_id=user.id, email=body.email, password_hash=hash_password(body.password)
        )
    )
    token = issue_token(db, user.id, AuthTokenPurpose.VERIFY)
    db.commit()
    api_base = str(request.base_url).rstrip("/")
    send_mail(
        body.email,
        "TrackSync 이메일 인증",
        "아래 링크를 누르면 TrackSync 이메일 인증이 끝나요(24시간 동안 유효).\n\n"
        f"{api_base}/auth/verify?token={token}\n",
    )
    return AuthStatusOut(status="verification_sent")


@router.get("/verify")
def verify_email(token: str, db: Session = Depends(get_db)) -> RedirectResponse:
    user_id = consume_token(db, token, AuthTokenPurpose.VERIFY)
    if user_id is None:
        return RedirectResponse(f"{FRONTEND_URL}/login?error=invalid_token", status_code=307)
    credential = db.get_one(PasswordCredentialRecord, user_id)
    if credential.verified_at is None:
        credential.verified_at = datetime.datetime.now(datetime.UTC)
    db.commit()
    return RedirectResponse(f"{FRONTEND_URL}/login?verified=1", status_code=307)


@router.post("/verify/resend", status_code=204)
def resend_verification(
    request: Request, user: UserRecord = Depends(get_current_user), db: Session = Depends(get_db)
) -> Response:
    credential = db.get(PasswordCredentialRecord, user.id)
    if credential is not None and credential.verified_at is None:
        token = issue_token(db, user.id, AuthTokenPurpose.VERIFY)
        db.commit()
        api_base = str(request.base_url).rstrip("/")
        send_mail(
            credential.email,
            "TrackSync 이메일 인증",
            "아래 링크를 누르면 TrackSync 이메일 인증이 끝나요(24시간 동안 유효).\n\n"
            f"{api_base}/auth/verify?token={token}\n",
        )
    return Response(status_code=204)


class LoginIn(BaseModel):
    email: str
    password: str
    remember: bool = False


@router.post("/login", response_model=UserOut)
def login(body: LoginIn, response: Response, db: Session = Depends(get_db)) -> UserRecord:
    credential = db.scalar(
        select(PasswordCredentialRecord).where(PasswordCredentialRecord.email == normalize_email(body.email))
    )
    stored = DUMMY_PASSWORD_HASH if credential is None else credential.password_hash
    valid = verify_password(body.password, stored)
    if credential is None or not valid:
        raise HTTPException(status_code=401, detail="invalid email or password")
    user = db.get_one(UserRecord, credential.user_id)
    set_session_cookie(response, user.id, body.remember)
    return user
