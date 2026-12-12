import datetime
from collections.abc import Generator
from unittest.mock import AsyncMock, patch
from urllib.parse import parse_qs, urlsplit

import httpx
import pytest
from authlib.integrations.base_client import MismatchingStateError
from authlib.integrations.starlette_client import OAuthError
from fastapi import FastAPI
from fastapi.responses import RedirectResponse
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session, sessionmaker

from setlister.api import main as api_main
from setlister.api.auth import SESSION_COOKIE_NAME, decode_session_token, issue_session_token, oauth
from setlister.api.email_auth import EMAIL_SUB_PREFIX
from setlister.api.main import app
from setlister.api.passwords import hash_password
from setlister.api.routers import auth as auth_routes
from setlister.api.routers.auth import FRONTEND_URL
from setlister.db.database import Base, get_db, make_engine
from setlister.db.models import PasswordCredentialRecord, UserRecord

pytestmark = pytest.mark.integration


@pytest.fixture
def client_and_user_id() -> Generator[tuple[TestClient, int]]:
    engine = make_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    testing_session_local = sessionmaker(bind=engine)

    def override_get_db() -> Generator[object]:
        db = testing_session_local()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db

    with testing_session_local() as session:
        user = UserRecord(google_sub="sub-123", email="test@example.com")
        session.add(user)
        session.commit()
        session.refresh(user)
        user_id = user.id

    yield TestClient(app), user_id

    app.dependency_overrides.clear()


def test_me_without_session_cookie_returns_401(client_and_user_id: tuple[TestClient, int]) -> None:
    client, _ = client_and_user_id

    response = client.get("/auth/me")

    assert response.status_code == 401


def test_me_with_valid_session_cookie_returns_user(client_and_user_id: tuple[TestClient, int]) -> None:
    client, user_id = client_and_user_id
    client.cookies.set(SESSION_COOKIE_NAME, issue_session_token(user_id))

    response = client.get("/auth/me")

    assert response.status_code == 200
    assert response.json() == {"id": user_id, "email": "test@example.com", "emailVerified": True}


def test_me_with_malformed_cookie_returns_401(client_and_user_id: tuple[TestClient, int]) -> None:
    client, _ = client_and_user_id
    client.cookies.set(SESSION_COOKIE_NAME, "not-a-real-token")

    response = client.get("/auth/me")

    assert response.status_code == 401


def test_me_with_token_for_nonexistent_user_returns_401(client_and_user_id: tuple[TestClient, int]) -> None:
    client, _ = client_and_user_id
    client.cookies.set(SESSION_COOKIE_NAME, issue_session_token(999_999))

    response = client.get("/auth/me")

    assert response.status_code == 401


def test_logout_instructs_client_to_clear_session_cookie(
    client_and_user_id: tuple[TestClient, int],
) -> None:
    client, user_id = client_and_user_id
    client.cookies.set(SESSION_COOKIE_NAME, issue_session_token(user_id))

    response = client.post("/auth/logout")

    assert response.status_code == 200
    set_cookie = response.headers["set-cookie"]
    assert SESSION_COOKIE_NAME in set_cookie
    assert "Max-Age=0" in set_cookie


@pytest.mark.usefixtures("google_credentials")
def test_https_oauth_uses_external_callback_and_secure_cookies(
    client_and_user_id: tuple[TestClient, int], monkeypatch: pytest.MonkeyPatch
) -> None:
    origin = "https://demo.example.com"
    monkeypatch.setenv("SETLISTER_SECURE_COOKIES", "1")
    monkeypatch.setenv("SETLISTER_SESSION_SECRET", "pytest-oauth-secret-with-enough-bytes")
    monkeypatch.setattr(auth_routes, "FRONTEND_URL", origin)
    demo_app = FastAPI()
    demo_app.dependency_overrides.update(app.dependency_overrides)
    demo_app.include_router(auth_routes.router)
    api_main.install_oauth_session(demo_app)
    client = TestClient(demo_app, base_url=origin, root_path="/api", follow_redirects=False)

    metadata = {"authorization_endpoint": "https://accounts.google.com/o/oauth2/v2/auth"}
    token = {"userinfo": {"sub": "sub-123", "email": "test@example.com"}}
    with (
        patch.object(oauth.google, "load_server_metadata", new=AsyncMock(return_value=metadata)),
        patch.object(oauth.google, "fetch_access_token", new=AsyncMock(return_value=token)),
    ):
        login = client.get("/api/auth/google/login")
        assert login.status_code == 302
        query = parse_qs(urlsplit(login.headers["location"]).query)
        assert query["redirect_uri"] == [f"{origin}/api/auth/google/callback"]
        callback = client.get(
            "/api/auth/google/callback", params={"code": "offline", "state": query["state"][0]}
        )
        assert callback.headers["location"] == origin

    assert client.get("/api/auth/me").status_code == 200
    logout = client.post("/api/auth/logout")
    assert client.get("/api/auth/me").status_code == 401
    for cookie in (
        login.headers["set-cookie"],
        *callback.headers.get_list("set-cookie"),
        logout.headers["set-cookie"],
    ):
        assert {"secure", "httponly", "samesite=lax", "path=/"} <= {
            part.strip().lower() for part in cookie.split(";")
        }


