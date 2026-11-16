"""
Assembling the reference catalog from its sources (specs/019): pure rules, and `main` for the I/O.

Standard library, httpx and pydantic only: no numpy, librosa or API layer.
"""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from typing import NamedTuple

from pydantic import BaseModel, ConfigDict

from .itunes import song_key
from .models import CatalogEntry, CatalogOrigin, ItunesTrack, Song

TARGET_SIZE = 400
PER_ARTIST = 3


class _SongRules(BaseModel):
    model_config = ConfigDict(extra="ignore")

    song_pattern: str


class _Video(BaseModel):
    model_config = ConfigDict(extra="ignore")

    rules: _SongRules
    durations: dict[str, float] = {}
    durationsNotFound: list[str] = []


class _Manifest(BaseModel):
    model_config = ConfigDict(extra="ignore")

    videos: list[_Video]


def stream_songs(manifest: Mapping[str, object]) -> list[tuple[str, str]]:
    """
    The songs streamers sang in the 017/018 spike videos, as (artist, title). A video's song chapters are the
    titles in its manifest `durations` (original length found) and `durationsNotFound` that match its
    `song_pattern`; other chapters do not match. A key-shifted take (`Title / -1key`) is the same song as the
    plain one, and a song sung twice is listed once.
    """
    songs: list[tuple[str, str]] = []
    seen: set[str] = set()
    for video in _Manifest.model_validate(manifest).videos:
        pattern = re.compile(video.rules.song_pattern)
        for chapter in (*video.durations, *video.durationsNotFound):
            found = pattern.match(chapter)
            if found is None:
                continue
            artist, title = found["artist"].strip(), re.sub(r"\s*/\s.*$", "", found["title"]).strip()
            if (key := song_key(artist, title)) not in seen:
                seen.add(key)
                songs.append((artist, title))
    return songs


class Found(NamedTuple):
    """A song a source turned up: the iTunes track, its origin and, for a seed song, the seed's own row."""

    track: ItunesTrack
    origin: CatalogOrigin
    seed: Song | None


def assemble_catalog(
    found: Sequence[Found], *, target_size: int = TARGET_SIZE, per_artist: int = PER_ARTIST
) -> list[CatalogEntry]:
    """
    Catalog entries from the sources' finds, in the order given, until `target_size`. A song already in (same
    iTunes id or same `song_key`) is not added again; when the repeat is a seed song, the entry already there
    takes the seed's id and spelling, so a seed song always keeps its `s0xx` id. `artist` finds are limited to
    `per_artist` per iTunes artist.
    """
    entries: list[CatalogEntry] = []
    where: dict[int | str, int] = {}  # iTunes track id and song key -> index in `entries`
    per_artist_taken: dict[int, int] = {}
    for item in found:
        if len(entries) >= target_size:
            break
        track = item.track
        key = song_key(track.artistName, track.trackName)
        index = where.get(track.trackId, where.get(key))
        if index is not None:
            if item.seed is not None:
                entries[index] = entries[index].model_copy(
                    update={
                        "song_id": item.seed.song_id,
                        "title": item.seed.title,
                        "artist": item.seed.artist,
                    }
                )
            continue
        if item.origin == CatalogOrigin.ARTIST:
            if per_artist_taken.get(track.artistId, 0) >= per_artist:
                continue
            per_artist_taken[track.artistId] = per_artist_taken.get(track.artistId, 0) + 1
        seed = item.seed
        where[track.trackId] = where[key] = len(entries)
        entries.append(
            CatalogEntry(
                song_id=seed.song_id if seed else f"it{track.trackId}",
                title=seed.title if seed else track.trackName,
                artist=seed.artist if seed else track.artistName,
                itunes_track_id=track.trackId,
                duration_seconds=track.trackTimeMillis / 1000,
                origin=item.origin,
            )
        )
    return entries
