from __future__ import annotations

import pytest

from setlister.api.auth import jwt_secret

pytestmark = pytest.mark.unit


def test_jwt_secret_requires_the_env_var(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("SETLISTER_JWT_SECRET", raising=False)

    with pytest.raises(RuntimeError, match="SETLISTER_JWT_SECRET"):
        jwt_secret()
