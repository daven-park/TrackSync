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
    origin: Literal["channel", "chart", "artist"] = "channel"


class TrackSource(Protocol):
    def search_tracks(self, term: str, country: str = "US") -> list[ItunesTrack]: ...  # pragma: no cover

    def lookup_tracks(
        self, ids: Sequence[int], country: str = "KR"
    ) -> list[ItunesTrack]: ...  # pragma: no cover


def _attempts_with_side(
    entry: SetlistEntry, title_side: Literal["left", "right"] | None
) -> list[tuple[list[str], list[str], Literal["left", "right", "paren", "title"]]]:
    pairs: list[tuple[list[str], list[str], Literal["left", "right", "paren", "title"]]] = []
    title_only = song_names(entry.title)
    if " - " in entry.raw:
        left, rest = entry.raw.split(" - ", 1)
        right = re.split(r"\s{2,}|\s+-\s+|\s+/\s*", rest)[0].strip()
        right_titles = song_names(right)
        if not re.search(r"\s{2,}", rest) and " " in right:
            right_titles = list(dict.fromkeys(right_titles + song_names(right.rsplit(" ", 1)[0])))
        pairs = [
            (right_titles, song_names(left), "left"),
            (song_names(left), song_names(right), "right"),
        ]
        title_only = song_names(left) if title_side == "left" else right_titles
    elif entry.artist:
        pairs = [(song_names(entry.title), song_names(entry.artist), "paren")]
    pairs = [(titles, artists, side) for titles, artists, side in pairs if titles and artists]
    if title_side is not None and title_only:
        pairs.append((title_only, [], "title"))
    return pairs


def attempts(
    entry: SetlistEntry, title_side: Literal["left", "right"] | None = None
) -> list[tuple[list[str], list[str]]]:
    return [(titles, artists) for titles, artists, _ in _attempts_with_side(entry, title_side)]


def resolve_with_side(
    entry: SetlistEntry,
    client: TrackSource,
    title_side: Literal["left", "right"] | None = None,
) -> tuple[ResolvedSong, Literal["left", "right", "paren", "title"]] | None:
    for titles, artists, side in _attempts_with_side(entry, title_side):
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
            song = ResolvedSong(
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
            return song, side
    return None


def resolve(
    entry: SetlistEntry,
    client: TrackSource,
    title_side: Literal["left", "right"] | None = None,
) -> ResolvedSong | None:
    result = resolve_with_side(entry, client, title_side)
    return result[0] if result is not None else None
