"""Adapt segmentation measurements to tracking facts."""

from collections.abc import Sequence
from math import fsum, isfinite

from setlister.pipeline.segment_audit import (
    ChunkRow,
    failed_only_intervals,
    failed_only_seconds,
    window_coverages,
)
from setlister.segmentation.coverage import (
    SegmentCoverage,
    loudness_alignment,
    segment_coverage,
    span_statistics,
)
from setlister.segmentation.spans import SegmentSpan
from setlister.tracking.payload import (
    CoverageFacts,
    LoudnessFacts,
    SegmentFacts,
    SegmentMeasurement,
    SpanStatsFacts,
)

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
    return _measurement(spans, segment_coverage(spans, duration_seconds))


def _measurement(spans: Sequence[SegmentSpan], coverage: SegmentCoverage) -> SegmentMeasurement:
    return SegmentMeasurement(
        coverage=coverage_facts(coverage),
        span_statistics={
            str(label): SpanStatsFacts.model_validate(stats.model_dump(mode="json"))
            for label, stats in span_statistics(spans).items()
        },
    )


def loudness_facts(loudness_length: int | None, duration_seconds: float | None) -> LoudnessFacts:
    alignment = loudness_alignment(loudness_length, duration_seconds)
    return LoudnessFacts.model_validate(alignment.model_dump(mode="json"))


def processed_unclassified_seconds(
    spans: Sequence[SegmentSpan],
    coverage: SegmentCoverage,
    failed_only: Sequence[tuple[float, float]] | None,
) -> float | None:
    if failed_only is None or coverage.unclassified_seconds is None:
        return None
    uncovered = fsum(c.unclassified_seconds or 0.0 for c in window_coverages(spans, failed_only))
    return max(0.0, coverage.unclassified_seconds - uncovered)


def segment_facts(
    *,
    post_merge: Sequence[SegmentSpan],
    pre_merge: Sequence[SegmentSpan] | None,
    chunks: Sequence[ChunkRow],
    duration_seconds: float | None,
    loudness_length: int | None,
) -> SegmentFacts:
    coverage = segment_coverage(post_merge, duration_seconds)
    failed = failed_only_intervals(chunks, coverage.duration_seconds)
    return SegmentFacts(
        post_merge=_measurement(post_merge, coverage),
        pre_merge=None if pre_merge is None else measurement_facts(pre_merge, duration_seconds),
        loudness=loudness_facts(loudness_length, duration_seconds),
        failed_chunk_seconds=None if failed is None else failed_only_seconds(failed),
        processed_unclassified_seconds=processed_unclassified_seconds(post_merge, coverage, failed),
    )
