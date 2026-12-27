from __future__ import annotations

from collections.abc import Mapping

import httpx
import pytest
from pydantic import JsonValue

from setlister.catalog.resolve import ResolvedSong, itunes_search, resolve
from setlister.catalog.setlist import SetlistEntry

pytestmark = pytest.mark.unit


def _row(**fields: JsonValue) -> dict[str, JsonValue]:
    return {
        "kind": "song",
        "trackId": 12,
        "trackName": "To. X [버전]",
        "artistName": "가수 이름",
        "trackTimeMillis": 185500,
        "previewUrl": "https://audio.example.test/preview.m4a",
    } | fields


@pytest.mark.parametrize("artist", [None, "가수"])
@pytest.mark.parametrize("duration", [185500, 185500.0, None, "bad", True])
def test_matches_title_and_artist(artist: str | None, duration: JsonValue) -> None:
    calls: list[str] = []

    def search(term: str) -> list[Mapping[str, object]]:
        calls.append(term)
        return [_row(trackName="다른 제목"), _row(trackTimeMillis=duration), _row(trackId=13)]

    assert resolve(SetlistEntry(1, "To. X", artist), search) == ResolvedSong(
        "it12",
        "To. X [버전]",
        "가수 이름",
        12,
        185.5 if isinstance(duration, (int, float)) and not isinstance(duration, bool) else 0.0,
        "https://audio.example.test/preview.m4a",
    )
    assert calls == ["To. X 가수" if artist else "To. X"]


@pytest.mark.parametrize("matches", [True, False])
@pytest.mark.parametrize("first", [[], [_row(artistName="다른 사람")], [_row(trackName="다른 제목")]])
def test_retries_title_only_when_artist_differs(first: list[Mapping[str, object]], matches: bool) -> None:
    calls: list[str] = []

    def search(term: str) -> list[Mapping[str, object]]:
        calls.append(term)
        if len(calls) == 1:
            return first
        return [_row()] if matches else [_row(artistName="다른 사람")]

    result = resolve(SetlistEntry(0, "To. X", "가수"), search)
    assert (result is not None) is matches
    assert calls == ["To. X 가수", "To. X"]


def test_returns_none_without_a_match() -> None:
    calls: list[str] = []

    def search(term: str) -> list[Mapping[str, object]]:
        calls.append(term)
        return [_row(trackName="다른 곡")]

    assert resolve(SetlistEntry(0, "없는 제목", None), search) is None
    assert calls == ["없는 제목"]
    assert resolve(SetlistEntry(0, "To. X", None), lambda term: []) is None


@pytest.mark.parametrize(
    "fields",
    [
        {"kind": "album"},
        {"kind": None},
        {"trackId": "12"},
        {"trackId": None},
        {"trackId": True},
        {"trackName": None},
        {"trackName": 1},
        {"artistName": None},
        {"artistName": []},
        {"previewUrl": None},
        {"previewUrl": 1},
    ],
)
def test_skips_malformed_results(fields: dict[str, JsonValue]) -> None:
    bad = _row(**fields)
    assert resolve(SetlistEntry(0, "To. X", None), lambda term: [bad]) is None
    assert resolve(SetlistEntry(0, "To. X", None), lambda term: [bad, _row()]) is not None
    no_duration = _row()
    del no_duration["trackTimeMillis"]
    result = resolve(SetlistEntry(0, "To. X", None), lambda term: [no_duration])
    assert result is not None
    assert result.duration_seconds == 0.0


def test_itunes_search_params_and_errors() -> None:
    calls: list[httpx.Request] = []
    sleeps: list[float] = []
    events: list[str] = []
    responses = [
        httpx.Response(200, json={"results": [_row(), None, "bad", {}]}),
        httpx.Response(503),
        httpx.Response(200, content=b"not JSON"),
        httpx.Response(200, json=[]),
        httpx.Response(200, json={}),
        httpx.Response(200, json={"results": None}),
    ]

    def sleep(seconds: float) -> None:
        sleeps.append(seconds)
        events.append("sleep")

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        events.append("request")
        assert str(request.url.copy_with(query=None)) == "https://itunes.apple.com/search"
        assert dict(request.url.params) == {
            "term": "제목 가수",
            "country": "KR",
            "entity": "song",
            "limit": "10",
        }
        if responses:
            return responses.pop(0)
        raise httpx.ConnectError("fixture offline", request=request)

    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        search = itunes_search(client, sleep=sleep)
        assert search("제목 가수") == [_row(), {}]
        assert sleeps == []
        for _ in range(6):
            assert search("제목 가수") == []
    assert len(calls) == 7
    assert sleeps == [3.0] * 6
    assert events == ["request"] + ["sleep", "request"] * 6
