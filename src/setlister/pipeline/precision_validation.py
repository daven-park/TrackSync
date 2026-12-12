"""Conditional precision checks cannot turn retrospective declarations into independent evidence."""

import math
from enum import StrEnum
from typing import Literal, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator


class CaseLabel(StrEnum):
    KNOWN = "known"
    OUTSIDE = "outside"
    NON_SINGING = "non_singing"
    UNRESOLVED = "unresolved"


class EvidenceRole(StrEnum):
    DEVELOPMENT = "development"
    CALIBRATION = "calibration"
    TEST = "test"
    POST_TEST = "post_test"


class GateBlocker(StrEnum):
    WRONG_ROLE = "wrong_role"
    CONSUMED_TEST = "consumed_test"
    SOURCE_OVERLAP = "source_overlap"
    REPEATED_SOURCE_SAMPLES = "repeated_source_samples"
    NO_SAMPLES = "no_samples"
    UNRESOLVED_LABELS = "unresolved_labels"
    INVALID_CATALOG_ID = "invalid_catalog_id"
    LABELS_NOT_BLIND_SEALED = "labels_not_blind_sealed"
    POLICY_NOT_LOCKED = "policy_not_locked"
    NOT_PROBABILITY_SAMPLE = "not_probability_sample"
    INDEPENDENCE_UNCONFIRMED = "independence_unconfirmed"
    NOT_FIXED_SAMPLE = "not_fixed_sample"
    PROVENANCE_UNVERIFIED = "provenance_unverified"
    STATISTICAL_TARGET_NOT_MET = "statistical_target_not_met"


