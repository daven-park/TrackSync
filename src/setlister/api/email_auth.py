from __future__ import annotations

import datetime
import hashlib
import re
import secrets

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from setlister.api import schemas
from setlister.db.models import AuthTokenPurpose, AuthTokenRecord, PasswordCredentialRecord, UserRecord

EMAIL_SUB_PREFIX = "email:"
VERIFY_TTL = datetime.timedelta(hours=24)
RESET_TTL = datetime.timedelta(hours=1)
EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def normalize_email(email: str) -> str:
    return email.strip().lower()


def password_problem(password: str) -> str | None:
    if (
        not 8 <= len(password) <= 128
        or re.search(r"[A-Za-z]", password) is None
        or re.search(r"[0-9]", password) is None
    ):
        return "비밀번호는 8~128자이며 영문과 숫자를 함께 써야 합니다"
    return None


def issue_token(db: Session, user_id: int, purpose: AuthTokenPurpose) -> str:
    token = secrets.token_urlsafe(32)
    ttl = VERIFY_TTL if purpose == AuthTokenPurpose.VERIFY else RESET_TTL
    db.add(
        AuthTokenRecord(
            user_id=user_id,
            purpose=purpose,
            token_hash=hashlib.sha256(token.encode()).hexdigest(),
            expires_at=datetime.datetime.now(datetime.UTC) + ttl,
        )
    )
    db.flush()
    return token


def consume_token(db: Session, token: str, purpose: AuthTokenPurpose) -> int | None:
    record = db.scalar(
        select(AuthTokenRecord).where(
            AuthTokenRecord.token_hash == hashlib.sha256(token.encode()).hexdigest(),
            AuthTokenRecord.purpose == purpose,
        )
    )
    now = datetime.datetime.now(datetime.UTC)
    if record is None or record.used_at is not None or record.expires_at.replace(tzinfo=datetime.UTC) <= now:
        return None
    return db.scalar(
        update(AuthTokenRecord)
        .where(AuthTokenRecord.id == record.id, AuthTokenRecord.used_at.is_(None))
        .values(used_at=now)
        .returning(AuthTokenRecord.user_id)
    )


def user_out(db: Session, user: UserRecord) -> schemas.UserOut:
    credential = db.get(PasswordCredentialRecord, user.id)
    verified = (
        credential is None
        or credential.verified_at is not None
        or not user.google_sub.startswith(EMAIL_SUB_PREFIX)
    )
    return schemas.UserOut(id=user.id, email=user.email, emailVerified=verified)
