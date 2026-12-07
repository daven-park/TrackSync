import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine
from sqlalchemy.orm import Session, sessionmaker
from test_job_list import authed_client as authed_client

from setlister.api.auth import SESSION_COOKIE_NAME, issue_session_token
from setlister.db.models import UserRecord
from setlister.ingest.channel import ChannelReadError, ChannelVideo

pytestmark = pytest.mark.integration


def test_settings_normalizes_updates_clears_and_isolates_users(
    authed_client: tuple[TestClient, sessionmaker[Session], Engine],
) -> None:
    client, session_local, _ = authed_client
    response = client.get("/settings")
    assert response.status_code == 200
    assert response.json() == {"youtubeChannelUrl": None}
    for value, expected in [
        (" youtube.com/@Ine_Ch ", "https://www.youtube.com/@Ine_Ch"),
        (
            "https://youtube.com/channel/UCabcdefghij/?q=1#live",
            "https://www.youtube.com/channel/UCabcdefghij",
        ),
        ("m.youtube.com/c/x", "https://www.youtube.com/c/x"),
        ("www.youtube.com/user/name", "https://www.youtube.com/user/name"),
    ]:
        response = client.put("/settings", json={"youtubeChannelUrl": value})
        assert response.status_code == 200
        assert response.json() == {"youtubeChannelUrl": expected}
        assert client.get("/settings").json() == response.json()
    with session_local() as db:
        first_id = db.query(UserRecord).one().id
        second = UserRecord(google_sub="sub-2", email="b@example.com")
        db.add(second)
        db.commit()
        second_id = second.id
    client.cookies.set(SESSION_COOKIE_NAME, issue_session_token(second_id))
    assert client.get("/settings").json() == {"youtubeChannelUrl": None}
    assert client.put("/settings", json={"youtubeChannelUrl": None}).status_code == 200
    assert client.put("/settings", json={"youtubeChannelUrl": "youtube.com/@other"}).json() == {
        "youtubeChannelUrl": "https://www.youtube.com/@other"
    }
    client.cookies.set(SESSION_COOKIE_NAME, issue_session_token(first_id))
    assert client.get("/settings").json() == {"youtubeChannelUrl": "https://www.youtube.com/user/name"}
    response = client.put("/settings", json={"youtubeChannelUrl": None})
    assert response.status_code == 200
    assert response.json() == {"youtubeChannelUrl": None}
    assert client.get("/settings").json() == response.json()
    client.cookies.set(SESSION_COOKIE_NAME, issue_session_token(second_id))
    assert client.get("/settings").json() == {"youtubeChannelUrl": "https://www.youtube.com/@other"}


def test_settings_rejects_invalid_channels_and_requires_authentication(
    authed_client: tuple[TestClient, sessionmaker[Session], Engine],
) -> None:
    client, _, _ = authed_client
    assert client.put("/settings", json={"youtubeChannelUrl": "youtube.com/@saved"}).status_code == 200
    for value in ["https://evil.com/@x", "https://youtube.com/watch?v=1", "abc", "", 123]:
        response = client.put("/settings", json={"youtubeChannelUrl": value})
        assert response.status_code == 422
        assert response.json()["detail"][0]["loc"] == ["body", "youtubeChannelUrl"]
        assert client.get("/settings").json() == {"youtubeChannelUrl": "https://www.youtube.com/@saved"}
    client.cookies.clear()
    for response in [client.get("/settings"), client.put("/settings", json={"youtubeChannelUrl": None})]:
        assert response.status_code == 401
        assert response.json() == {"detail": "not authenticated"}


def test_recent_lives_lists_the_channel_streams(
    authed_client: tuple[TestClient, sessionmaker[Session], Engine], monkeypatch: pytest.MonkeyPatch
) -> None:
    client, _, _ = authed_client
    assert client.put("/settings", json={"youtubeChannelUrl": "youtube.com/@Ine_Ch"}).status_code == 200
    called: list[str] = []
    items = [
        ChannelVideo(
            "abc", "다시보기", "https://www.youtube.com/watch?v=abc", "https://example.com/abc.jpg", 15158.0
        ),
        ChannelVideo("def", None, "https://www.youtube.com/watch?v=def", None, None),
    ]

    def fake_streams(channel_url: str) -> list[ChannelVideo]:
        called.append(channel_url)
        return items

    monkeypatch.setattr("setlister.api.routers.settings.recent_streams", fake_streams, raising=False)
    response = client.get("/settings/recent-lives")
    assert response.status_code == 200
    assert response.json() == {
        "channelSet": True,
        "items": [
            {
                "videoId": "abc",
                "title": "다시보기",
                "url": "https://www.youtube.com/watch?v=abc",
                "thumbnailUrl": "https://example.com/abc.jpg",
                "durationSeconds": 15158.0,
            },
            {
                "videoId": "def",
                "title": None,
                "url": "https://www.youtube.com/watch?v=def",
                "thumbnailUrl": None,
                "durationSeconds": None,
            },
        ],
    }
    assert called == ["https://www.youtube.com/@Ine_Ch"]
    items.clear()
    assert client.get("/settings/recent-lives").json() == {"channelSet": True, "items": []}


def test_recent_lives_returns_an_empty_list_without_a_channel(
    authed_client: tuple[TestClient, sessionmaker[Session], Engine], monkeypatch: pytest.MonkeyPatch
) -> None:
    client, _, _ = authed_client
    called: list[str] = []

    def fake_streams(channel_url: str) -> list[ChannelVideo]:
        called.append(channel_url)
        return []

    monkeypatch.setattr("setlister.api.routers.settings.recent_streams", fake_streams, raising=False)
    response = client.get("/settings/recent-lives")
    assert response.status_code == 200
    assert response.json() == {"channelSet": False, "items": []}
    assert client.put("/settings", json={"youtubeChannelUrl": None}).status_code == 200
    response = client.get("/settings/recent-lives")
    assert response.status_code == 200
    assert response.json() == {"channelSet": False, "items": []}
    client.cookies.clear()
    response = client.get("/settings/recent-lives")
    assert response.status_code == 401
    assert response.json() == {"detail": "not authenticated"}
    assert called == []


def test_recent_lives_502s_when_the_channel_cannot_be_read(
    authed_client: tuple[TestClient, sessionmaker[Session], Engine], monkeypatch: pytest.MonkeyPatch
) -> None:
    client, _, _ = authed_client
    assert client.put("/settings", json={"youtubeChannelUrl": "youtube.com/@Ine_Ch"}).status_code == 200
    called: list[str] = []

    def fail_streams(channel_url: str) -> list[ChannelVideo]:
        called.append(channel_url)
        raise ChannelReadError("internal details")

    monkeypatch.setattr("setlister.api.routers.settings.recent_streams", fail_streams, raising=False)
    response = client.get("/settings/recent-lives")
    assert response.status_code == 502
    assert response.json() == {"detail": "could not read the channel"}
    assert called == ["https://www.youtube.com/@Ine_Ch"]
    assert client.get("/settings").json() == {"youtubeChannelUrl": "https://www.youtube.com/@Ine_Ch"}
