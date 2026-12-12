"""Synthetic cases test eligibility; they are never a new scientific evaluation dataset."""

import math

import pytest

from setlister.pipeline.precision_validation import (
    AcceptedCase,
    CaseLabel,
    EvidenceRole,
    GateBlocker,
    PrecisionEvidence,
    evaluate_precision,
    exact_binomial_tail,
)

pytestmark = pytest.mark.unit


@pytest.mark.parametrize(
    ("correct", "total", "precision", "valid"),
    [
        (0, 0, 0.95, True),
        (0, 8, 0.95, True),
        (3, 8, 0.5, True),
        (7, 8, 0.95, True),
        (58, 58, 0.95, True),
        (59, 59, 0.95, True),
        (99, 100, 0.95, True),
        (-1, 8, 0.95, False),
        (9, 8, 0.95, False),
        (0, -1, 0.95, False),
        (True, 8, 0.95, False),
        (1.0, 8, 0.95, False),
        (1, True, 0.95, False),
        (1, 8, 0, False),
        (1, 8, 1, False),
        (1, 8, float("nan"), False),
        (1, 8, float("inf"), False),
    ],
)
def test_exact_binomial_tail_matches_direct_probabilities(
    correct: int, total: int, precision: float, valid: bool
) -> None:
    if not valid:
        with pytest.raises(ValueError):
            exact_binomial_tail(correct, total, precision)
        return
    direct = math.fsum(
        math.comb(total, i) * precision**i * (1 - precision) ** (total - i) for i in range(correct, total + 1)
    )
    assert exact_binomial_tail(correct, total, precision) == pytest.approx(direct, abs=1e-12)


def prospective(count: int = 59, **changes: object) -> PrecisionEvidence:
    values: dict[str, object] = {
        "cases": tuple(
            AcceptedCase(
                case_id=f"case-{i}",
                source_id=f"video-{i}",
                predicted_song_id="truth",
                expected_song_id="truth",
                label=CaseLabel.KNOWN,
            )
            for i in range(count)
        ),
        "reference_song_ids": ("truth", "wrong"),
        "role": EvidenceRole.TEST,
        "consumed": False,
        "labels_blind_and_sealed": True,
        "policy_locked_before_test": True,
        "probability_sampled": True,
        "independence_attested": True,
        "fixed_sample_size": True,
        "provenance_verified": True,
    }
    values.update(changes)
    return PrecisionEvidence(**values)


