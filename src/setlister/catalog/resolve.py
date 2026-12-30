from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Literal, Protocol

from setlister.catalog.itunes import ItunesError, usable
from setlister.catalog.models import ItunesTrack
from setlister.catalog.setlist import SetlistEntry, song_names
from setlister.catalog.text import core_title, same_artist


@dataclass(frozen=True)
class ResolvedSong:
    song_id: str
    title: str
    artist: str
    itunes_track_id: int
    duration_seconds: float
    preview_url: str
    match: Literal["artist", "title", "audio"]
    us_title: str = ""
    us_artist: str = ""


class TrackSource(Protocol):
    def search_tracks(self, term: str, country: str = "US") -> list[ItunesTrack]: ...  # pragma: no cover

    def lookup_tracks(
        self, ids: Sequence[int], country: str = "KR"
    ) -> list[ItunesTrack]: ...  # pragma: no cover


def attempts(entry: SetlistEntry) -> list[tuple[list[str], list[str]]]:
    if entry.artist:
        pairs = [(song_names(entry.title), song_names(entry.artist)), (song_names(entry.title), [])]
    elif " - " in entry.raw:
        left, rest = entry.raw.split(" - ", 1)
        right = re.split(r"\s{2,}|\s+-\s+|\s+/\s*", rest)[0].strip()
        fallback = right if re.search(r"\s{2,}", rest) else left
        pairs = [
            (song_names(right), song_names(left)),
            (song_names(left), song_names(right)),
            (song_names(fallback), []),
        ]
    else:
        pairs = [(song_names(entry.title), [])]
    return [(titles, artists) for titles, artists in pairs if titles]


def resolve(entry: SetlistEntry, client: TrackSource) -> ResolvedSong | None:
    for titles, artists in attempts(entry):
        terms = [f"{artist} {title}" for artist in artists for title in titles] + titles
        tracks: dict[int, ItunesTrack] = {}
        for term in terms[:4]:
            try:
                for track in client.search_tracks(term):
                    tracks.setdefault(track.trackId, track)
            except ItunesError:
                continue
        if not tracks:
            continue
        try:
            korean = {track.trackId: track for track in client.lookup_tracks(list(tracks), country="KR")}
        except ItunesError:
            korean = {}
        wanted = {core_title(title) for title in titles}
        for track in tracks.values():
            localized = korean.get(track.trackId, track)
            if core_title(track.trackName) not in wanted and core_title(localized.trackName) not in wanted:
                continue
            if not isinstance(track.previewUrl, str) or not usable(track, titles[0]):
                continue
            if artists and not any(
                same_artist(name, artist)
                for artist in artists
                for name in (track.artistName, localized.artistName)
            ):
                continue
            return ResolvedSong(
                f"it{track.trackId}",
                localized.trackName or track.trackName,
                localized.artistName or track.artistName,
                track.trackId,
                track.trackTimeMillis / 1000,
                track.previewUrl,
                "artist" if artists else "title",
                track.trackName,
                track.artistName,
            )
    return None
