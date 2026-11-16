import logging

import pytest

from setlister.api.auth import google_configured, oauth
from setlister.api.routers.auth import FRONTEND_URL, login_error_redirect

pytestmark = pytest.mark.unit


def test_login_error_redirect_points_at_the_login_page_and_logs_the_code(caplog):
    with caplog.at_level(logging.WARNING, logger="setlister.auth"):
        response = login_error_redirect("denied")

    assert response.headers["location"] == f"{FRONTEND_URL}/login?error=denied"
    assert [record.getMessage() for record in caplog.records] == ["google login failed: denied"]


@pytest.mark.parametrize(
    ("client_id", "client_secret", "configured"),
    [("id", "secret", True), ("", "secret", False), ("id", "", False), ("", "", False)],
)
def test_google_configured_needs_both_credentials(monkeypatch, client_id, client_secret, configured):
    monkeypatch.setattr(oauth.google, "client_id", client_id)
    monkeypatch.setattr(oauth.google, "client_secret", client_secret)

    assert google_configured() is configured
