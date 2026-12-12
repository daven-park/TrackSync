"""
Segment classification results and the model-independent rules around them (specs/015).

Nothing here knows which model produced a span: a classifier is any module-level
`Callable[[str], list[SegmentSpan]]` (ingest's `ChunkProcessor`), so replacing the stub
changes nothing in this package.
"""

from __future__ import annotations

from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, model_validator

from setlister.db.models import SegmentLabel

MERGE_GAP_SECONDS = 10.0  # specs/018 R1: the gap that scored best on the cached PANNs probabilities
MIN_CANDIDATE_SECONDS = 30.0
# Slack for float noise: 4.4 - 2.4 is 2.0000000000000004 in floats, and that is still a 2 second gap.
_EPSILON = 1e-6


class SegmentSpan(BaseModel):
    """
    One classified stretch of audio. Immutable and picklable: a worker process returns these to the
    main process, which is the only one that writes them to the DB. Times are seconds -- relative to
    the chunk as a classifier returns it, to the video once `to_source_spans` has shifted it.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    start: Annotated[float, Field(ge=0, allow_inf_nan=False)]
    end: Annotated[float, Field(allow_inf_nan=False)]
    label: SegmentLabel
    confidence: Annotated[float, Field(ge=0, le=1)] | None
    # "name@version" of the classifier that made it (CONTRIBUTING.md 3.1), e.g. "panns@1".
    model: Annotated[str, Field(pattern=r"^\S+@\S+$")]

    @model_validator(mode="after")
    def _ends_after_it_starts(self) -> SegmentSpan:
        if self.end <= self.start:
            raise ValueError(f"end ({self.end}) must be greater than start ({self.start})")
        return self


def to_source_spans(spans: list[SegmentSpan], chunk_start: float) -> list[SegmentSpan]:
    """Chunk-relative spans -> video-relative ones, by the chunk's start time."""
    return [
        span.model_copy(update={"start": span.start + chunk_start, "end": span.end + chunk_start})
        for span in spans
    ]


def _union(group: list[SegmentSpan]) -> SegmentSpan:
    """One span for a group: widest bounds, length-weighted confidence, every model that took part."""
    if len(group) == 1:
        return group[0]
    total = sum(span.end - span.start for span in group)
    known = [(span.confidence, span.end - span.start) for span in group if span.confidence is not None]
    confidence = (
        min(1.0, sum(c * length for c, length in known) / total) if len(known) == len(group) else None
    )
    return group[0].model_copy(
        update={
            "end": max(span.end for span in group),
            "confidence": confidence,
            "model": "+".join(dict.fromkeys(span.model for span in group)),
        }
    )


def merge_segments(spans: list[SegmentSpan], gap: float = MERGE_GAP_SECONDS) -> list[SegmentSpan]:
    """
    Joins same-label spans that overlap, touch, nest or sit at most `gap` seconds apart, whatever order
    they come in. Spans of different labels are never joined, even where they overlap. Sorted by start.
    """
    groups: list[list[SegmentSpan]] = []
    group_end = 0.0
    for span in sorted(spans, key=lambda s: (s.label, s.start)):
        if groups and groups[-1][0].label == span.label and span.start - group_end <= gap + _EPSILON:
            groups[-1].append(span)
            group_end = max(group_end, span.end)
        else:
            groups.append([span])
            group_end = span.end
    return sorted((_union(group) for group in groups), key=lambda s: (s.start, s.end, s.label))


def candidate_spans(
    segments: list[SegmentSpan], min_length: float = MIN_CANDIDATE_SECONDS
) -> list[SegmentSpan]:
    """The `singing` segments long enough to become a track candidate; shorter ones are a chorus or a slip."""
    return [
        segment
        for segment in segments
        if segment.label == SegmentLabel.SINGING and segment.end - segment.start >= min_length - _EPSILON
    ]
