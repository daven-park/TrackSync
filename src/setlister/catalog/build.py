"""
Assembling the reference catalog from its sources (specs/019): pure rules, and `main` for the I/O.

Standard library, httpx and pydantic only: no numpy, librosa or API layer.
"""

from __future__ import annotations

import re
from collections.abc import Mapping

from pydantic import BaseModel, ConfigDict

from .itunes import song_key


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