@pytest.mark.parametrize("secret", [None, "short"])
def test_https_oauth_requires_session_secret(monkeypatch: pytest.MonkeyPatch, secret: str | None) -> None:
    monkeypatch.setenv("SETLISTER_SECURE_COOKIES", "1")
    if secret is None:
        monkeypatch.delenv("SETLISTER_SESSION_SECRET", raising=False)
    else:
        monkeypatch.setenv("SETLISTER_SESSION_SECRET", secret)
    with pytest.raises(RuntimeError, match="SETLISTER_SESSION_SECRET"):
        api_main.install_oauth_session(FastAPI())


@pytest.fixture
def client_with_empty_db() -> Generator[tuple[TestClient, sessionmaker[Session]]]:
    engine = make_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    testing_session_local = sessionmaker(bind=engine)

    def override_get_db() -> Generator[object]:
        db = testing_session_local()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db

    yield TestClient(app), testing_session_local

    app.dependency_overrides.clear()


@pytest.fixture
def google_credentials(monkeypatch: pytest.MonkeyPatch) -> None:
    """The test environment has no Google credentials; give the OAuth client some."""
    monkeypatch.setattr(oauth.google, "client_id", "test-client-id")
    monkeypatch.setattr(oauth.google, "client_secret", "test-client-secret")


def test_google_login_without_credentials_redirects_to_not_configured(
    client_with_empty_db: tuple[TestClient, sessionmaker[Session]], monkeypatch: pytest.MonkeyPatch
) -> None:
    client, _ = client_with_empty_db
    monkeypatch.setattr(oauth.google, "client_id", "")
    monkeypatch.setattr(oauth.google, "client_secret", "test-client-secret")

    with patch.object(oauth.google, "authorize_redirect", new=AsyncMock()) as mock_authorize_redirect:
        response = client.get("/auth/google/login", follow_redirects=False)

    assert response.status_code == 307
    assert response.headers["location"] == f"{FRONTEND_URL}/login?error=not_configured"
    mock_authorize_redirect.assert_not_called()  # Google never sees an empty client id


