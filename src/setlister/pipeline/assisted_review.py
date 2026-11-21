"""Prioritize human attention without promoting machine predictions to gold labels."""

from __future__ import annotations

from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field, model_validator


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
