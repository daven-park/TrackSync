"""
Chunk processing orchestration (specs/001 ING-7). Submits each chunk to a
pool and marks it `done`/`failed` based on the outcome -- one chunk raising
doesn't stop the others (DESIGN.md 7's failure isolation).

`stub_processor` is a documented placeholder (records nothing yet) until a
real singing/talk classification model (Phase 1) replaces it -- same
"clearly-labeled stub" pattern as features/synthetic.py.

`executor_factory` defaults to `ProcessPoolExecutor` for real parallelism
in production, but is injectable so tests can substitute
`ThreadPoolExecutor` -- a `unittest.mock.Mock` processor can't cross a real
process boundary (it isn't picklable the way ProcessPoolExecutor needs),
but threads share memory, so the exact same orchestration logic is
testable with a real Mock instead of needing a separate code path.
"""

from __future__ import annotations

from collections.abc import Callable
from concurrent.futures import Executor, ProcessPoolExecutor, as_completed

from sqlalchemy.orm import Session

from setlister.db.models import ChunkRecord, ChunkStatus

# Runs in a worker process: must be a module-level function, and its return
# value must be picklable.
ChunkProcessor = Callable[[str], None]


def stub_processor(audio_path: str) -> None:
    """Placeholder for real segmentation/classification (Phase 1)."""
    return None


def process_chunks(
    session: Session,
    chunks: list[ChunkRecord],
    processor: ChunkProcessor = stub_processor,
    executor_factory: Callable[[], Executor] = ProcessPoolExecutor,
) -> None:
    with executor_factory() as executor:
        future_to_chunk = {executor.submit(processor, chunk.audio_path): chunk for chunk in chunks}
        for future in as_completed(future_to_chunk):
            chunk = future_to_chunk[future]
            try:
                future.result()
            except Exception:
                chunk.status = ChunkStatus.FAILED
            else:
                chunk.status = ChunkStatus.DONE

    session.commit()
