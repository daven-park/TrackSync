from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Literal, Protocol

from setlister.catalog.itunes import ItunesError
from setlister.catalog.models import ItunesTrack
from setlister.catalog.setlist import SetlistEntry
from setlister.catalog.text import core_title, same_artist


@dataclass(frozen=True)
class ResolvedSong:
    song_id: str
    title: str
    artist: str
    itunes_track_id: int
    duration_seconds: float
    preview_url: str
    match: Literal["artist", "title"]


class FindTrack(Protocol):
    def find_track(self, artist: str, title: str) -> ItunesTrack | None: ...  # pragma: no cover


def candidates(entry: SetlistEntry) -> list[tuple[str, str]]:
    if entry.artist:
        pairs = [(entry.artist, entry.title), ("", entry.title)]
    elif " - " in entry.raw:
        left, right = entry.raw.split(" - ", 1)
        left = left.strip()
        right = re.split(r"\s{2,}", right)[0].strip()
        pairs = [(left, right), (right, left), ("", left), ("", right)]
    else:
        pairs = [("", entry.title)]
    unique: list[tuple[str, str]] = []
    for pair in pairs:
        if pair[1] and pair not in unique:
            unique.append(pair)
    return unique


def resolve(entry: SetlistEntry, client: FindTrack) -> ResolvedSong | None:
    for artist, title in candidates(entry):
        try:
            track = client.find_track(artist, title)
        except ItunesError:
            continue
        if track is None or not isinstance(track.previewUrl, str):
            continue
        if core_title(track.trackName) != core_title(title):
            continue
        if artist and not same_artist(track.artistName, artist):
            continue
        return ResolvedSong(
            f"it{track.trackId}",
            track.trackName,
            track.artistName,
            track.trackId,
            track.trackTimeMillis / 1000,
            track.previewUrl,
            "artist" if artist else "title",
        )
    return None
