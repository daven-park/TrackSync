"""Fixed-interval frame labels -> `SegmentSpan` lists; shared by every classifier (specs/017)."""

from __future__ import annotations

from collections.abc import Sequence
from itertools import groupby

from setlister.db.models import SegmentLabel
from setlister.segmentation.spans import SegmentSpan


def spans_from_frame_labels(
    labels: Sequence[SegmentLabel],
    *,
    hop_seconds: float,
    model: str,
    confidences: Sequence[float] | None = None,
) -> list[SegmentSpan]:
    """
    Joins runs of equal labels into spans; frame i covers [i*hop, (i+1)*hop). A span's confidence is the mean
    of its frames' confidences, or None when none were given. The spans are sorted and leave no gap.
    """
    if hop_seconds <= 0:
        raise ValueError(f"hop_seconds must be positive, got {hop_seconds}")
    if confidences is not None and len(confidences) != len(labels):
        raise ValueError(f"confidences ({len(confidences)}) must match labels ({len(labels)})")
    spans: list[SegmentSpan] = []
    first = 0
    for label, run in groupby(labels):
        last = first + len(list(run))
        spans.append(
            SegmentSpan(
                start=first * hop_seconds,
                end=last * hop_seconds,
                label=label,
                confidence=None if confidences is None else sum(confidences[first:last]) / (last - first),
                model=model,
            )
        )
        first = last
    return spans