@pytest.mark.usefixtures("google_credentials")
def test_google_login_delegates_to_oauth_client_and_redirects(
    client_with_empty_db: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, _ = client_with_empty_db
    fake_redirect = RedirectResponse("https://accounts.google.com/o/oauth2/auth")

    with patch.object(
        oauth.google, "authorize_redirect", new=AsyncMock(return_value=fake_redirect)
    ) as mock_authorize_redirect:
        response = client.get("/auth/google/login", follow_redirects=False)

    assert response.status_code == 307
    mock_authorize_redirect.assert_called_once()


def test_google_callback_creates_new_user_and_sets_session_cookie(
    client_with_empty_db: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, session_local = client_with_empty_db
    fake_token = {"userinfo": {"sub": "google-sub-new", "email": "new@example.com"}}

    with patch.object(oauth.google, "authorize_access_token", new=AsyncMock(return_value=fake_token)):
        response = client.get("/auth/google/callback", follow_redirects=False)

    assert response.status_code == 307
    assert SESSION_COOKIE_NAME in response.cookies

    with session_local() as session:
        user = session.query(UserRecord).filter_by(google_sub="google-sub-new").one()
        assert user.email == "new@example.com"


def test_google_callback_reuses_existing_user_without_duplicating(
    client_with_empty_db: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, session_local = client_with_empty_db
    with session_local() as session:
        session.add(UserRecord(google_sub="google-sub-existing", email="existing@example.com"))
        session.commit()

    fake_token = {"userinfo": {"sub": "google-sub-existing", "email": "existing@example.com"}}
    with patch.object(oauth.google, "authorize_access_token", new=AsyncMock(return_value=fake_token)):
        client.get("/auth/google/callback", follow_redirects=False)

    with session_local() as session:
        matches = session.query(UserRecord).filter_by(google_sub="google-sub-existing").count()
        assert matches == 1


def test_app_refuses_to_start_without_a_jwt_secret(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("SETLISTER_JWT_SECRET")

    with (
        patch("setlister.api.main.Base.metadata.create_all") as create_all,
        patch("setlister.api.main.recover_on_startup") as recover,
        patch("setlister.api.main.recover_monitors_on_startup", create=True) as recover_monitors,
        pytest.raises(RuntimeError, match="SETLISTER_JWT_SECRET"),
        TestClient(app),
    ):
        pass

    create_all.assert_not_called()
    recover.assert_not_called()
    recover_monitors.assert_not_called()


@pytest.mark.usefixtures("google_credentials")
@pytest.mark.parametrize(
    "failure",
    [httpx.ConnectError("no network"), OAuthError(error="server_error")],
    ids=["discovery-unreachable", "oauth-error"],
)
def test_google_login_failure_redirects_to_failed(
    client_with_empty_db: tuple[TestClient, sessionmaker[Session]], failure: Exception
) -> None:
    client, _ = client_with_empty_db

    with patch.object(oauth.google, "authorize_redirect", new=AsyncMock(side_effect=failure)):
        response = client.get("/auth/google/login", follow_redirects=False)

    assert response.status_code == 307
    assert response.headers["location"] == f"{FRONTEND_URL}/login?error=failed"


def test_google_callback_denied_redirects_without_a_session(
    client_with_empty_db: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, session_local = client_with_empty_db

    with patch.object(
        oauth.google, "authorize_access_token", new=AsyncMock(side_effect=OAuthError(error="access_denied"))
    ):
        response = client.get("/auth/google/callback?error=access_denied", follow_redirects=False)

    assert response.status_code == 307
    assert response.headers["location"] == f"{FRONTEND_URL}/login?error=denied"
    assert SESSION_COOKIE_NAME not in response.cookies
    with session_local() as session:
        assert session.query(UserRecord).count() == 0


@pytest.mark.parametrize(
    "failure",
    [MismatchingStateError(), OAuthError(error="invalid_grant")],
    ids=["state-mismatch", "invalid-grant"],
)
def test_google_callback_oauth_errors_redirect_to_failed(
    client_with_empty_db: tuple[TestClient, sessionmaker[Session]], failure: Exception
) -> None:
    client, _ = client_with_empty_db

    with patch.object(oauth.google, "authorize_access_token", new=AsyncMock(side_effect=failure)):
        response = client.get("/auth/google/callback", follow_redirects=False)

    assert response.status_code == 307
    assert response.headers["location"] == f"{FRONTEND_URL}/login?error=failed"
    assert SESSION_COOKIE_NAME not in response.cookies


@pytest.mark.parametrize("already_verified", [False, True])
def test_google_callback_merges_an_email_account(
    client_with_empty_db: tuple[TestClient, sessionmaker[Session]],
    already_verified: bool,
) -> None:
    client, session_local = client_with_empty_db
    verified_at = datetime.datetime(2026, 1, 1, tzinfo=datetime.UTC) if already_verified else None
    stored = hash_password("abc12345")
    with session_local() as session:
        user = UserRecord(google_sub=EMAIL_SUB_PREFIX + "b@x.com", email="b@x.com")
        session.add(user)
        session.flush()
        user_id = user.id
        session.add(
            PasswordCredentialRecord(
                user_id=user_id, email="b@x.com", password_hash=stored, verified_at=verified_at
            )
        )
        session.commit()

    before = datetime.datetime.now(datetime.UTC)
    fake_token = {"userinfo": {"sub": "g-1", "email": " B@X.COM "}}
    with patch.object(oauth.google, "authorize_access_token", new=AsyncMock(return_value=fake_token)):
        response = client.get("/auth/google/callback", follow_redirects=False)
    after = datetime.datetime.now(datetime.UTC)

    assert response.status_code == 307
    assert response.headers["location"] == FRONTEND_URL
    assert decode_session_token(response.cookies[SESSION_COOKIE_NAME]) == user_id
    with session_local() as session:
        assert session.query(UserRecord).count() == 1
        user = session.get_one(UserRecord, user_id)
        assert user.google_sub == "g-1"
        assert user.email == "b@x.com"
        credential = session.get_one(PasswordCredentialRecord, user_id)
        assert credential.password_hash == stored
        assert credential.verified_at is not None
        actual_verified_at = credential.verified_at.replace(tzinfo=datetime.UTC)
        if already_verified:
            assert actual_verified_at == verified_at
        else:
            assert before <= actual_verified_at <= after
    expected = {"id": user_id, "email": "b@x.com", "emailVerified": True}
    assert client.get("/auth/me").json() == expected
    login = client.post("/auth/login", json={"email": "b@x.com", "password": "abc12345"})
    assert login.status_code == 200
    assert login.json() == expected
