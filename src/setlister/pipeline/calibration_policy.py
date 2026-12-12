"""Empirical threshold comparisons retain every error and never certify service precision."""

import math
from collections.abc import Sequence
from enum import StrEnum
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from setlister.pipeline.precision_validation import AcceptedCase, CaseLabel


class ScoreDirection(StrEnum):
    LOWER = "lower"
    HIGHER = "higher"


class CalibrationObservation(AcceptedCase):
    score: float = Field(allow_inf_nan=False)


class ThresholdSummary(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    threshold: float | None
    accepted_labeled: int
    correct: int
    wrong_known: int
    outside_accepts: int
    non_singing_accepts: int
    excluded_accepted: int
    known_total: int
    observed_precision: float | None
    known_correct_fill: float | None


class CalibrationFrontier(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    direction: ScoreDirection
    target_precision: float
    points: list[ThresholdSummary]
    selected: ThresholdSummary
    role: Literal["calibration"] = "calibration"
    independent_evaluation: Literal[False] = False
    service_approved: Literal[False] = False


def threshold_summary(
    observations: Sequence[CalibrationObservation], direction: ScoreDirection, threshold: float | None
) -> ThresholdSummary:
    if len({row.case_id for row in observations}) != len(observations):
        raise ValueError("calibration case IDs must be unique")
    if threshold is not None and not math.isfinite(threshold):
        raise ValueError("threshold must be finite")
    accepted = [
        row
        for row in observations
        if threshold is not None
        and (row.score <= threshold if direction == ScoreDirection.LOWER else row.score >= threshold)
    ]
    known = [row for row in observations if row.label == CaseLabel.KNOWN]
    correct = sum(
        row.label == CaseLabel.KNOWN and row.predicted_song_id == row.expected_song_id for row in accepted
    )
    wrong_known = sum(
        row.label == CaseLabel.KNOWN and row.predicted_song_id != row.expected_song_id for row in accepted
    )
    outside = sum(row.label == CaseLabel.OUTSIDE for row in accepted)
    non_singing = sum(row.label == CaseLabel.NON_SINGING for row in accepted)
    total = correct + wrong_known + outside + non_singing
    return ThresholdSummary(
        threshold=threshold,
        accepted_labeled=total,
        correct=correct,
        wrong_known=wrong_known,
        outside_accepts=outside,
        non_singing_accepts=non_singing,
        excluded_accepted=sum(row.label == CaseLabel.UNRESOLVED for row in accepted),
        known_total=len(known),
        observed_precision=correct / total if total else None,
        known_correct_fill=correct / len(known) if known else None,
    )


def calibration_frontier(
    observations: Sequence[CalibrationObservation],
    direction: ScoreDirection,
    target_precision: float = 0.95,
) -> CalibrationFrontier:
    if (
        isinstance(target_precision, bool)
        or not math.isfinite(target_precision)
        or not 0 < target_precision < 1
    ):
        raise ValueError("target precision must be finite and strictly between zero and one")
    scores = sorted({row.score for row in observations if row.label != CaseLabel.UNRESOLVED})
    points = [threshold_summary(observations, direction, threshold) for threshold in (None, *scores)]
    eligible = [
        point
        for point in points
        if point.correct > 0
        and point.observed_precision is not None
        and point.observed_precision >= target_precision
    ]

    def priority(point: ThresholdSummary) -> tuple[int, int, float]:
        assert point.threshold is not None
        wrong = point.accepted_labeled - point.correct
        strictness = -point.threshold if direction == ScoreDirection.LOWER else point.threshold
        return point.correct, -wrong, strictness

    return CalibrationFrontier(
        direction=direction,
        target_precision=target_precision,
        points=points,
        selected=max(eligible, key=priority) if eligible else points[0],
    )
