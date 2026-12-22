import pytest

from setlister.db.models import SegmentLabel
from setlister.segmentation.coverage import (
    LabelSeconds,
    SegmentCoverage,
    compare_shares,
    loudness_alignment,
    score_histogram,
    second_labels,
    segment_coverage,
    span_statistics,
)
from setlister.segmentation.spans import SegmentSpan

pytestmark = pytest.mark.unit

SINGING = SegmentLabel.SINGING
HUMMING = SegmentLabel.HUMMING
BGM = SegmentLabel.BGM
TALK = SegmentLabel.TALK


def _span(label: SegmentLabel, start: float, end: float) -> SegmentSpan:
    return SegmentSpan(start=start, end=end, label=label, confidence=None, model="test@0")


_F1 = (
    [
        _span(SINGING, 0, 5),
        _span(SINGING, 8, 30),
        _span(TALK, 10, 15),
        _span(BGM, 12, 14),
        _span(TALK, 14, 16),
        _span(HUMMING, 26, 27),
        _span(BGM, 6, 7),
        _span(TALK, 6.5, 7.5),
    ],
    25.4,
)
_E1 = ([_span(SINGING, 0, 5), _span(TALK, 5, 10)], 10.0)
_E2 = ([_span(SINGING, 0, 4), _span(SINGING, 1, 5), _span(SINGING, 2, 6)], 10.0)
_E3 = ([_span(SINGING, 0, 1), _span(TALK, 0, 1), _span(BGM, 0, 1)], 1.0)
_E4 = ([_span(TALK, 12, 15)], 10.0)
_E5: tuple[list[SegmentSpan], float] = ([], 10.0)


def _totals(coverage: SegmentCoverage) -> tuple[float | None, ...]:
    return (
        coverage.raw_seconds,
        coverage.clipped_seconds,
        coverage.out_of_range_seconds,
        coverage.covered_seconds,
        coverage.unclassified_seconds,
        coverage.multi_label_seconds,
        coverage.same_label_duplicate_seconds,
        coverage.cross_label_duplicate_seconds,
        coverage.duplicate_excess_seconds,
    )


def _label_totals(seconds: LabelSeconds) -> tuple[float | None, ...]:
    return seconds.raw, seconds.clipped, seconds.union, seconds.exclusive


def test_segment_coverage_matches_fixture_f1() -> None:
    coverage = segment_coverage(*_F1)

    assert coverage.duration_seconds == pytest.approx(25.4, abs=1e-9)
    assert _totals(coverage) == pytest.approx((39, 33.4, 5.6, 23.9, 1.5, 6.5, 1, 8.5, 9.5), abs=1e-9)
    assert _label_totals(coverage.labels[SINGING]) == pytest.approx((27, 22.4, 22.4, 22.4), abs=1e-9)
    assert _label_totals(coverage.labels[HUMMING]) == pytest.approx((1, 0, 0, 0), abs=1e-9)
    assert _label_totals(coverage.labels[BGM]) == pytest.approx((3, 3, 3, 1), abs=1e-9)
    assert _label_totals(coverage.labels[TALK]) == pytest.approx((8, 8, 7, 0.5), abs=1e-9)


@pytest.mark.parametrize(
    ("case", "expected_totals", "expected_labels"),
    [
        pytest.param(
            _E1, (10, 10, 0, 10, 0, 0, 0, 0, 0), {SINGING: (5, 5, 5, 5), TALK: (5, 5, 5, 5)}, id="E1-touching"
        ),
        pytest.param(_E2, (12, 12, 0, 6, 4, 0, 6, 0, 6), {SINGING: (12, 12, 6, 6)}, id="E2-same-label"),
        pytest.param(
            _E3,
            (3, 3, 0, 1, 0, 1, 0, 2, 2),
            {SINGING: (1, 1, 1, 1), BGM: (1, 1, 1, 0), TALK: (1, 1, 1, 0)},
            id="E3-three-labels",
        ),
        pytest.param(_E4, (3, 0, 3, 0, 10, 0, 0, 0, 0), {TALK: (3, 0, 0, 0)}, id="E4-outside"),
        pytest.param(_E5, (0, 0, 0, 0, 10, 0, 0, 0, 0), {}, id="E5-empty"),
    ],
)
def test_segment_coverage_edge_inputs(
    case: tuple[list[SegmentSpan], float],
    expected_totals: tuple[float, ...],
    expected_labels: dict[SegmentLabel, tuple[float, ...]],
) -> None:
    coverage = segment_coverage(*case)

    assert _totals(coverage) == pytest.approx(expected_totals, abs=1e-9)
    for label, seconds in coverage.labels.items():
        assert _label_totals(seconds) == pytest.approx(expected_labels.get(label, (0, 0, 0, 0)), abs=1e-9)


