from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field


class Song(BaseModel):
    """Frozen, validated -- reject unknown/malformed fields rather than silently ignore them."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    song_id: str
    title: str
    artist: str


class Performance(BaseModel):
    """A single rendition of a Song -- the original recording or a cover."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    performance_id: str
    song_id: str
    is_original: bool = False
    source_path: str | None = Field(
        default=None,
        description="Raw audio file or precomputed feature file, depending on the FeatureExtractor.",
    )
