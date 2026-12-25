import pytest
from segment_facts_fixtures import CHUNKS, f1_spans

from setlister.pipeline import segment_audit
from setlister.segmentation.coverage import segment_coverage

pytestmark = pytest.mark.unit


@pytest.mark.parametrize(
    ("case", "expected", "seconds"),
    [
        ("P1", ((4.0, 7.8),), 3.8),
        ("P2", ((22.0, 25.4),), 3.4),
        ("P3", ((4.0, 8.0),), 4.0),
        ("P4", ((0.0, 5.0),), 5.0),
        ("P5", (), 0.0),
        ("P6", (), 0.0),
        ("P7", ((4.0, 5.5), (7.2, 9.0)), 3.3),
        ("P8", ((0.0, 4.5), (4.6, 5.0)), 4.9),
        ("P9", (), 0.0),
        ("E1", ((2.0, 4.0),), 2.0),
        ("E6", (), 0.0),
        ("split", ((1.0, 2.0), (8.0, 10.0)), 3.0),
    ],
)
def test_failed_only_intervals_match_the_hand_table(
    case: str, expected: tuple[tuple[float, float], ...], seconds: float
) -> None:
    coverage = segment_coverage((), 10.0) if case == "E1" else segment_coverage(f1_spans(), 25.4)
    result = segment_audit.failed_only_intervals(CHUNKS[case], coverage.duration_seconds)
    assert result is not None
    assert len(result) == len(expected)
    previous_end = 0.0
    for (start, end), bounds in zip(result, expected, strict=True):
        assert previous_end <= start < end
        assert (start, end) == pytest.approx(bounds, abs=1e-9, rel=0)
        previous_end = end
    assert segment_audit.failed_only_seconds(result) == pytest.approx(seconds, abs=1e-9, rel=0)
    if not expected:
        assert result == ()
        assert segment_audit.failed_only_seconds(result) == 0.0


@pytest.mark.parametrize(
    ("case", "duration"),
    [
        ("E2", 25.4),
        ("E3-end", 25.4),
        ("E3-start", 25.4),
        pytest.param("P5", None, id="E4"),
        pytest.param("P5", 0.0, id="E5-zero"),
        pytest.param("P5", -1.0, id="E5-negative"),
        pytest.param("P5", float("nan"), id="E5-nan"),
        pytest.param("P5", float("inf"), id="E5-inf"),
    ],
)
def test_failed_only_intervals_are_missing_without_chunks_bounds_or_duration(
    case: str, duration: float | None
) -> None:
    verified = segment_coverage(f1_spans(), duration).duration_seconds
    assert segment_audit.failed_only_intervals(CHUNKS[case], verified) is None


def test_window_coverages_reuse_segment_coverage_per_window() -> None:
    spans = f1_spans()
    results = segment_audit.window_coverages(spans, ((4.0, 7.8), (22.0, 25.4)))
    assert len(results) == 2
    for result, expected in zip(results, ((3.8, 2.5, 1.3), (3.4, 3.4, 0.0)), strict=True):
        assert (
            result.duration_seconds,
            result.covered_seconds,
            result.unclassified_seconds,
        ) == pytest.approx(expected, abs=1e-9, rel=0)
    first = [
        spans[0].model_copy(update={"start": 0.0, "end": 1.0}),
        spans[6].model_copy(update={"start": 2.0, "end": 3.0}),
        spans[7].model_copy(update={"start": 2.5, "end": 3.5}),
    ]
    second = [spans[1].model_copy(update={"start": 0.0, "end": 25.4 - 22.0})]
    assert results[0] == segment_coverage(first, 7.8 - 4.0)
    assert results[1] == segment_coverage(second, 25.4 - 22.0)
    assert segment_audit.window_coverages(spans, ()) == ()