@pytest.mark.parametrize(
    "scenario",
    [
        "valid59",
        "valid99of100",
        "only58",
        "point95of100",
        "no_samples",
        "unresolved_with_good_statistics",
        "all_unresolved",
        "outside_and_non_singing",
        "post_test",
        "development",
        "calibration",
        "consumed",
        "development_overlap",
        "calibration_overlap",
        "repeated_source",
        "bad_prediction_id",
        "bad_expected_id",
        "empty_catalog",
        "duplicate_case",
        "duplicate_catalog",
        "known_without_expected",
        "outside_with_expected",
        "flag:labels_blind_and_sealed",
        "flag:policy_locked_before_test",
        "flag:probability_sampled",
        "flag:independence_attested",
        "flag:fixed_sample_size",
        "flag:provenance_verified",
        "invalid_confidence",
        "invalid_target",
        "safe_defaults",
    ],
)
def test_precision_gate_requires_prospective_independent_evidence(scenario: str) -> None:
    evidence = prospective()
    expected_blocker: GateBlocker | None = None
    if scenario in ("known_without_expected", "outside_with_expected", "duplicate_case", "duplicate_catalog"):
        with pytest.raises(ValueError):
            if scenario == "known_without_expected":
                AcceptedCase(case_id="x", source_id="v", predicted_song_id="truth", label=CaseLabel.KNOWN)
            elif scenario == "outside_with_expected":
                AcceptedCase(
                    case_id="x",
                    source_id="v",
                    predicted_song_id="truth",
                    label=CaseLabel.OUTSIDE,
                    expected_song_id="truth",
                )
            elif scenario == "duplicate_case":
                prospective(cases=(evidence.cases[0], evidence.cases[0]))
            else:
                prospective(reference_song_ids=("truth", "truth"))
        return
    if scenario == "invalid_confidence":
        with pytest.raises(ValueError):
            evaluate_precision(evidence, confidence_level=1)
        return
    if scenario == "invalid_target":
        with pytest.raises(ValueError):
            evaluate_precision(evidence, target_precision=float("nan"))
        return
    if scenario == "valid99of100" or scenario == "point95of100":
        evidence = prospective(100)
        wrong = 1 if scenario == "valid99of100" else 5
        cases = tuple(
            AcceptedCase(
                case_id=c.case_id,
                source_id=c.source_id,
                predicted_song_id="wrong" if i < wrong else "truth",
                expected_song_id="truth",
                label=CaseLabel.KNOWN,
            )
            for i, c in enumerate(evidence.cases)
        )
        evidence = prospective(cases=cases)
    elif scenario == "only58":
        evidence = prospective(58)
    elif scenario == "no_samples":
        evidence = prospective(0)
        expected_blocker = GateBlocker.NO_SAMPLES
    elif scenario in ("unresolved_with_good_statistics", "all_unresolved"):
        base = prospective(100 if scenario == "unresolved_with_good_statistics" else 1)
        first = base.cases[0]
        missing = AcceptedCase(
            case_id=first.case_id,
            source_id=first.source_id,
            predicted_song_id="truth",
            label=CaseLabel.UNRESOLVED,
        )
        evidence = prospective(cases=(missing, *base.cases[1:]))
        expected_blocker = GateBlocker.UNRESOLVED_LABELS
    elif scenario == "outside_and_non_singing":
        evidence = prospective(
            cases=tuple(
                AcceptedCase(case_id=str(i), source_id=str(i), predicted_song_id="truth", label=label)
                for i, label in enumerate((CaseLabel.OUTSIDE, CaseLabel.NON_SINGING))
            )
        )
    elif scenario in ("post_test", "development", "calibration"):
        evidence = prospective(role=EvidenceRole(scenario))
        expected_blocker = GateBlocker.WRONG_ROLE
    elif scenario == "consumed":
        evidence = prospective(consumed=True)
        expected_blocker = GateBlocker.CONSUMED_TEST
    elif scenario in ("development_overlap", "calibration_overlap"):
        field = "development_source_ids" if scenario.startswith("development") else "calibration_source_ids"
        evidence = prospective(**{field: ("video-0",)})
        expected_blocker = GateBlocker.SOURCE_OVERLAP
    elif scenario == "repeated_source":
        case = evidence.cases[1]
        repeated = AcceptedCase(
            case_id=case.case_id,
            source_id="video-0",
            predicted_song_id="truth",
            expected_song_id="truth",
            label=CaseLabel.KNOWN,
        )
        evidence = prospective(cases=(evidence.cases[0], repeated, *evidence.cases[2:]))
        expected_blocker = GateBlocker.REPEATED_SOURCE_SAMPLES
    elif scenario in ("bad_prediction_id", "bad_expected_id"):
        case = AcceptedCase(
            case_id="x",
            source_id="v",
            label=CaseLabel.KNOWN,
            predicted_song_id="absent" if scenario == "bad_prediction_id" else "truth",
            expected_song_id="absent" if scenario == "bad_expected_id" else "truth",
        )
        evidence = prospective(cases=(case,))
        expected_blocker = GateBlocker.INVALID_CATALOG_ID
    elif scenario == "empty_catalog":
        evidence = prospective(reference_song_ids=())
        expected_blocker = GateBlocker.INVALID_CATALOG_ID
    elif scenario.startswith("flag:"):
        evidence = prospective(**{scenario.split(":")[1]: False})
    elif scenario == "safe_defaults":
        evidence = PrecisionEvidence(cases=evidence.cases, reference_song_ids=("truth",))
    result = evaluate_precision(evidence)
    assert result.target_precision == 0.95 and result.confidence_level == 0.95
    assert result.service_approved is False
    assert result.correct + result.incorrect + result.unresolved == result.sample_size
    assert result.precision_gate_passed is (scenario in ("valid59", "valid99of100"))
    if expected_blocker is not None:
        assert expected_blocker in result.blockers
    if scenario == "unresolved_with_good_statistics":
        assert result.statistical_target_met is True and result.observed_precision == 1
        assert result.conservative_precision == 0.99
    if scenario == "outside_and_non_singing":
        assert result.correct == 0 and result.incorrect == 2
    if scenario in ("no_samples", "all_unresolved"):
        assert result.observed_precision is None
    if scenario == "no_samples":
        assert result.p_value_at_target is None and result.conservative_precision is None
    if scenario == "safe_defaults":
        assert (
            GateBlocker.CONSUMED_TEST in result.blockers
            and GateBlocker.PROVENANCE_UNVERIFIED in result.blockers
        )
