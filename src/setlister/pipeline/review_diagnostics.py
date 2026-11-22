"""Metadata evidence and scoped diagnostics; neither is independent ground truth."""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Sequence
from enum import StrEnum

from pydantic import BaseModel, ConfigDict

from setlister.catalog.models import CatalogEntry


class ReviewedIdentity(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    song_id: str
    title: str
    artist: str
    itunes_track_id: int | None = None


class CatalogFinding(StrEnum):
    EXACT_REFERENCE = "exact_reference"
    POSSIBLE_SAME_SONG = "possible_same_song"
    TITLE_ONLY = "title_only"
    ARTIST_ONLY = "artist_only"
    METADATA_NOT_FOUND = "metadata_not_found"


class CatalogAudit(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    identity: ReviewedIdentity
    kind: CatalogFinding
    matching_ids: list[str]


def _normalized(value: str) -> str:
    return re.sub(r"[\W_]+", "", unicodedata.normalize("NFKC", value).casefold())


def audit_catalog(identity: ReviewedIdentity, base: Sequence[CatalogEntry]) -> CatalogAudit:
    exact = [
        row.song_id
        for row in base
        if row.song_id == identity.song_id
        or (identity.itunes_track_id is not None and row.itunes_track_id == identity.itunes_track_id)
    ]
    title = {row.song_id for row in base if _normalized(row.title) == _normalized(identity.title)}
    artist = {row.song_id for row in base if _normalized(row.artist) == _normalized(identity.artist)}
    for kind, ids in (
        (CatalogFinding.EXACT_REFERENCE, exact),
        (CatalogFinding.POSSIBLE_SAME_SONG, sorted(title & artist)),
        (CatalogFinding.TITLE_ONLY, sorted(title)),
        (CatalogFinding.ARTIST_ONLY, sorted(artist)),
    ):
        if ids:
            return CatalogAudit(identity=identity, kind=kind, matching_ids=ids)
    return CatalogAudit(identity=identity, kind=CatalogFinding.METADATA_NOT_FOUND, matching_ids=[])
