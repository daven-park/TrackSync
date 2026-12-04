from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from setlister.api.email_auth import EMAIL_SUB_PREFIX, issue_token
from setlister.api.mailer import send_mail
from setlister.api.passwords import hash_password
from setlister.api.schemas import AuthStatusOut, SignupIn
from setlister.db.database import get_db
from setlister.db.models import AuthTokenPurpose, PasswordCredentialRecord, UserRecord

router = APIRouter(prefix="/auth", tags=["auth"])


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
