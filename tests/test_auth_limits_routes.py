import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine
from sqlalchemy.orm import Session, sessionmaker
from test_job_list import authed_client as authed_client

pytestmark = pytest.mark.integration


@pytest.mark.parametrize(
    ("path", "limit", "expected"),
    [
        ("/auth/signup", 5, 422),
        ("/auth/verify/resend", 5, 204),
        ("/auth/login", 10, 422),
        ("/auth/password/forgot", 5, 422),
        ("/auth/password/reset", 10, 422),
    ],
)
def test_each_email_auth_route_is_rate_limited(
    authed_client: tuple[TestClient, sessionmaker[Session], Engine],
    monkeypatch: pytest.MonkeyPatch,
    path: str,
    limit: int,
    expected: int,
) -> None:
    from setlister.api import auth_limits

    monkeypatch.setattr(auth_limits, "monotonic", lambda: 125.5)
    client, _, _ = authed_client
    for _ in range(limit):
        assert client.post(path, json={}).status_code == expected
    response = client.post(path, json={})
    assert response.status_code == 429
    assert response.json() == {"detail": "too many requests"}
