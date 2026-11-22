"""Metadata evidence and scoped diagnostics; neither is independent ground truth."""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Sequence
from enum import StrEnum

from pydantic import BaseModel, ConfigDict

from setlister.catalog.models import CatalogEntry
from setlister.pipeline.assisted_review import (
    DraftCandidate,
    DraftDisposition,
    ReviewAction,
    ReviewDecision,
    triage,
)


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


class AcceptanceCounts(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    accepted: int
    correct: int
    wrong: int
    unresolved: int
    unreviewed: int
    precision: float | None


class ReviewDiagnosticSummary(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    reviewed_items: int
    unreviewed_items: int
    labeled_song_items: int
    confirm: int
    correct: int
    unsure: int
    not_singing: int
    threshold_only: AcceptanceCounts
    guarded: AcceptanceCounts


def _acceptance(accepted: Sequence[DraftCandidate], latest: dict[str, ReviewAction]) -> AcceptanceCounts:
    correct = wrong = unresolved = unreviewed = 0
    for candidate in accepted:
        action = latest.get(candidate.item_id)
        if action is None:
            unreviewed += 1
        elif action.decision == ReviewDecision.UNSURE:
            unresolved += 1
        elif action.decision == ReviewDecision.NOT_SINGING or action.song_id != candidate.top1_id:
            wrong += 1
        else:
            correct += 1
    return AcceptanceCounts(
        accepted=len(accepted),
        correct=correct,
        wrong=wrong,
        unresolved=unresolved,
        unreviewed=unreviewed,
        precision=correct / (correct + wrong) if correct + wrong else None,
    )


def reviewed_summary(
    candidates: Sequence[DraftCandidate], actions: Sequence[ReviewAction]
) -> ReviewDiagnosticSummary:
    known = {candidate.item_id for candidate in candidates}
    if len(known) != len(candidates):
        raise ValueError("duplicate candidate identities")
    latest: dict[str, ReviewAction] = {}
    for action in actions:
        if action.item_id not in known:
            raise ValueError("unknown review item")
        previous = latest.get(action.item_id)
        if previous is None or previous.recorded_at <= action.recorded_at:
            latest[action.item_id] = action
    counts = {kind: sum(action.decision == kind for action in latest.values()) for kind in ReviewDecision}
    return ReviewDiagnosticSummary(
        reviewed_items=len(latest),
        unreviewed_items=len(candidates) - len(latest),
        labeled_song_items=counts[ReviewDecision.CONFIRM] + counts[ReviewDecision.CORRECT],
        confirm=counts[ReviewDecision.CONFIRM],
        correct=counts[ReviewDecision.CORRECT],
        unsure=counts[ReviewDecision.UNSURE],
        not_singing=counts[ReviewDecision.NOT_SINGING],
        threshold_only=_acceptance([c for c in candidates if c.score >= c.threshold], latest),
        guarded=_acceptance(
            [c for c in candidates if triage(c).disposition == DraftDisposition.AUTO_SUGGESTED], latest
        ),
    )
