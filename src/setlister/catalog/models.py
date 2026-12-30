from __future__ import annotations

from enum import StrEnum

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


class CatalogOrigin(StrEnum):
    """Where a catalog song came from (specs/019 R1); the first source that finds a song keeps it."""

    STREAM = "stream"
    SEED = "seed"
    CHART = "chart"
    ARTIST = "artist"
    CHANNEL = "channel"


class CatalogEntry(BaseModel):
    """One row of `data/catalog.csv`. No preview URL: it is looked up again when the index is built."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    song_id: str
    title: str
    artist: str
    itunes_track_id: int
    duration_seconds: float
    origin: CatalogOrigin


class ItunesTrack(BaseModel):
    """One `wrapperType == "track"` row of an iTunes response; the fields we do not use are ignored."""

    model_config = ConfigDict(frozen=True, extra="ignore")

    trackId: int
    trackName: str
    artistName: str
    artistId: int
    collectionName: str = ""
    trackTimeMillis: int = 0
    previewUrl: str | None = None
