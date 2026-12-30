from __future__ import annotations

import numpy as np
import pytest

from setlister.catalog.resolve import ResolvedSong
from setlister.recognition.verify import (
    Verdict,
    best_score,
    judge,
    pick_replacement,
    span_for,
    window_starts,
)

pytestmark = pytest.mark.unit


@pytest.mark.parametrize(
    ("seconds", "next_seconds", "expected"),
    [
        (100.0, 500.0, (85.0, 300.0)),
        (100.0, 200.0, (85.0, 115.0)),
        (10.0, 200.0, (0.0, 200.0)),
        (100.0, None, (85.0, 300.0)),
    ],
)
def test_span_for_starts_15s_early_and_caps_at_300s(
    seconds: float, next_seconds: float | None, expected: tuple[float, float]
) -> None:
    assert span_for(seconds, next_seconds) == expected


@pytest.mark.parametrize(
    ("length", "expected"),
    [
        (45.0, [(0.0, 20.0), (10.0, 30.0), (20.0, 40.0)]),
        (12.0, [(0.0, 12.0)]),
        (20.0, [(0.0, 20.0)]),
        (0.0, [(0.0, 0.0)]),
        (30.0, [(0.0, 20.0), (10.0, 30.0)]),
    ],
)
def test_window_starts_step_10s(length: float, expected: list[tuple[float, float]]) -> None:
    assert window_starts(length) == expected


def test_best_score_is_the_max_normalized_cosine() -> None:
    queries = np.array([[3, 0], [0, 4]], dtype=np.float32)
    references = np.array([[3, 4], [-4, 3]], dtype=np.float32)
    assert best_score(queries, references) == pytest.approx(0.8)


@pytest.mark.parametrize(
    ("scores", "expected"),
    [
        ([0.95], Verdict.VERIFIED),
        ([0.6, 0.3], Verdict.UNCLEAR),
        ([0.4, 0.1], Verdict.WRONG),
        ([], Verdict.SKIPPED),
        ([0.70], Verdict.VERIFIED),
        ([0.50], Verdict.UNCLEAR),
        ([0.3, 0.95], Verdict.VERIFIED),
    ],
)
def test_judge_thresholds(scores: list[float], expected: Verdict) -> None:
    assert judge(scores) is expected


@pytest.mark.parametrize(
    ("scores", "chosen"),
    [([0.85, 0.79], 0), ([0.79], None), ([0.79, 0.85], 1), ([0.80], 0), ([0.85, 0.85], 0), ([], None)],
)
def test_pick_replacement_needs_080(scores: list[float], chosen: int | None) -> None:
    songs = [ResolvedSong(f"it{i}", "곡", "가수", i, 180.0, "fixture", "audio") for i in range(len(scores))]
    scored = list(zip(songs, scores, strict=True))
    result = pick_replacement(scored)
    if chosen is None:
        assert result is None
    else:
        assert result == scored[chosen]
        assert result[0] is songs[chosen]
