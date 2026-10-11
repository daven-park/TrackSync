from __future__ import annotations

import pytest

from setlister.api.auth import jwt_secret

pytestmark = pytest.mark.unit


def test_jwt_secret_requires_the_env_var(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("SETLISTER_JWT_SECRET", raising=False)

    with pytest.raises(RuntimeError, match="SETLISTER_JWT_SECRET"):
        jwt_secret()


def test_jwt_secret_rejects_a_31_byte_secret(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SETLISTER_JWT_SECRET", "x" * 31)

    with pytest.raises(RuntimeError, match=r"SETLISTER_JWT_SECRET.*32"):
        jwt_secret()


def test_jwt_secret_accepts_exactly_32_bytes(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SETLISTER_JWT_SECRET", "x" * 32)

    assert jwt_secret() == "x" * 32
