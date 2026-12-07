from __future__ import annotations

import datetime
import hashlib

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine
from sqlalchemy.orm import Session, sessionmaker
from test_job_list import authed_client as authed_client

from setlister.api.email_auth import (
    EMAIL_PATTERN,
    EMAIL_SUB_PREFIX,
    RESET_TTL,
    VERIFY_TTL,
    consume_token,
    issue_token,
    normalize_email,
    password_problem,
)
from setlister.db.models import AuthTokenPurpose, AuthTokenRecord, PasswordCredentialRecord, UserRecord

pytestmark = pytest.mark.integration


@pytest.mark.parametrize("purpose", [AuthTokenPurpose.VERIFY, AuthTokenPurpose.RESET])
def test_tokens_store_hashes_expire_and_can_only_be_consumed_once(
    authed_client: tuple[TestClient, sessionmaker[Session], Engine], purpose: AuthTokenPurpose
) -> None:
    _, session_local, _ = authed_client
    ttl = VERIFY_TTL if purpose == AuthTokenPurpose.VERIFY else RESET_TTL
    assert ttl == datetime.timedelta(hours=24 if purpose == AuthTokenPurpose.VERIFY else 1)
    with session_local() as db:
        user = db.query(UserRecord).one()
        user_id = user.id
        credential = PasswordCredentialRecord(
            user_id=user_id, email="a@example.com", password_hash="test-hash"
        )
        db.add(credential)
        before = datetime.datetime.now(datetime.UTC)
        token = issue_token(db, user_id, purpose)
        another = issue_token(db, user_id, purpose)
        after = datetime.datetime.now(datetime.UTC)
        assert token != another
        db.commit()
        db.expire_all()
        assert credential.verified_at is None
        assert credential.created_at is not None
        digest = hashlib.sha256(token.encode()).hexdigest()
        record = db.query(AuthTokenRecord).filter_by(token_hash=digest).one()
        assert record.user_id == user_id
        assert record.purpose == purpose
        assert record.token_hash != token
        assert len(record.token_hash) == 64
        assert record.used_at is None
        expiry = record.expires_at.replace(tzinfo=datetime.UTC)
        assert before + ttl <= expiry <= after + ttl
        other_purpose = (
            AuthTokenPurpose.RESET if purpose == AuthTokenPurpose.VERIFY else AuthTokenPurpose.VERIFY
        )
        assert consume_token(db, token, other_purpose) is None
        assert record.used_at is None
        assert consume_token(db, "unknown-token", purpose) is None
        assert consume_token(db, token, purpose) == user_id
        assert consume_token(db, token, purpose) is None
        db.flush()
        assert record.used_at is not None
        db.rollback()
        assert consume_token(db, token, purpose) == user_id
        db.commit()
    with session_local() as db:
        assert consume_token(db, token, purpose) is None
        expired = (
            db.query(AuthTokenRecord).filter_by(token_hash=hashlib.sha256(another.encode()).hexdigest()).one()
        )
        expired.expires_at = datetime.datetime.now(datetime.UTC) - datetime.timedelta(seconds=1)
        db.commit()
        assert consume_token(db, another, purpose) is None
        assert expired.used_at is None
        rolled_back = issue_token(db, user_id, purpose)
        db.rollback()
        assert consume_token(db, rolled_back, purpose) is None


def test_email_normalization_and_password_rules() -> None:
    assert EMAIL_SUB_PREFIX == "email:"
    assert normalize_email(" \tUser@Example.COM\n") == "user@example.com"
    assert EMAIL_PATTERN.fullmatch("user@example.com")
    assert EMAIL_PATTERN.fullmatch("invalid") is None
    for password in ["abc12345", "ABCDEFG1", "a1" + "x" * 126, "한글abc12345"]:
        assert password_problem(password) is None
    for password in ["", "abc1234", "a1" + "x" * 127, "abcdefgh", "12345678", "한글12345678"]:
        reason = password_problem(password)
        assert isinstance(reason, str) and reason
