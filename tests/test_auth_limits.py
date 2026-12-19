import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine
from sqlalchemy.orm import Session, sessionmaker
from test_job_list import authed_client as authed_client

from setlister.api.main import app

pytestmark = pytest.mark.integration


@pytest.mark.parametrize(
    ("path", "limit"),
    [("login", 10), ("signup", 5), ("password/forgot", 5), ("password/reset", 10), ("verify/resend", 5)],
)
def test_limit_and_recovery(
    authed_client: tuple[TestClient, sessionmaker[Session], Engine],
    monkeypatch: pytest.MonkeyPatch,
    path: str,
    limit: int,
) -> None:
    from setlister.api import auth_limits

    client, _, _ = authed_client
    now = 120.2
    monkeypatch.setattr(auth_limits, "monotonic", lambda: now)
    url = "/auth/" + path
    expected = 204 if path == "verify/resend" else 422
    for _ in range(limit):
        assert client.post(url, json={}).status_code == expected
    blocked = client.post(url, json={}, headers={"X-Forwarded-For": "192.0.2.1"})
    assert blocked.status_code == 429
    assert blocked.headers["retry-after"] == "60"
    assert blocked.json() == {"detail": "too many requests"}
    other = TestClient(app, client=("192.0.2.2", 5000))
    assert other.post(url, json={}).status_code != 429
    monkeypatch.setattr(auth_limits, "MAX_KEYS", 2)
    assert TestClient(app, client=("192.0.2.3", 5000)).post(url, json={}).status_code == 429
    now = 180.0
    assert client.post(url, json={}).status_code == expected
