"""Source-disjoint diagnostics still reuse calibration labels and cannot approve a service."""

from collections.abc import Sequence
from typing import Literal

from pydantic import BaseModel, ConfigDict

from setlister.pipeline.calibration_policy import (
    CalibrationObservation,
    ScoreDirection,
    ThresholdSummary,
    calibration_frontier,
    threshold_summary,
)


class SourceFold(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    held_source_id: str
    training_source_ids: tuple[str, ...]
    training_case_ids: tuple[str, ...]
    held_case_ids: tuple[str, ...]
    policy: ThresholdSummary
    held_summary: ThresholdSummary


class SourceHoldoutResult(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    folds: list[SourceFold]
    correct: int
    accepted_labeled: int
    known_total: int
    excluded_accepted: int
    observed_precision: float | None
    known_correct_fill: float | None
    role: Literal["calibration_source_holdout"] = "calibration_source_holdout"
    independent_evaluation: Literal[False] = False
    service_approved: Literal[False] = False


def source_holdout(
    observations: Sequence[CalibrationObservation],
    direction: ScoreDirection,
    target_precision: float = 0.95,
) -> SourceHoldoutResult:
    threshold_summary(observations, direction, None)
    calibration_frontier([], direction, target_precision)
    sources = sorted({row.source_id for row in observations})
    folds = []
    for source in sources:
        training = [row for row in observations if row.source_id != source]
        held = [row for row in observations if row.source_id == source]
        policy = calibration_frontier(training, direction, target_precision).selected
        folds.append(
            SourceFold(
                held_source_id=source,
                training_source_ids=tuple(name for name in sources if name != source),
                training_case_ids=tuple(sorted(row.case_id for row in training)),
                held_case_ids=tuple(sorted(row.case_id for row in held)),
                policy=policy,
                held_summary=threshold_summary(held, direction, policy.threshold),
            )
        )
    correct = sum(fold.held_summary.correct for fold in folds)
    accepted = sum(fold.held_summary.accepted_labeled for fold in folds)
    known = sum(fold.held_summary.known_total for fold in folds)
    return SourceHoldoutResult(
        folds=folds,
        correct=correct,
        accepted_labeled=accepted,
        known_total=known,
        excluded_accepted=sum(fold.held_summary.excluded_accepted for fold in folds),
        observed_precision=correct / accepted if accepted else None,
        known_correct_fill=correct / known if known else None,
    )
