import pytest
from fastapi import HTTPException

from setlister.api.auth import parse_google_profile

pytestmark = pytest.mark.unit


def test_parse_google_profile_accepts_well_formed_userinfo():
    profile = parse_google_profile({"sub": "abc123", "email": "user@example.com"})

    assert profile.sub == "abc123"
    assert profile.email == "user@example.com"


def test_parse_google_profile_rejects_missing_email():
    with pytest.raises(HTTPException) as exc_info:
        parse_google_profile({"sub": "abc123"})

    assert exc_info.value.status_code == 502


def test_parse_google_profile_rejects_non_dict_payload():
    with pytest.raises(HTTPException) as exc_info:
        parse_google_profile(None)

    assert exc_info.value.status_code == 502