class AcceptedCase(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", strict=True, str_strip_whitespace=True)

    case_id: str = Field(min_length=1)
    source_id: str = Field(min_length=1)
    predicted_song_id: str = Field(min_length=1)
    label: CaseLabel = CaseLabel.UNRESOLVED
    expected_song_id: str | None = Field(default=None, min_length=1)

    @model_validator(mode="after")
    def validate_expected(self) -> Self:
        if self.label == CaseLabel.KNOWN:
            if self.expected_song_id is None:
                raise ValueError("known case requires an expected song ID")
        elif self.expected_song_id is not None:
            raise ValueError("only a known case can carry an expected song ID")
        return self


class PrecisionEvidence(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)

    cases: tuple[AcceptedCase, ...] = ()
    reference_song_ids: tuple[str, ...] = ()
    role: EvidenceRole = EvidenceRole.DEVELOPMENT
    development_source_ids: tuple[str, ...] = ()
    calibration_source_ids: tuple[str, ...] = ()
    consumed: bool = True
    labels_blind_and_sealed: bool = False
    policy_locked_before_test: bool = False
    probability_sampled: bool = False
    independence_attested: bool = False
    fixed_sample_size: bool = False
    provenance_verified: bool = False

    @model_validator(mode="after")
    def validate_unique(self) -> Self:
        case_ids = [case.case_id for case in self.cases]
        if len(case_ids) != len(set(case_ids)):
            raise ValueError("case IDs must be unique")
        if len(self.reference_song_ids) != len(set(self.reference_song_ids)):
            raise ValueError("reference song IDs must be unique")
        return self


class PrecisionGateResult(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    target_precision: float
    confidence_level: float
    sample_size: int
    correct: int
    incorrect: int
    unresolved: int
    observed_precision: float | None
    conservative_precision: float | None
    p_value_at_target: float | None
    statistical_target_met: bool
    blockers: tuple[GateBlocker, ...]
    precision_gate_passed: bool
    service_approved: Literal[False] = False


def _probability(value: float) -> None:
    if (
        not isinstance(value, (float, int))
        or isinstance(value, bool)
        or not math.isfinite(value)
        or not 0 < value < 1
    ):
        raise ValueError("probability must be finite and strictly between zero and one")


def exact_binomial_tail(correct: int, total: int, precision: float) -> float:
    """P[X >= correct] under Binomial(total, precision), for a fixed-sample one-sided check."""
    if type(correct) is not int or type(total) is not int or not 0 <= correct <= total:
        raise ValueError("correct and total must be nonnegative integer counts with correct <= total")
    _probability(precision)
    if correct == 0:
        return 1.0
    if correct == total:
        return precision**total
    log_p, log_q = math.log(precision), math.log1p(-precision)
    log_term = (
        math.lgamma(total + 1)
        - math.lgamma(correct + 1)
        - math.lgamma(total - correct + 1)
        + correct * log_p
        + (total - correct) * log_q
    )
    terms: list[float] = []
    for count in range(correct, total + 1):
        terms.append(math.exp(log_term))
        if count < total:
            log_term += math.log(total - count) - math.log(count + 1) + log_p - log_q
    return min(1.0, max(0.0, math.fsum(terms)))


def evaluate_precision(
    evidence: PrecisionEvidence, target_precision: float = 0.95, confidence_level: float = 0.95
) -> PrecisionGateResult:
    """Validate declared prerequisites; this does not prove listening, independence, or service readiness."""
    _probability(target_precision)
    _probability(confidence_level)
    total = len(evidence.cases)
    correct = sum(
        case.label == CaseLabel.KNOWN and case.predicted_song_id == case.expected_song_id
        for case in evidence.cases
    )
    unresolved = sum(case.label == CaseLabel.UNRESOLVED for case in evidence.cases)
    incorrect = total - correct - unresolved
    p_value = exact_binomial_tail(correct, total, target_precision) if total else None
    statistical_target_met = p_value is not None and p_value <= 1 - confidence_level
    sources = {case.source_id for case in evidence.cases}
    seen = set(evidence.development_source_ids) | set(evidence.calibration_source_ids)
    catalog = set(evidence.reference_song_ids)
    invalid_catalog = not catalog or any(
        case.predicted_song_id not in catalog
        or (case.expected_song_id is not None and case.expected_song_id not in catalog)
        for case in evidence.cases
    )
    checks = (
        (evidence.role == EvidenceRole.TEST, GateBlocker.WRONG_ROLE),
        (not evidence.consumed, GateBlocker.CONSUMED_TEST),
        (not sources.intersection(seen), GateBlocker.SOURCE_OVERLAP),
        (len(sources) == total, GateBlocker.REPEATED_SOURCE_SAMPLES),
        (total > 0, GateBlocker.NO_SAMPLES),
        (unresolved == 0, GateBlocker.UNRESOLVED_LABELS),
        (not invalid_catalog, GateBlocker.INVALID_CATALOG_ID),
        (evidence.labels_blind_and_sealed, GateBlocker.LABELS_NOT_BLIND_SEALED),
        (evidence.policy_locked_before_test, GateBlocker.POLICY_NOT_LOCKED),
        (evidence.probability_sampled, GateBlocker.NOT_PROBABILITY_SAMPLE),
        (evidence.independence_attested, GateBlocker.INDEPENDENCE_UNCONFIRMED),
        (evidence.fixed_sample_size, GateBlocker.NOT_FIXED_SAMPLE),
        (evidence.provenance_verified, GateBlocker.PROVENANCE_UNVERIFIED),
        (statistical_target_met, GateBlocker.STATISTICAL_TARGET_NOT_MET),
    )
    blockers = tuple(reason for passed, reason in checks if not passed)
    return PrecisionGateResult(
        target_precision=target_precision,
        confidence_level=confidence_level,
        sample_size=total,
        correct=correct,
        incorrect=incorrect,
        unresolved=unresolved,
        observed_precision=correct / (correct + incorrect) if correct + incorrect else None,
        conservative_precision=correct / total if total else None,
        p_value_at_target=p_value,
        statistical_target_met=statistical_target_met,
        blockers=blockers,
        precision_gate_passed=not blockers,
    )
