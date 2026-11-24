"""Grouped calibration reuse exposes instability without claiming independent evidence."""

import pytest

from setlister.pipeline.calibration_audit import source_holdout
from setlister.pipeline.calibration_policy import CalibrationObservation, ScoreDirection
from setlister.pipeline.precision_validation import CaseLabel

pytestmark = pytest.mark.unit


def row(
    case_id: str, source: str, score: float, label: CaseLabel = CaseLabel.KNOWN, expected: str = "song"
) -> CalibrationObservation:
    return CalibrationObservation(
        case_id=case_id,
        source_id=source,
        score=score,
        predicted_song_id="song",
        label=label,
        expected_song_id=expected if label == CaseLabel.KNOWN else None,
    )


@pytest.mark.parametrize("direction", list(ScoreDirection))
def test_source_holdout_keeps_complete_sources_out(direction: ScoreDirection) -> None:
    def score(value: float) -> float:
        return value if direction == ScoreDirection.HIGHER else 1 - value

    rows = [
        row("a", "A", score(0.9)),
        row("a_out", "A", score(0.3), CaseLabel.OUTSIDE),
        row("b", "B", score(0.8)),
        row("b_talk", "B", score(0.4), CaseLabel.NON_SINGING),
        row("c", "C", score(0.7)),
        row("c_wrong", "C", score(0.2), expected="other"),
        row("c_unsure", "C", score(0.95), CaseLabel.UNRESOLVED),
    ]
    before = [r.model_dump() for r in rows]
    result = source_holdout(rows, direction)
    assert [fold.held_source_id for fold in result.folds] == ["A", "B", "C"]
    for fold in result.folds:
        assert fold.held_source_id not in fold.training_source_ids
        assert not set(fold.training_case_ids) & set(fold.held_case_ids)
        assert set(fold.training_case_ids) == {r.case_id for r in rows if r.source_id != fold.held_source_id}
        assert set(fold.held_case_ids) == {r.case_id for r in rows if r.source_id == fold.held_source_id}
        assert fold.held_summary.threshold == fold.policy.threshold
    assert result.correct == result.accepted_labeled == 2 and result.known_total == 4
    assert (
        result.observed_precision == 1 and result.known_correct_fill == 0.5 and result.excluded_accepted == 1
    )
    assert (
        result.role == "calibration_source_holdout"
        and not result.independent_evaluation
        and not result.service_approved
    )
    assert [r.model_dump() for r in rows] == before


@pytest.mark.parametrize(
    "scenario", ["empty", "single", "outside", "unresolved", "held_wrong", "duplicate", "invalid_target"]
)
def test_source_holdout_handles_empty_or_invalid_evidence(scenario: str) -> None:
    if scenario == "duplicate":
        with pytest.raises(ValueError, match="unique"):
            source_holdout([row("same", "A", 0.9), row("same", "B", 0.8)], ScoreDirection.HIGHER)
        return
    if scenario == "invalid_target":
        with pytest.raises(ValueError, match="target"):
            source_holdout([], ScoreDirection.HIGHER, 0.0)
        return
    data = {
        "empty": [],
        "single": [row("a", "A", 0.9)],
        "outside": [row("a", "A", 0.9, CaseLabel.OUTSIDE)],
        "unresolved": [row("a", "A", 0.9, CaseLabel.UNRESOLVED), row("b", "B", 0.8, CaseLabel.UNRESOLVED)],
        "held_wrong": [row("a", "A", 0.5), row("b", "B", 0.9, expected="other")],
    }[scenario]
    result = source_holdout(data, ScoreDirection.HIGHER)
    assert result.accepted_labeled == (1 if scenario == "held_wrong" else 0)
    assert result.observed_precision == (0.0 if scenario == "held_wrong" else None)
    assert result.known_correct_fill == (0.0 if scenario in ("single", "held_wrong") else None)
    assert not result.service_approved
