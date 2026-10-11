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
