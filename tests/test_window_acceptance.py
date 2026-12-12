"""Local evidence must agree in time before it can support a song suggestion."""

import pytest
from pydantic import ValidationError

from setlister.pipeline.window_acceptance import WindowPolicy, WindowVote, decide_window, supported_spans

pytestmark = pytest.mark.unit


@pytest.mark.parametrize(
    ("score", "second", "secondary", "reasons"),
    [
        (0.8, 0.7, "song", []),
        (0.6362808346748352, 0.5862808346748352, "song", []),
        (0.6, 0.59, None, ["below_threshold", "small_margin", "secondary_unavailable"]),
        (0.8, 0.79, "other", ["small_margin", "model_disagreement"]),
        (0.8, 0.7, None, ["secondary_unavailable"]),
    ],
)
def test_local_acceptance(score: float, second: float, secondary: str | None, reasons: list[str]) -> None:
    vote = WindowVote(
        start=0, end=20, song_id="song", score=score, second_score=second, secondary_id=secondary
    )
    result = decide_window(vote, WindowPolicy())
    assert result.accepted == (not reasons)
    assert result.reasons == reasons


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("start", -1),
        ("start", 30),
        ("end", 0),
        ("score", float("nan")),
        ("second_score", 0.9),
        ("song_id", ""),
    ],
)
def test_invalid_vote_or_policy(field: str, value: str | float) -> None:
    values: dict[str, str | float | None] = {
        "start": 0,
        "end": 20,
        "song_id": "song",
        "score": 0.8,
        "second_score": 0.7,
        "secondary_id": "song",
    }
    values[field] = value
    with pytest.raises(ValidationError):
        WindowVote.model_validate(values)
    for policy in ({"threshold": float("inf")}, {"margin": -1}, {"hop": 0}, {"min_windows": 1}):
        with pytest.raises(ValidationError):
            WindowPolicy.model_validate(policy)


@pytest.mark.parametrize(
    ("events", "expected"),
    [
        ([], []),
        ([(0, "a", True)], []),
        ([(0, "a", True), (10, "a", True)], [(0, 30, "a", 2)]),
        ([(0, "a", True), (10, "a", False), (20, "a", True)], []),
        ([(0, "a", True), (10, "b", True), (20, "b", True)], [(10, 40, "b", 2)]),
        ([(0, "a", True), (11, "a", True), (21, "a", True)], [(11, 41, "a", 2)]),
        ([(0, "a", False), (10, "a", True), (20, "a", True)], [(10, 40, "a", 2)]),
        ([(0, "a", True), (10, "a", True), (20, "a", False)], [(0, 30, "a", 2)]),
    ],
)
def test_supported_spans(
    events: list[tuple[float, str, bool]], expected: list[tuple[float, float, str, int]]
) -> None:
    votes = [
        WindowVote(
            start=start,
            end=start + 20,
            song_id=song,
            score=0.8,
            second_score=0.7,
            secondary_id=song if accepted else None,
        )
        for start, song, accepted in events
    ]
    spans = supported_spans(votes, WindowPolicy())
    assert [(s.start, s.end, s.song_id, s.window_count) for s in spans] == expected
    assert all(s.min_score == 0.8 for s in spans)
    # Even an allowed hop cannot bridge audio that has no supporting window.
    short = [v.model_copy(update={"end": v.start + 5}) for v in votes]
    assert supported_spans(short, WindowPolicy()) == []


@pytest.mark.parametrize("starts", [[0, 0], [10, 0]])
def test_unsorted_windows_are_rejected(starts: list[float]) -> None:
    votes = [
        WindowVote(start=s, end=s + 20, song_id="a", score=0.8, second_score=0.7, secondary_id="a")
        for s in starts
    ]
    with pytest.raises(ValueError, match="strictly increasing"):
        supported_spans(votes, WindowPolicy())
