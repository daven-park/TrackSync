"""Derived identity mappings and pilot decisions keep the original listening declaration intact."""

import math
import re
import unicodedata
from collections.abc import Sequence
from enum import StrEnum
from typing import Literal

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


class PilotReason(StrEnum):
    SEPARATED = "separated_calibration_gap"
    NO_POSITIVE = "no_positive"
    NO_NEGATIVE = "no_negative"
    KNOWN_RANK_ERROR = "known_rank_error"
    OVERLAP = "overlap"


class PilotRule(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    threshold: float | None
    reject_all: bool
    positives: int
    negatives: int
    reason: PilotReason
    service_approved: Literal[False] = False


def fit_raw_rule(
    positive_distances: Sequence[float],
    negative_distances: Sequence[float],
    positive_top1_correct: Sequence[bool],
) -> PilotRule:
    if len(positive_distances) != len(positive_top1_correct) or any(
        not math.isfinite(d) or d < 0 for d in [*positive_distances, *negative_distances]
    ):
        raise ValueError("calibration distances must be finite, nonnegative and paired with known ranks")
    threshold = None
    if not positive_distances:
        reason = PilotReason.NO_POSITIVE
    elif not negative_distances:
        reason = PilotReason.NO_NEGATIVE
    elif not all(positive_top1_correct):
        reason = PilotReason.KNOWN_RANK_ERROR
    elif max(positive_distances) >= min(negative_distances):
        reason = PilotReason.OVERLAP
    else:
        reason = PilotReason.SEPARATED
        lower, upper = max(positive_distances), min(negative_distances)
        threshold = lower + (upper - lower) / 2
    return PilotRule(
        threshold=threshold,
        reject_all=threshold is None,
        positives=len(positive_distances),
        negatives=len(negative_distances),
        reason=reason,
    )