@pytest.mark.parametrize(
    ("spans", "duration_seconds"), [_F1, _E1, _E2, _E3, _E4, _E5], ids=["F1", "E1", "E2", "E3", "E4", "E5"]
)
def test_segment_coverage_identities_hold(spans: list[SegmentSpan], duration_seconds: float) -> None:
    coverage = segment_coverage(spans, duration_seconds)
    clipped = coverage.clipped_seconds
    outside = coverage.out_of_range_seconds
    covered = coverage.covered_seconds
    unclassified = coverage.unclassified_seconds
    shared = coverage.multi_label_seconds
    same = coverage.same_label_duplicate_seconds
    cross = coverage.cross_label_duplicate_seconds
    excess = coverage.duplicate_excess_seconds
    assert clipped is not None and outside is not None
    assert covered is not None and unclassified is not None and shared is not None
    assert same is not None and cross is not None and excess is not None
    unions = [seconds.union for seconds in coverage.labels.values()]
    exclusives = [seconds.exclusive for seconds in coverage.labels.values()]
    assert all(value is not None for value in unions + exclusives)

    assert coverage.raw_seconds == pytest.approx(clipped + outside, abs=1e-9)
    assert clipped == pytest.approx(covered + excess, abs=1e-9)
    assert sum(value for value in unions if value is not None) == pytest.approx(covered + cross, abs=1e-9)
    assert duration_seconds == pytest.approx(covered + unclassified, abs=1e-9)
    assert duration_seconds == pytest.approx(
        sum(value for value in exclusives if value is not None) + unclassified, abs=1e-9
    )
    assert excess == pytest.approx(same + cross, abs=1e-9)
    assert shared <= cross + 1e-9


def test_segment_coverage_ignores_input_order() -> None:
    spans, duration_seconds = _F1
    expected = segment_coverage(spans, duration_seconds)
    shuffled = [spans[index] for index in (4, 0, 6, 2, 7, 5, 3, 1)]

    assert segment_coverage(list(reversed(spans)), duration_seconds) == expected
    assert segment_coverage(shuffled, duration_seconds) == expected


@pytest.mark.parametrize("duration_seconds", [None, 0, -1, float("inf"), float("nan")])
def test_segment_coverage_missing_duration_keeps_raw_only(duration_seconds: float | None) -> None:
    coverage = segment_coverage(_F1[0], duration_seconds)

    assert coverage.duration_seconds is None
    assert coverage.raw_seconds == pytest.approx(39, abs=1e-9)
    assert _totals(coverage)[1:] == (None,) * 8
    for label, expected_raw in {SINGING: 27, HUMMING: 1, BGM: 3, TALK: 8}.items():
        raw, clipped, union, exclusive = _label_totals(coverage.labels[label])
        assert raw == pytest.approx(expected_raw, abs=1e-9)
        assert (clipped, union, exclusive) == (None, None, None)


def test_segment_coverage_lists_every_label() -> None:
    coverage = segment_coverage(*_E5)

    assert set(coverage.labels) == {SINGING, HUMMING, BGM, TALK}
    for seconds in coverage.labels.values():
        assert seconds.raw == pytest.approx(0.0, abs=1e-9)


def test_second_labels_aligns_with_loudness_cells() -> None:
    labels = second_labels(*_F1)

    assert labels is not None
    assert len(labels) == 26
    assert labels[4:9] == [SINGING, None, BGM, None, SINGING]
    assert labels[25] == SINGING

    # The last cell is [2, 2.25), so its midpoint is still within the talk span.
    assert second_labels([_span(TALK, 2, 2.2)], 2.25) == [None, None, TALK]


@pytest.mark.parametrize("duration_seconds", [None, 0, -1, float("inf"), float("nan")])
def test_second_labels_none_without_duration(duration_seconds: float | None) -> None:
    assert second_labels(_F1[0], duration_seconds) is None


