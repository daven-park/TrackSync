"""Derived identity mappings and pilot decisions keep the original listening declaration intact."""

import re
import unicodedata
from collections.abc import Sequence
from enum import StrEnum

from pydantic import BaseModel, ConfigDict

from setlister.catalog.models import CatalogEntry
from setlister.pipeline.label_review import ReviewKind, ReviewSpan, ReviewTarget


class ResolvedKind(StrEnum):
    KNOWN = "known"
    UNKNOWN = "unknown"
    NON_SINGING = "non_singing"
    UNRESOLVED = "unresolved"
    AMBIGUOUS = "ambiguous"


class ResolvedIdentity(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    kind: ResolvedKind
    song_id: str | None
    candidates: list[str]
    source_target: ReviewTarget
    evidence: str


def resolve_identity(span: ReviewSpan, catalog: Sequence[CatalogEntry]) -> ResolvedIdentity:
    def result(kind: ResolvedKind, evidence: str, ids: list[str]) -> ResolvedIdentity:
        return ResolvedIdentity(
            kind=kind,
            song_id=ids[0] if kind == ResolvedKind.KNOWN else None,
            candidates=ids,
            source_target=span.target,
            evidence=evidence,
        )

    if span.kind == ReviewKind.UNCERTAIN or span.target == ReviewTarget.UNRESOLVED:
        return result(ResolvedKind.UNRESOLVED, "explicit_unresolved", [])
    if span.kind != ReviewKind.SINGING:
        return result(ResolvedKind.NON_SINGING, "explicit_non_singing", [])
    if span.target == ReviewTarget.CATALOG_SONG:
        if span.expected_song_id not in {s.song_id for s in catalog}:
            raise ValueError(f"unknown catalog ID: {span.expected_song_id}")
        assert span.expected_song_id is not None
        return result(ResolvedKind.KNOWN, "declared_catalog_id", [span.expected_song_id])

    def normalized(text: str) -> str:
        return re.sub(r"[\W_]+", "", unicodedata.normalize("NFKC", text).casefold())

    matches = sorted(
        s.song_id
        for s in catalog
        if normalized(s.title) == normalized(span.title) and normalized(s.artist) == normalized(span.artist)
    )
    if len(matches) == 1:
        return result(ResolvedKind.KNOWN, "unique_exact_title_artist", matches)
    if matches:
        return result(ResolvedKind.AMBIGUOUS, "multiple_exact_title_artist", matches)
    return result(ResolvedKind.UNKNOWN, "declared_outside_without_exact_metadata_match", [])
