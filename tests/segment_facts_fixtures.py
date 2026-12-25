import pytest

from setlister.db.models import ChunkStatus, SegmentLabel
from setlister.pipeline.segment_audit import ChunkRow
from setlister.segmentation.spans import SegmentSpan

pytestmark = pytest.mark.unit


def f1_spans() -> tuple[SegmentSpan, ...]:
    return tuple(
        SegmentSpan(label=label, start=start, end=end, confidence=None, model="test@0")
        for label, start, end in (
            (SegmentLabel.SINGING, 0, 5),
            (SegmentLabel.SINGING, 8, 30),
            (SegmentLabel.TALK, 10, 15),
            (SegmentLabel.BGM, 12, 14),
            (SegmentLabel.TALK, 14, 16),
            (SegmentLabel.HUMMING, 26, 27),
            (SegmentLabel.BGM, 6, 7),
            (SegmentLabel.TALK, 6.5, 7.5),
        )
    )


def chunk(index: int, status: ChunkStatus, start: float | None, end: float | None) -> ChunkRow:
    return ChunkRow(chunk_index=index, status=status, attempt_count=0, start_time=start, end_time=end)


_DONE, _FAILED, _PENDING = ChunkStatus.DONE, ChunkStatus.FAILED, ChunkStatus.PENDING
CHUNKS: dict[str, tuple[ChunkRow, ...]] = {
    "P1": (chunk(0, _DONE, 0, 4), chunk(1, _FAILED, 3, 9), chunk(2, _DONE, 7.8, 25.4)),
    "P2": (chunk(0, _FAILED, 20, 30), chunk(1, _DONE, 0, 22)),
    "P3": (chunk(0, _FAILED, 4, 6), chunk(1, _FAILED, 5, 8), chunk(2, _PENDING, 0, 25.4)),
    "P4": (chunk(0, _FAILED, 0, 5), chunk(1, _DONE, 5, 25.4)),
    "P5": (chunk(0, _DONE, 0, 25.4),),
    "P6": (chunk(0, _FAILED, 0, 25.4), chunk(1, _DONE, 0, 25.4)),
    "P7": (chunk(0, _FAILED, 4, 9), chunk(1, _DONE, 5.5, 7.2), chunk(2, _PENDING, 3, 8)),
    "P8": (chunk(0, _FAILED, -2, 3), chunk(1, _FAILED, 3, 5), chunk(2, _DONE, 4.5, 4.6)),
    "P9": (chunk(0, _FAILED, 26, 30), chunk(1, _DONE, 0, 25.4)),
    "E1": (chunk(0, _FAILED, 2, 4),),
    "E2": (),
    "E3-end": (chunk(0, _DONE, 0, 20), chunk(1, _FAILED, 5, None)),
    "E3-start": (chunk(0, _DONE, 0, 20), chunk(1, _FAILED, None, 5)),
    "E6": (chunk(0, _PENDING, 0, 25.4),),
    "split": (
        chunk(0, _FAILED, 7, 10),
        chunk(1, _FAILED, 1, 4),
        chunk(2, _DONE, 2, 8),
        chunk(3, _DONE, 0, 1),
    ),
}


def regression_spans() -> tuple[SegmentSpan, ...]:
    return (
        SegmentSpan(label=SegmentLabel.BGM, start=1.3, end=10.9, confidence=None, model="test@0"),
        SegmentSpan(label=SegmentLabel.TALK, start=3.5, end=6.8, confidence=None, model="test@0"),
    )


OVERLAPPING_DONE = (chunk(0, _DONE, 0, 15), chunk(1, _DONE, 12, 25.4))
REGRESSION_DONE = (chunk(0, _DONE, 0, 17.8),)


def scale_inputs() -> tuple[tuple[SegmentSpan, ...], tuple[ChunkRow, ...]]:
    spans = tuple(
        SegmentSpan(
            label=SegmentLabel.SINGING, start=20 * j, end=20 * j + 10, confidence=None, model="test@0"
        )
        for j in range(2160)
    )
    chunks = tuple(chunk(k, _FAILED if k % 2 else _DONE, 600 * k, 600 * k + 600) for k in range(72))
    return spans, chunks
