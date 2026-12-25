import jwt
import pytest
from fastapi import HTTPException

from setlister.api.auth import JWT_ALGORITHM, decode_session_token, jwt_secret

pytestmark = pytest.mark.unit

FUTURE = 4102444800


def _reject(claims: dict[str, object]) -> None:
    token = jwt.encode(claims, jwt_secret(), algorithm=JWT_ALGORITHM)
    with pytest.raises(HTTPException) as error:
        decode_session_token(token)
    assert error.value.status_code == 401
    assert error.value.detail == "invalid or expired session"


@pytest.mark.parametrize("missing", ["sub", "exp"])
def test_session_token_requires_sub_and_exp(missing: str) -> None:
    claims: dict[str, object] = {"sub": "42", "exp": FUTURE}
    del claims[missing]
    _reject(claims)


def test_session_token_rejects_a_non_integer_exp() -> None:
    _reject({"sub": "42", "exp": float(FUTURE)})


@pytest.mark.parametrize("subject", ["01", "0", "-1", str(2**63), "abc"])
def test_session_token_rejects_non_canonical_or_out_of_range_subjects(subject: str) -> None:
    _reject({"sub": subject, "exp": FUTURE})


def test_session_token_accepts_a_canonical_subject() -> None:
    token = jwt.encode({"sub": "42", "exp": FUTURE}, jwt_secret(), algorithm=JWT_ALGORITHM)
    assert decode_session_token(token) == 42
