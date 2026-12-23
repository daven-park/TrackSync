"""Adapt segmentation measurements to tracking facts."""

from collections.abc import Sequence
from math import isfinite

from setlister.segmentation.coverage import (
    SegmentCoverage,
    loudness_alignment,
    segment_coverage,
    span_statistics,
)
from setlister.segmentation.spans import SegmentSpan
from setlister.tracking.payload import CoverageFacts, LoudnessFacts, SegmentMeasurement, SpanStatsFacts

RESIDUE_TOLERANCE = 1e-6

_SUBTRACTED_FIELDS = (
    "out_of_range_seconds",
    "unclassified_seconds",
    "same_label_duplicate_seconds",
    "cross_label_duplicate_seconds",
    "duplicate_excess_seconds",
)


def coverage_facts(coverage: SegmentCoverage) -> CoverageFacts:
    """Normalize only small negative subtraction residues before strict validation."""
    data = coverage.model_dump(mode="json")
    for name in _SUBTRACTED_FIELDS:
        v = data[name]
        if isinstance(v, float) and isfinite(v) and -RESIDUE_TOLERANCE <= v < 0:
            data[name] = 0.0
    return CoverageFacts.model_validate(data)


def measurement_facts(spans: Sequence[SegmentSpan], duration_seconds: float | None) -> SegmentMeasurement:
    return SegmentMeasurement(
        coverage=coverage_facts(segment_coverage(spans, duration_seconds)),
        span_statistics={
            str(label): SpanStatsFacts.model_validate(stats.model_dump(mode="json"))
            for label, stats in span_statistics(spans).items()
        },
    )


def loudness_facts(loudness_length: int | None, duration_seconds: float | None) -> LoudnessFacts:
    alignment = loudness_alignment(loudness_length, duration_seconds)
    return LoudnessFacts.model_validate(alignment.model_dump(mode="json"))