@pytest.mark.parametrize(
    ("loudness_length", "duration_seconds", "expected"),
    [
        (26, 25.4, (26, 26, 0)),
        (27, 25.4, (26, 27, 1)),
        (None, 25.4, (26, None, None)),
        (26, None, (None, 26, None)),
    ],
)
def test_loudness_alignment_reports_length_delta(
    loudness_length: int | None,
    duration_seconds: float | None,
    expected: tuple[int | None, int | None, int | None],
) -> None:
    alignment = loudness_alignment(loudness_length, duration_seconds)

    assert (alignment.expected, alignment.actual, alignment.delta) == expected


def test_span_statistics_percentiles_and_short_spans() -> None:
    spans = [_span(SINGING, 5, 5 + length) for length in (100, 10, 40, 20, 30)]
    spans.append(_span(TALK, 0, 29.9999995))

    stats = span_statistics(spans)

    assert set(stats) == {SINGING, HUMMING, BGM, TALK}
    singing = stats[SINGING]
    assert singing.count == 5
    assert singing.short_count == 2
    assert (singing.p5_seconds, singing.p50_seconds, singing.p95_seconds) == pytest.approx(
        (12.0, 30.0, 88.0), abs=1e-9
    )

    talk = stats[TALK]
    assert talk.count == 1
    assert talk.short_count == 0
    assert (talk.p5_seconds, talk.p50_seconds, talk.p95_seconds) == pytest.approx((29.9999995,) * 3, abs=1e-9)

    for label in (HUMMING, BGM):
        empty = stats[label]
        assert empty.count == empty.short_count == 0
        assert (empty.p5_seconds, empty.p50_seconds, empty.p95_seconds) == (None, None, None)


def test_score_histogram_bins_by_decimal_edges() -> None:
    histogram = score_histogram([0.0, 0.0499, 0.05, 0.15, 0.1335, 0.95, 1.0, None])

    assert len(histogram.counts) == 20
    assert histogram.counts[:4] == [2, 1, 1, 1]
    assert histogram.counts[4:19] == [0] * 15
    assert histogram.counts[19] == 2
    assert histogram.missing == 1


def test_compare_shares_reports_legacy_and_duration_ratios() -> None:
    shares = compare_shares(segment_coverage(*_F1))

    assert shares.legacy == pytest.approx(
        {SINGING: 27 / 39, HUMMING: 1 / 39, BGM: 3 / 39, TALK: 8 / 39}, abs=1e-9
    )
    assert shares.exclusive == pytest.approx(
        {SINGING: 22.4 / 25.4, HUMMING: 0, BGM: 1 / 25.4, TALK: 0.5 / 25.4}, abs=1e-9
    )
    assert shares.union == pytest.approx(
        {SINGING: 22.4 / 25.4, HUMMING: 0, BGM: 3 / 25.4, TALK: 7 / 25.4}, abs=1e-9
    )
    assert shares.unclassified == pytest.approx(1.5 / 25.4, abs=1e-9)


def test_compare_shares_handles_missing_inputs() -> None:
    missing_duration = compare_shares(segment_coverage(_F1[0], None))
    assert missing_duration.legacy == pytest.approx(
        {SINGING: 27 / 39, HUMMING: 1 / 39, BGM: 3 / 39, TALK: 8 / 39}, abs=1e-9
    )
    assert missing_duration.exclusive is None
    assert missing_duration.union is None
    assert missing_duration.unclassified is None

    empty = compare_shares(segment_coverage(*_E5))
    assert empty.legacy is None
    assert empty.exclusive == pytest.approx(dict.fromkeys(SegmentLabel, 0.0), abs=1e-9)
    assert empty.union == pytest.approx(dict.fromkeys(SegmentLabel, 0.0), abs=1e-9)
    assert empty.unclassified == pytest.approx(1.0, abs=1e-9)

    coverage = segment_coverage(*_F1)
    labels = {**coverage.labels, TALK: coverage.labels[TALK].model_copy(update={"union": None})}
    partial = compare_shares(coverage.model_copy(update={"labels": labels, "unclassified_seconds": None}))
    assert partial.union is None
    assert partial.unclassified is None
    assert partial.exclusive == pytest.approx(
        {SINGING: 22.4 / 25.4, HUMMING: 0, BGM: 1 / 25.4, TALK: 0.5 / 25.4}, abs=1e-9
    )
