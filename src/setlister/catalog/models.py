from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Song:
    song_id: str
    title: str
    artist: str


@dataclass(frozen=True)
class Performance:
    """A single rendition of a Song -- the original recording or a cover."""

    performance_id: str
    song_id: str
    is_original: bool = False
    source_path: str | None = None
    """Path to a raw audio file or a precomputed feature file, depending on the FeatureExtractor."""
