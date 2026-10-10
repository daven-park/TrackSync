"""
Startup recovery (specs/001 ING-6).

If the server dies mid-processing, a Source can be left in a non-terminal
status with a chunk stuck at `processing` forever. Chunk processing is
idempotent (DESIGN.md 7 -- same input always gives the same output), so on
startup we reset any such stuck chunks back to `pending`: whatever picks up
chunk processing (Task 7) will simply retry them. This module doesn't
process chunks itself -- it only makes sure incomplete work is visible
again as `pending`.
"""

from __future__ import annotations

import threading

from sqlalchemy import select
from sqlalchemy.orm import Session

from setlister.api.database import SessionLocal
from setlister.api.models import ChunkRecord, SourceRecord
from setlister.ingest import pipeline
from setlister.ingest.orchestrator import ChunkProcessor, process_chunks, stub_processor

# Source.status values that mean "still in progress" -- see CONTRIBUTING.md 4.1
# for the canonical status list.
INCOMPLETE_SOURCE_STATUSES = ("queued", "downloading", "extracting_audio", "segmenting")


def pending_chunks(session: Session, source_id: int) -> list[ChunkRecord]:
    """Chunks of `source_id` that aren't `done` yet, in processing order."""
    return list(
        session.scalars(
            select(ChunkRecord)
            .where(ChunkRecord.source_id == source_id, ChunkRecord.status != "done")
            .order_by(ChunkRecord.chunk_index)
        )
    )


def recover_incomplete_sources(session: Session) -> list[int]:
    """
    For every Source stuck in a non-terminal status, reset its not-yet-done
    chunks to `pending`; a Source that stopped before chunking is failed
    (specs/003). Sources already at `done`/`partial`/`failed` are left alone
    -- their chunks are trusted as-is.
    """
    sources = session.scalars(select(SourceRecord).where(SourceRecord.status.in_(INCOMPLETE_SOURCE_STATUSES)))
    to_reprocess = []
    for source in sources:
        if source.status != "segmenting":
            # Stopped before chunking: nothing recorded to resume from.
            source.status = "failed"
            continue
        for chunk in pending_chunks(session, source.id):
            chunk.status = "pending"
        to_reprocess.append(source.id)
    session.commit()
    return to_reprocess


def reprocess_sources(
    session: Session, source_ids: list[int], *, processor: ChunkProcessor = stub_processor
) -> None:
    """Process each Source's not-yet-done chunks, then settle its terminal status (specs/003)."""
    for source_id in source_ids:
        process_chunks(
            session,
            pending_chunks(session, source_id),
            processor=processor,
            executor_factory=pipeline.CHUNK_EXECUTOR_FACTORY,
        )
        pipeline.finalize_source(session, session.get_one(SourceRecord, source_id))


def _reprocess_in_background(source_ids: list[int]) -> None:
    with SessionLocal() as session:
        reprocess_sources(session, source_ids)


def recover_on_startup() -> threading.Thread:
    """
    Entry point for the FastAPI startup hook. The quick reset runs inline;
    reprocessing can take as long as the audio itself, so it runs on a
    daemon thread with its own session and startup does not wait for it.
    """
    with SessionLocal() as session:
        source_ids = recover_incomplete_sources(session)
    thread = threading.Thread(target=_reprocess_in_background, args=(source_ids,), daemon=True)
    thread.start()
    return thread
