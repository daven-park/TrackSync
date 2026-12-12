import pickle

import pytest
from pydantic import ValidationError

from setlister.db.models import SegmentLabel
from setlister.segmentation.spans import (
    MERGE_GAP_SECONDS,
    SegmentSpan,
    candidate_spans,
    merge_segments,
    to_source_spans,
)

pytestmark = pytest.mark.unit

VALID = {"start": 1.5, "end": 9.0, "label": SegmentLabel.SINGING, "confidence": 0.8, "model": "fake@1"}


def test_segment_span_rejects_invalid_values_and_survives_pickling() -> None:
    span = SegmentSpan(**VALID)

    # The worker's result crosses the ProcessPool boundary, so it must round-trip through pickle unchanged.
    assert pickle.loads(pickle.dumps(span)) == span
    assert SegmentSpan(**{**VALID, "label": "talk", "confidence": None}).label is SegmentLabel.TALK
    with pytest.raises(ValidationError):
        span.start = 2.0  # frozen

    for bad in (
        {"start": -0.1},
        {"start": float("nan")},
        {"end": 1.5},  # end must be greater than start
        {"end": 1.0},
        {"confidence": 1.01},
        {"confidence": -0.01},
        {"label": "music"},
        {"model": ""},
        {"model": "no-version"},
        {"model": "has space@1"},
    ):
        with pytest.raises(ValidationError):
            SegmentSpan(**{**VALID, **bad})
    with pytest.raises(ValidationError):
        SegmentSpan(**VALID, extra_field=1)


def span(
    start: float,
    end: float,
    label: SegmentLabel = SegmentLabel.SINGING,
    confidence: float | None = 0.8,
    model: str = "fake@1",
) -> SegmentSpan:
    return SegmentSpan(start=start, end=end, label=label, confidence=confidence, model=model)


def test_to_source_spans_applies_chunk_offset() -> None:
    chunk_spans = [span(0.0, 12.5), span(30.0, 90.0, SegmentLabel.TALK, None, "other@2")]

    shifted = to_source_spans(chunk_spans, 600.0)

    assert shifted == [span(600.0, 612.5), span(630.0, 690.0, SegmentLabel.TALK, None, "other@2")]
    assert chunk_spans[0].start == 0.0  # the classifier's own values are not touched
    assert to_source_spans([], 600.0) == []


def bounds(spans: list[SegmentSpan]) -> list[tuple[float, float, SegmentLabel]]:
    return [(s.start, s.end, s.label) for s in spans]


def test_merge_segments_joins_touching_nested_and_close_spans_of_one_label() -> None:
    assert bounds(merge_segments([span(0, 10), span(10, 20)])) == [(0, 20, SegmentLabel.SINGING)]  # touching
    assert bounds(merge_segments([span(0, 10), span(5, 20)])) == [
        (0, 20, SegmentLabel.SINGING)
    ]  # overlapping
    assert bounds(merge_segments([span(0, 100), span(10, 20)])) == [(0, 100, SegmentLabel.SINGING)]  # nested
    # The group ends at its furthest end, not at the last span's end: 101 is 1s after 100 but 81s after 20.
    assert bounds(merge_segments([span(0, 100), span(10, 20), span(101, 110)])) == [
        (0, 110, SegmentLabel.SINGING)
    ]
    assert bounds(merge_segments([span(0, 10), span(12, 20), span(22, 30)])) == [
        (0, 30, SegmentLabel.SINGING)
    ]
    assert merge_segments([]) == []


def test_merge_segments_gap_boundary_is_two_seconds_inclusive() -> None:
    assert bounds(merge_segments([span(0, 10), span(12.0, 20)], gap=2.0)) == [(0, 20, SegmentLabel.SINGING)]
    assert bounds(merge_segments([span(0, 10), span(12.01, 20)], gap=2.0)) == [
        (0, 10, SegmentLabel.SINGING),
        (12.01, 20, SegmentLabel.SINGING),
    ]
    # 4.4 - 2.4 is 2.0000000000000004 in floating point, but the gap is 2 seconds.
    assert bounds(merge_segments([span(0, 2.4), span(4.4, 10)], gap=2.0)) == [(0, 10, SegmentLabel.SINGING)]
    assert len(merge_segments([span(0, 10), span(15, 20)], gap=4.0)) == 2
    assert len(merge_segments([span(0, 10), span(13, 20)], gap=4.0)) == 1


