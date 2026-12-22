"""Measure the time covered by classified audio spans within a video."""

from bisect import bisect_right
from collections.abc import Sequence
from itertools import groupby
from math import ceil, fsum, isfinite

from pydantic import BaseModel, ConfigDict

from setlister.db.models import SegmentLabel
from setlister.segmentation.spans import SegmentSpan

EXCLUSIVE_PRIORITY: tuple[SegmentLabel, ...] = (
    SegmentLabel.SINGING,
    SegmentLabel.HUMMING,
    SegmentLabel.BGM,
    SegmentLabel.TALK,
)


class LabelSeconds(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    raw: float
    clipped: float | None
    union: float | None
    exclusive: float | None


class SegmentCoverage(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    duration_seconds: float | None
    raw_seconds: float
    clipped_seconds: float | None
    out_of_range_seconds: float | None
    covered_seconds: float | None
    unclassified_seconds: float | None
    multi_label_seconds: float | None
    same_label_duplicate_seconds: float | None
    cross_label_duplicate_seconds: float | None
    duplicate_excess_seconds: float | None
    labels: dict[SegmentLabel, LabelSeconds]


class LoudnessAlignment(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    expected: int | None
    actual: int | None
    delta: int | None


def _valid_duration(duration_seconds: float | None) -> float | None:
    if duration_seconds is not None and (duration_seconds <= 0 or not isfinite(duration_seconds)):
        return None
    return duration_seconds


def _clipped_bounds(span: SegmentSpan, duration_seconds: float) -> tuple[float, float] | None:
    start = max(span.start, 0.0)
    end = min(span.end, duration_seconds)
    return (start, end) if end > start else None


def _coverage_cells(
    events: list[tuple[float, int, SegmentLabel]], duration_seconds: float
) -> list[tuple[float, float, tuple[SegmentLabel, ...]]]:
    """Build half-open cells with their active labels ordered by exclusive priority."""
    events.sort(key=lambda event: event[0])
    active = dict.fromkeys(EXCLUSIVE_PRIORITY, 0)
    cells: list[tuple[float, float, tuple[SegmentLabel, ...]]] = []
    previous = 0.0
    for time, changes in groupby(events, key=lambda event: event[0]):
        if time > previous:
            labels = tuple(label for label in EXCLUSIVE_PRIORITY if active[label] > 0)
            cells.append((previous, time, labels))
        for _, delta, label in changes:
            active[label] += delta
        previous = time
    if previous < duration_seconds:
        cells.append((previous, duration_seconds, ()))
    return cells


def segment_coverage(spans: Sequence[SegmentSpan], duration_seconds: float | None) -> SegmentCoverage:
    duration_seconds = _valid_duration(duration_seconds)

    raw_lengths: dict[SegmentLabel, list[float]] = {label: [] for label in EXCLUSIVE_PRIORITY}
    clipped_lengths: dict[SegmentLabel, list[float]] = {label: [] for label in EXCLUSIVE_PRIORITY}
    events: list[tuple[float, int, SegmentLabel]] = []
    for span in spans:
        raw_lengths[span.label].append(span.end - span.start)
        if duration_seconds is None:
            continue
        bounds = _clipped_bounds(span, duration_seconds)
        if bounds is not None:
            start, end = bounds
            clipped_lengths[span.label].append(end - start)
            events.extend(((start, 1, span.label), (end, -1, span.label)))

    raw = {label: fsum(lengths) for label, lengths in raw_lengths.items()}
    raw_seconds = fsum(raw.values())
    if duration_seconds is None:
        return SegmentCoverage(
            duration_seconds=None,
            raw_seconds=raw_seconds,
            clipped_seconds=None,
            out_of_range_seconds=None,
            covered_seconds=None,
            unclassified_seconds=None,
            multi_label_seconds=None,
            same_label_duplicate_seconds=None,
            cross_label_duplicate_seconds=None,
            duplicate_excess_seconds=None,
            labels={
                label: LabelSeconds(raw=seconds, clipped=None, union=None, exclusive=None)
                for label, seconds in raw.items()
            },
        )

    union_lengths: dict[SegmentLabel, list[float]] = {label: [] for label in EXCLUSIVE_PRIORITY}
    exclusive_lengths: dict[SegmentLabel, list[float]] = {label: [] for label in EXCLUSIVE_PRIORITY}
    covered_lengths: list[float] = []
    multi_label_lengths: list[float] = []
    for start, end, labels in _coverage_cells(events, duration_seconds):
        if not labels:
            continue
        width = end - start
        covered_lengths.append(width)
        if len(labels) > 1:
            multi_label_lengths.append(width)
        for label in labels:
            union_lengths[label].append(width)
        exclusive_lengths[labels[0]].append(width)

    clipped = {label: fsum(lengths) for label, lengths in clipped_lengths.items()}
    union = {label: fsum(lengths) for label, lengths in union_lengths.items()}
    clipped_seconds = fsum(clipped.values())
    union_seconds = fsum(union.values())
    covered_seconds = fsum(covered_lengths)
    return SegmentCoverage(
        duration_seconds=duration_seconds,
        raw_seconds=raw_seconds,
        clipped_seconds=clipped_seconds,
        out_of_range_seconds=raw_seconds - clipped_seconds,
        covered_seconds=covered_seconds,
        unclassified_seconds=duration_seconds - covered_seconds,
        multi_label_seconds=fsum(multi_label_lengths),
        same_label_duplicate_seconds=clipped_seconds - union_seconds,
        cross_label_duplicate_seconds=union_seconds - covered_seconds,
        duplicate_excess_seconds=clipped_seconds - covered_seconds,
        labels={
            label: LabelSeconds(
                raw=raw[label],
                clipped=clipped[label],
                union=union[label],
                exclusive=fsum(exclusive_lengths[label]),
            )
            for label in EXCLUSIVE_PRIORITY
        },
    )


def second_labels(
    spans: Sequence[SegmentSpan], duration_seconds: float | None
) -> list[SegmentLabel | None] | None:
    duration_seconds = _valid_duration(duration_seconds)
    if duration_seconds is None:
        return None

    events: list[tuple[float, int, SegmentLabel]] = []
    for span in spans:
        bounds = _clipped_bounds(span, duration_seconds)
        if bounds is not None:
            start, end = bounds
            events.extend(((start, 1, span.label), (end, -1, span.label)))

    cells = _coverage_cells(events, duration_seconds)
    starts = [start for start, _, _ in cells]
    labels: list[SegmentLabel | None] = []
    for second in range(ceil(duration_seconds)):
        midpoint = (second + min(second + 1, duration_seconds)) / 2
        _, _, active = cells[bisect_right(starts, midpoint) - 1]
        labels.append(active[0] if active else None)
    return labels


def loudness_alignment(loudness_length: int | None, duration_seconds: float | None) -> LoudnessAlignment:
    duration_seconds = _valid_duration(duration_seconds)
    expected = ceil(duration_seconds) if duration_seconds is not None else None
    delta = loudness_length - expected if loudness_length is not None and expected is not None else None
    return LoudnessAlignment(expected=expected, actual=loudness_length, delta=delta)
