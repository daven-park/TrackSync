"""A fitted calibration frontier cannot become an independent precision claim."""

import pytest

from setlister.pipeline.calibration_policy import (
    CalibrationObservation,
    ScoreDirection,
    calibration_frontier,
    threshold_summary,
)
from setlister.pipeline.precision_validation import CaseLabel

pytestmark = pytest.mark.unit


def observation(
    case_id: str,
    score: float,
    label: CaseLabel = CaseLabel.KNOWN,
    expected: str = "a",
) -> CalibrationObservation:
    return CalibrationObservation(
        case_id=case_id,
        source_id="video",
        predicted_song_id="a",
        expected_song_id=expected if label == CaseLabel.KNOWN else None,
        label=label,
        score=score,
    )


@pytest.mark.parametrize("direction", list(ScoreDirection))
@pytest.mark.parametrize("target", [0.95, 0.6, 0.3])
def test_frontier_preserves_errors_and_ties(direction: ScoreDirection, target: float) -> None:
    def score(value: float) -> float:
        return value if direction == ScoreDirection.HIGHER else 1 - value

    rows = [
        observation("best", score(0.99)),
        observation("tie_correct", score(0.9)),
        observation("tie_wrong", score(0.9), expected="b"),
        observation("second", score(0.8)),
        observation("outside", score(0.7), CaseLabel.OUTSIDE),
        observation("talk", score(0.6), CaseLabel.NON_SINGING),
        observation("uncertain", score(0.95), CaseLabel.UNRESOLVED),
    ]
    before = [row.model_dump() for row in rows]
    result = calibration_frontier(rows, direction, target)
    assert result.role == "calibration" and not result.independent_evaluation and not result.service_approved
    assert result.target_precision == target and len(result.points) == 6
    assert all(point.threshold != score(0.95) for point in result.points)
    chosen = result.selected
    assert chosen.threshold == score(0.99 if target == 0.95 else 0.8)
    assert chosen.correct == (1 if target == 0.95 else 3)
    assert chosen.known_total == 4
    assert chosen.wrong_known == (0 if target == 0.95 else 1)
    assert chosen.excluded_accepted == (0 if target == 0.95 else 1)
    assert chosen.observed_precision == (1 if target == 0.95 else 3 / 4)
    assert chosen.known_correct_fill == chosen.correct / 4
    tied = next(point for point in result.points if point.threshold == score(0.9))
    assert tied.correct == 2 and tied.wrong_known == 1 and tied.accepted_labeled == 3
    all_rows = threshold_summary(rows, direction, score(0.6))
    assert all_rows.correct == 3 and all_rows.wrong_known == 1
    assert all_rows.outside_accepts == all_rows.non_singing_accepts == all_rows.excluded_accepted == 1
    assert all_rows.accepted_labeled == 6 and all_rows.observed_precision == 0.5
    assert result.points[0].threshold is None and result.points[0].observed_precision is None
    assert [row.model_dump() for row in rows] == before


@pytest.mark.parametrize(
    "scenario",
    [
        "empty",
        "outside",
        "talk",
        "unresolved",
        "wrong",
        "correct",
        "duplicate",
        "score_nan",
        "threshold_inf",
        "target_zero",
        "target_one",
        "target_nan",
        "target_inf",
        "target_bool",
    ],
)
def test_frontier_handles_missing_evidence_and_validation(scenario: str) -> None:
    direction = ScoreDirection.HIGHER
    if scenario == "duplicate":
        with pytest.raises(ValueError, match="unique"):
            calibration_frontier([observation("same", 0.1), observation("same", 0.2)], direction)
        return
    if scenario == "score_nan":
        with pytest.raises(ValueError):
            observation("a", float("nan"))
        return
    if scenario == "threshold_inf":
        with pytest.raises(ValueError, match="finite"):
            threshold_summary([], direction, float("inf"))
        return
    if scenario.startswith("target_"):
        value = {
            "target_zero": 0.0,
            "target_one": 1.0,
            "target_nan": float("nan"),
            "target_inf": float("inf"),
            "target_bool": True,
        }[scenario]
        with pytest.raises(ValueError, match="target"):
            calibration_frontier([], direction, value)
        return
    choices = {
        "empty": [],
        "outside": [observation("a", 0.5, CaseLabel.OUTSIDE)],
        "talk": [observation("a", 0.5, CaseLabel.NON_SINGING)],
        "unresolved": [observation("a", 0.5, CaseLabel.UNRESOLVED)],
        "wrong": [observation("a", 0.5, expected="other")],
        "correct": [observation("a", 0.5)],
    }
    result = calibration_frontier(choices[scenario], direction)
    assert result.selected.threshold == (0.5 if scenario == "correct" else None)
    assert result.selected.observed_precision == (1.0 if scenario == "correct" else None)
    assert result.selected.known_correct_fill == (
        1.0 if scenario == "correct" else 0.0 if scenario == "wrong" else None
    )
    assert not result.service_approved
