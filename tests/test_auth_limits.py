from types import SimpleNamespace

import pytest
from fastapi import HTTPException, Request

from setlister.api import auth_limits

pytestmark = pytest.mark.unit


@pytest.fixture(autouse=True)
def fixed_time(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(auth_limits, "monotonic", lambda: 125.5)


def _request(route: str, host: str | None = "192.0.2.1") -> Request:
    client = (host, 1234) if host is not None else None
    return Request({"type": "http", "route": SimpleNamespace(name=route), "client": client})


def _refused(request: Request) -> HTTPException:
    with pytest.raises(HTTPException) as error:
        auth_limits.limit_auth(request)
    assert error.value.status_code == 429
    assert error.value.detail == "too many requests"
    return error.value


@pytest.mark.parametrize("route", ["login", "reset_password"])
def test_login_and_reset_allow_ten_requests_a_minute(route: str) -> None:
    request = _request(route)
    for _ in range(10):
        auth_limits.limit_auth(request)
    _refused(request)


@pytest.mark.parametrize("route", ["signup", "resend_verification", "forgot_password"])
def test_other_routes_allow_five_requests_a_minute(route: str) -> None:
    request = _request(route)
    for _ in range(5):
        auth_limits.limit_auth(request)
    _refused(request)


def test_counts_are_per_client_and_route() -> None:
    for _ in range(5):
        auth_limits.limit_auth(_request("signup"))
    auth_limits.limit_auth(_request("signup", "192.0.2.2"))
    auth_limits.limit_auth(_request("forgot_password"))
    _refused(_request("signup"))


def test_a_new_window_clears_every_count(monkeypatch: pytest.MonkeyPatch) -> None:
    requests = [_request("signup"), _request("forgot_password")]
    for request in requests:
        for _ in range(5):
            auth_limits.limit_auth(request)
        _refused(request)
    monkeypatch.setattr(auth_limits, "monotonic", lambda: 180.0)
    for request in requests:
        auth_limits.limit_auth(request)


def test_retry_after_counts_down_to_the_next_window(monkeypatch: pytest.MonkeyPatch) -> None:
    request = _request("signup")
    for _ in range(5):
        auth_limits.limit_auth(request)
    assert _refused(request).headers == {"Retry-After": "55"}
    monkeypatch.setattr(auth_limits, "monotonic", lambda: 179.9)
    assert _refused(request).headers == {"Retry-After": "1"}


def test_a_full_key_table_refuses_only_new_keys(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(auth_limits, "MAX_KEYS", 1)
    auth_limits.limit_auth(_request("login"))
    _refused(_request("signup"))
    auth_limits.limit_auth(_request("login"))


def test_a_missing_client_uses_the_unknown_key() -> None:
    auth_limits.limit_auth(_request("signup", None))
    assert auth_limits._counts == {("unknown", "signup"): 1}
