"""Prioritize human attention without promoting machine predictions to gold labels."""

from __future__ import annotations

import hashlib
import math
from datetime import UTC, datetime
from enum import StrEnum

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, model_validator

from setlister.pipeline.label_review import ReviewKind


class DraftDisposition(StrEnum):
    AUTO_DEFERRED = "auto_deferred"
    NEEDS_REVIEW = "needs_review"
    AUTO_SUGGESTED = "auto_suggested"


class DraftCandidate(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    item_id: str = Field(min_length=1)
    video_id: str = Field(min_length=1)
    start: float = Field(ge=0, allow_inf_nan=False)
    end: float = Field(gt=0, allow_inf_nan=False)
    top1_id: str = Field(min_length=1)
    top2_id: str = Field(min_length=1)
    score: float = Field(allow_inf_nan=False)
    second_score: float = Field(allow_inf_nan=False)
    secondary_id: str | None
    window_agreement: float = Field(ge=0, le=1)
    threshold: float = Field(allow_inf_nan=False)
    margin_threshold: float = Field(default=0.05, ge=0, allow_inf_nan=False)

    @model_validator(mode="after")
    def _ordered(self) -> DraftCandidate:
        if self.end <= self.start or self.score < self.second_score:
            raise ValueError("candidate time and retrieval scores must be ordered")
        return self


class TriageResult(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    disposition: DraftDisposition
    reasons: list[str]


def triage(candidate: DraftCandidate) -> TriageResult:
    if candidate.score < candidate.threshold:
        return TriageResult(disposition=DraftDisposition.AUTO_DEFERRED, reasons=["below_threshold"])
    reasons: list[str] = []
    if candidate.score - candidate.second_score < candidate.margin_threshold - 1e-12:
        reasons.append("small_margin")
    if candidate.secondary_id is None:
        reasons.append("secondary_unavailable")
    elif candidate.secondary_id != candidate.top1_id:
        reasons.append("model_disagreement")
    if candidate.window_agreement < 0.7:
        reasons.append("window_disagreement")
    return TriageResult(
        disposition=DraftDisposition.NEEDS_REVIEW if reasons else DraftDisposition.AUTO_SUGGESTED,
        reasons=reasons,
    )


class AuditWindow(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    item_id: str
    video_id: str
    start: float
    end: float


def audit_windows(
    video_id: str, duration: float, *, seed: int = 37, count: int = 3, length: float = 30
) -> list[AuditWindow]:
    if duration <= 0 or count <= 0 or length <= 0 or not math.isfinite(duration) or not math.isfinite(length):
        raise ValueError("audit budgets must be finite and positive")
    actual_count = min(count, max(1, int(duration / length)))
    width = duration / actual_count
    windows: list[AuditWindow] = []
    for index in range(actual_count):
        token = hashlib.sha256(f"{seed}:{video_id}:{index}".encode()).digest()
        fraction = int.from_bytes(token[:8], "big") / (2**64 - 1)
        start = index * width + fraction * max(0.0, width - length)
        windows.append(
            AuditWindow(
                item_id=f"audit:{video_id}:{index}",
                video_id=video_id,
                start=start,
                end=min(duration, start + length),
            )
        )
    return windows


class ReviewDecision(StrEnum):
    CONFIRM = "confirm"
    CORRECT = "correct"
    NOT_SINGING = "not_singing"
    UNSURE = "unsure"


class ReviewAction(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", str_strip_whitespace=True)

    item_id: str = Field(min_length=1, max_length=200)
    decision: ReviewDecision
    song_id: str | None = None
    actor: str = Field(default="local_operator", min_length=1, max_length=80)
    recorded_at: AwareDatetime = Field(default_factory=lambda: datetime.now(UTC))
    audit_label: ReviewKind | None = None


def validate_action(
    action: ReviewAction, item_id: str, suggestion_id: str | None, catalog_ids: set[str]
) -> None:
    if action.item_id != item_id:
        raise ValueError("unknown review item")
    if action.decision in (ReviewDecision.CONFIRM, ReviewDecision.CORRECT):
        if action.song_id not in catalog_ids:
            raise ValueError("review requires a known catalog song")
        if action.decision == ReviewDecision.CONFIRM and action.song_id != suggestion_id:
            raise ValueError("confirmation must match the displayed suggestion")
    elif action.song_id is not None:
        raise ValueError("non-singing and unsure decisions must have a null song ID")
    if item_id.startswith("audit:"):
        if action.audit_label is None:
            raise ValueError("audit windows require an explicit audible label")
        if action.decision in (ReviewDecision.CONFIRM, ReviewDecision.CORRECT):
            if action.audit_label != ReviewKind.SINGING:
                raise ValueError("a song target requires audible singing")
        elif action.decision == ReviewDecision.NOT_SINGING:
            if action.audit_label not in (ReviewKind.TALK, ReviewKind.BGM):
                raise ValueError("non-singing audit decisions must distinguish talk and background music")
        elif action.audit_label not in (ReviewKind.SINGING, ReviewKind.UNCERTAIN):
            raise ValueError("uncertain audit decisions cannot silently become negative gold")
    elif action.audit_label is not None:
        raise ValueError("audible audit labels belong to blind spot-check windows")
