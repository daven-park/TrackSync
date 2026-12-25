import jwt
import pytest
from fastapi import HTTPException

from setlister.api.auth import JWT_ALGORITHM, decode_session_token, jwt_secret

pytestmark = pytest.mark.unit


@pytest.mark.parametrize(
    "claims",
    [
        {"sub": "1"},
        {"exp": 4102444800},
        {"sub": "1", "exp": "4102444800"},
        {"sub": "1", "exp": []},
        *[
            {"sub": sub, "exp": 4102444800}
            for sub in ("x", "0", "-1", "01", "9223372036854775808", "7" * 5000, 3)
        ],
    ],
)
def test_bad_session_claims_return_unauthorized(claims: dict[str, object]) -> None:
    token = jwt.encode(claims, jwt_secret(), algorithm=JWT_ALGORITHM)
    with pytest.raises(HTTPException) as error:
        decode_session_token(token)
    assert error.value.status_code == 401
    assert error.value.detail == "invalid or expired session"
