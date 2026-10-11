import pickle

import pytest
from pydantic import ValidationError

from setlister.db.models import SegmentLabel
from setlister.segmentation.spans import SegmentSpan, to_source_spans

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
