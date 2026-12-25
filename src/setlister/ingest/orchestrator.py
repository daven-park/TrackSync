"""
Chunk processing orchestration (specs/001 ING-7). Submits each chunk to a
pool and marks it `done`/`failed` based on the outcome -- one chunk raising
doesn't stop the others (DESIGN.md 7's failure isolation).

`stub_processor` is a documented placeholder (finds no segments) until a
real singing/talk classification model (specs 017/018) replaces it -- same
"clearly-labeled stub" pattern as features/synthetic.py. Jobs get the real one
from `configured_processor`; the stub stays the default of the lower-level functions.
A processor is the ML plug-in point: any module-level `Callable[[str], list[SegmentSpan]]`.
Only this (main) process touches the DB; workers just return their spans.

`executor_factory` defaults to `ProcessPoolExecutor` for real parallelism
in production, but is injectable so tests can substitute
`ThreadPoolExecutor` -- a `unittest.mock.Mock` processor can't cross a real
process boundary (it isn't picklable the way ProcessPoolExecutor needs),
but threads share memory, so the exact same orchestration logic is
testable with a real Mock instead of needing a separate code path.
"""

from __future__ import annotations

import os
from collections.abc import Callable
from concurrent.futures import Executor, ProcessPoolExecutor

from sqlalchemy.orm import Session

from setlister.db.models import ChunkRecord, ChunkStatus
from setlister.segmentation.spans import SegmentSpan, to_source_spans
from setlister.segmentation.store import replace_chunk_segments

# Runs in a worker process: must be a module-level function, and its return
# value (chunk-relative spans) must be picklable.
ChunkProcessor = Callable[[str], list[SegmentSpan]]


def stub_processor(audio_path: str) -> list[SegmentSpan]:
    """Placeholder for real segmentation/classification (specs 017/018): finds nothing."""
    return []


CLASSIFIER_ENV = "SETLISTER_SEGMENT_CLASSIFIER"


def configured_processor() -> ChunkProcessor:
    """
    The classifier jobs run with: `panns` (default) or `stub`, by `SETLISTER_SEGMENT_CLASSIFIER` (specs/018).
    Anything else fails loudly instead of quietly falling back to the stub. The PANNs module is imported here,
    not at the top, so the server and ingest start without numpy, librosa or torch.
    """
    value = os.environ.get(CLASSIFIER_ENV, "panns")
    if value == "panns":
        from setlister.segmentation.panns import panns_classifier

        return panns_classifier
    if value == "stub":
        return stub_processor
    raise ValueError(f"{CLASSIFIER_ENV} must be 'panns' or 'stub', got {value!r}")


def process_chunks(
    session: Session,
    chunks: list[ChunkRecord],
    processor: ChunkProcessor = stub_processor,
    executor_factory: Callable[[], Executor] = ProcessPoolExecutor,
) -> None:
    with executor_factory() as executor:
        future_to_chunk = {executor.submit(processor, chunk.audio_path): chunk for chunk in chunks}

    # Exiting the executor waits for every worker. A write before this point would
    # hold SQLite's writer lock while slower chunks are still being classified.
    for future, chunk in future_to_chunk.items():
        try:
            spans = future.result()
        except Exception:
            chunk.status = ChunkStatus.FAILED
        else:
            chunk.status = ChunkStatus.DONE
            # Chunks overlap, so the spans only make sense on the video's timeline once shifted.
            shifted = to_source_spans(spans, chunk.start_time or 0.0)
            replace_chunk_segments(session, chunk.source_id, chunk.chunk_index, shifted)

    session.commit()
