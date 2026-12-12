"""Additional review identities, separate from the frozen inference catalog."""

from __future__ import annotations

import hashlib
import json
from collections.abc import Sequence
from datetime import UTC, datetime
from enum import StrEnum
from typing import Literal

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, field_validator, model_validator

from setlister.catalog.models import CatalogEntry, ItunesTrack


class StoreCountry(StrEnum):
    US = "US"
    KR = "KR"
    JP = "JP"


class CatalogQuery(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", str_strip_whitespace=True)

    term: str = Field(min_length=1, max_length=120)
    country: StoreCountry = StoreCountry.US

    @field_validator("term")
    @classmethod
    def _single_line(cls, value: str) -> str:
        if any(ord(character) < 32 or ord(character) == 127 for character in value):
            raise ValueError("search terms must not contain control characters")
        return value


class CatalogSelection(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    itunes_track_id: int = Field(gt=0)
    country: StoreCountry = StoreCountry.US


class ReviewSong(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", str_strip_whitespace=True)

    song_id: str
    title: str = Field(min_length=1, max_length=500)
    artist: str = Field(min_length=1, max_length=500)
    album: str
    itunes_track_id: int = Field(gt=0)
    duration_seconds: float = Field(gt=0, allow_inf_nan=False)
    country: StoreCountry
    has_preview: bool

    @model_validator(mode="after")
    def _provider_identity(self) -> ReviewSong:
        if self.song_id != f"it{self.itunes_track_id}":
            raise ValueError("review song ID must match its provider track ID")
        return self


class CatalogAddition(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    schema_version: Literal[39] = 39
    provider: Literal["itunes"] = "itunes"
    reference_state: Literal["registration_pending"] = "registration_pending"
    song: ReviewSong
    base_packet_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    source_response_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    added_at: AwareDatetime = Field(default_factory=lambda: datetime.now(UTC))
    actor: str = Field(default="local_operator", min_length=1, max_length=80)


def song_from_track(track: ItunesTrack, country: StoreCountry) -> ReviewSong:
    return ReviewSong(
        song_id=f"it{track.trackId}",
        title=track.trackName,
        artist=track.artistName,
        album=track.collectionName,
        itunes_track_id=track.trackId,
        duration_seconds=track.trackTimeMillis / 1000,
        country=country,
        has_preview=bool(track.previewUrl),
    )


def existing_song_id(
    track_id: int, base: Sequence[CatalogEntry], additions: Sequence[CatalogAddition]
) -> str | None:
    for entry in base:
        if entry.itunes_track_id == track_id:
            return entry.song_id
    for addition in additions:
        if addition.song.itunes_track_id == track_id:
            return addition.song.song_id
    return None


def catalog_version(base_sha: str, additions: Sequence[CatalogAddition]) -> str:
    if any(addition.base_packet_sha256 != base_sha for addition in additions):
        raise ValueError("review additions belong to a different base packet")
    content = {
        "base_packet_sha256": base_sha,
        "additions": [
            addition.model_dump(mode="json")
            for addition in sorted(additions, key=lambda item: item.song.itunes_track_id)
        ],
    }
    return hashlib.sha256(
        json.dumps(content, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()