def test_merge_segments_default_gap_is_the_tuned_ten_seconds() -> None:
    """specs/018 R1 chose 10 s; PANNs' singing frames flicker more than the stub's hand-made spans."""
    assert MERGE_GAP_SECONDS == 10.0
    assert len(merge_segments([span(0, 10), span(20, 30)])) == 1
    assert len(merge_segments([span(0, 10), span(20.5, 30)])) == 2


def test_merge_segments_keeps_other_labels_apart_and_ignores_input_order() -> None:
    singing = [span(40, 50), span(0, 10), span(9, 30)]
    talk = [span(5, 15, SegmentLabel.TALK, None), span(100, 110, SegmentLabel.TALK, None)]

    result = merge_segments([singing[0], talk[1], singing[1], talk[0], singing[2]], gap=2.0)

    assert bounds(result) == [
        (0, 30, SegmentLabel.SINGING),
        (5, 15, SegmentLabel.TALK),  # overlaps the singing span but is another label: left alone
        (40, 50, SegmentLabel.SINGING),
        (100, 110, SegmentLabel.TALK),
    ]
    assert merge_segments(list(reversed(singing + talk)), gap=2.0) == result


def test_merge_segments_averages_confidence_by_length_and_is_null_if_any_is_null() -> None:
    weighted = merge_segments([span(0, 10, confidence=0.5), span(10, 40, confidence=0.8)])
    nested = merge_segments([span(0, 100, confidence=0.9), span(10, 20, confidence=0.4)])
    one_side_null = merge_segments([span(0, 10, confidence=None), span(10, 40, confidence=0.8)])
    other_side_null = merge_segments([span(0, 10, confidence=0.5), span(10, 40, confidence=None)])
    both_null = merge_segments([span(0, 10, confidence=None), span(10, 40, confidence=None)])
    # A null in the middle of a longer chain still makes the whole merged span null.
    chain = merge_segments(
        [span(0, 10, confidence=0.5), span(10, 20, confidence=None), span(20, 30, confidence=0.5)]
    )

    assert weighted[0].confidence == pytest.approx((10 * 0.5 + 30 * 0.8) / 40)  # 0.725
    assert nested[0].confidence == pytest.approx((100 * 0.9 + 10 * 0.4) / 110)
    assert [m[0].confidence for m in (one_side_null, other_side_null, both_null, chain)] == [None] * 4
    # A span that merges with nothing keeps its confidence exactly, and a merged one never leaves 0..1.
    assert merge_segments([span(0, 7, confidence=0.1)])[0].confidence == 0.1
    assert merge_segments([span(0, 7, confidence=1.0), span(7, 19, confidence=1.0)])[0].confidence == 1.0


def test_merge_segments_joins_distinct_models() -> None:
    mixed = merge_segments([span(0, 10, model="a@1"), span(10, 20, model="b@2"), span(20, 30, model="a@1")])
    same = merge_segments([span(0, 10, model="a@1"), span(10, 20, model="a@1")])

    assert [s.model for s in mixed] == ["a@1+b@2"]
    assert [s.model for s in same] == ["a@1"]


def test_candidate_spans_keeps_long_singing_segments_only() -> None:
    singing_29 = span(0, 29)
    singing_30 = span(100, 130)
    humming_40 = span(200, 240, SegmentLabel.HUMMING)

    assert candidate_spans([singing_29, singing_30, humming_40]) == [singing_30]
    assert candidate_spans([span(0, 600, SegmentLabel.TALK), span(0, 600, SegmentLabel.BGM)]) == []
    # 50.3 - 20.3 is 29.999999999999996 in floating point, but the segment is 30 seconds long.
    assert candidate_spans([span(20.3, 50.3)]) == [span(20.3, 50.3)]
    assert candidate_spans([span(0, 10)], min_length=10.0) == [span(0, 10)]
    assert candidate_spans([]) == []
