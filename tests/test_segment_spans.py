import pickle

import pytest
from pydantic import ValidationError

from setlister.db.models import SegmentLabel
from setlister.segmentation.spans import SegmentSpan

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
