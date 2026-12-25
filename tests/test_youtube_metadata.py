from unittest.mock import Mock

import httpx
import pytest

from setlister.ingest import youtube_metadata

pytestmark = pytest.mark.unit

URL = "https://www.youtube.com/watch?v=abc12345678"
API = "https://www.googleapis.com/youtube/v3/videos"


def test_lookup_without_a_key_makes_no_request(monkeypatch: pytest.MonkeyPatch) -> None:
    fake = Mock()
    monkeypatch.setattr(youtube_metadata.httpx, "get", fake)
    assert youtube_metadata.lookup_title(URL) is None
    fake.assert_not_called()


def _response(video_id: str, title: str) -> httpx.Response:
    return httpx.Response(
        200,
        request=httpx.Request("GET", API),
        json={"items": [{"id": video_id, "snippet": {"title": title}}]},
    )


def test_lookup_returns_the_matching_title_and_sends_the_key_in_a_header(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("SETLISTER_YOUTUBE_API_KEY", "test-key")
    fake = Mock(return_value=_response("abc12345678", "Concert"))
    monkeypatch.setattr(youtube_metadata.httpx, "get", fake)
    assert youtube_metadata.lookup_title(URL) == "Concert"
    fake.assert_called_once_with(
        API,
        params={"part": "snippet", "id": "abc12345678", "fields": "items(id,snippet/title)"},
        headers={"X-Goog-Api-Key": "test-key"},
        timeout=3.0,
    )


def test_lookup_http_error_returns_none(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SETLISTER_YOUTUBE_API_KEY", "test-key")
    fake = Mock(return_value=httpx.Response(403, request=httpx.Request("GET", API)))
    monkeypatch.setattr(youtube_metadata.httpx, "get", fake)
    assert youtube_metadata.lookup_title(URL) is None


@pytest.mark.parametrize("title", ["", "x" * 201])
def test_lookup_invalid_payload_returns_none(monkeypatch: pytest.MonkeyPatch, title: str) -> None:
    monkeypatch.setenv("SETLISTER_YOUTUBE_API_KEY", "test-key")
    fake = Mock(return_value=_response("abc12345678", title))
    monkeypatch.setattr(youtube_metadata.httpx, "get", fake)
    assert youtube_metadata.lookup_title(URL) is None


def test_lookup_other_video_id_returns_none(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SETLISTER_YOUTUBE_API_KEY", "test-key")
    fake = Mock(return_value=_response("xyz12345678", "Another concert"))
    monkeypatch.setattr(youtube_metadata.httpx, "get", fake)
    assert youtube_metadata.lookup_title(URL) is None
