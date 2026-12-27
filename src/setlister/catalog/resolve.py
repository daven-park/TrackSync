from __future__ import annotations

import time
from collections.abc import Callable, Mapping
from dataclasses import dataclass

import httpx
from pydantic import JsonValue

from setlister.catalog.setlist import SetlistEntry
from setlister.catalog.text import core_title, same_artist

Search = Callable[[str], list[Mapping[str, object]]]


@dataclass(frozen=True)
class ResolvedSong:
    song_id: str
    title: str
    artist: str
    itunes_track_id: int
    duration_seconds: float
    preview_url: str


def _match(entry: SetlistEntry, results: list[Mapping[str, object]]) -> ResolvedSong | None:
    for result in results:
        track_id = result.get("trackId")
        title = result.get("trackName")
        artist = result.get("artistName")
        preview = result.get("previewUrl")
        if (
            result.get("kind") != "song"
            or not isinstance(track_id, int)
            or isinstance(track_id, bool)
            or not isinstance(title, str)
            or not isinstance(artist, str)
            or not isinstance(preview, str)
        ):
            continue
        if core_title(title) != core_title(entry.title) or (
            entry.artist and not same_artist(artist, entry.artist)
        ):
            continue
        millis = result.get("trackTimeMillis")
        duration = millis / 1000 if isinstance(millis, (int, float)) and not isinstance(millis, bool) else 0.0
        return ResolvedSong(f"it{track_id}", title, artist, track_id, duration, preview)
    return None


def resolve(entry: SetlistEntry, search: Search) -> ResolvedSong | None:
    term = f"{entry.title} {entry.artist}" if entry.artist else entry.title
    song = _match(entry, search(term))
    if song is None and entry.artist:
        return _match(entry, search(entry.title))
    return song


def itunes_search(client: httpx.Client, sleep: Callable[[float], None] = time.sleep) -> Search:
    asked = False

    def search(term: str) -> list[Mapping[str, object]]:
        nonlocal asked
        if asked:
            sleep(3.0)
        asked = True
        try:
            response = client.get(
                "https://itunes.apple.com/search",
                params={"term": term, "country": "KR", "entity": "song", "limit": 10},
            )
            response.raise_for_status()
            data: JsonValue = response.json()
        except (httpx.HTTPError, ValueError):
            return []
        results = data.get("results") if isinstance(data, dict) else None
        if not isinstance(results, list):
            return []
        rows: list[Mapping[str, object]] = []
        for result in results:
            if isinstance(result, dict):
                rows.append(result)
        return rows

    return search
