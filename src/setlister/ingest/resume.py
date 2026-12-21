"""
Startup recovery (specs/001 ING-6, specs/003, specs/004).

If the server dies mid-processing, a Source can be left in a non-terminal
status with a chunk stuck at `processing` forever. Chunk processing is
idempotent (DESIGN.md 7 -- same input always gives the same output), so on
startup we reset stuck chunks back to `pending` and reprocess them in the
background. A Source that stopped before chunking can retry with a published
upload. Otherwise it is failed and its audio deleted.
"""

from __future__ import annotations

import logging
import threading

from sqlalchemy import select
from sqlalchemy.orm import Session

from setlister.db.database import SessionLocal
from setlister.db.models import ChunkRecord, ChunkStatus, Platform, SourceRecord, SourceStatus
from setlister.ingest import pipeline
from setlister.ingest.analysis_queue import analyses
from setlister.ingest.orchestrator import ChunkProcessor, configured_processor, process_chunks, stub_processor

# Source.status values that mean "still in progress" -- see CONTRIBUTING.md 4.1
# for the canonical status list.
INCOMPLETE_SOURCE_STATUSES = (
    SourceStatus.QUEUED,
    SourceStatus.DOWNLOADING,
    SourceStatus.EXTRACTING_AUDIO,
    SourceStatus.SEGMENTING,
)
UPLOAD_RESTART_STATUSES = (SourceStatus.QUEUED, SourceStatus.EXTRACTING_AUDIO)
logger = logging.getLogger(__name__)


def pending_chunks(session: Session, source_id: int) -> list[ChunkRecord]:
    """Chunks of `source_id` that aren't `done` yet, in processing order."""
    return list(
        session.scalars(
            select(ChunkRecord)
            .where(ChunkRecord.source_id == source_id, ChunkRecord.status != ChunkStatus.DONE)
            .order_by(ChunkRecord.chunk_index)
        )
    )


def recover_incomplete_sources(session: Session) -> list[int]:
    """
    For every Source stuck in a non-terminal status, reset its not-yet-done
    chunks to `pending`; a Source that stopped before chunking without a
    published upload is failed and its audio deleted. Sources already at
    `done`/`partial`/`failed` are left alone -- their chunks are trusted as-is.
    """
    sources = session.scalars(select(SourceRecord).where(SourceRecord.status.in_(INCOMPLETE_SOURCE_STATUSES)))
    to_reprocess = []
    failed = []
    for source in sources:
        if source.status != SourceStatus.SEGMENTING:
            if (
                source.platform is Platform.UPLOAD
                and source.status in UPLOAD_RESTART_STATUSES
                and pipeline.published_upload_path(source.id).is_file()
            ):
                to_reprocess.append(source.id)
            else:
                source.status = SourceStatus.FAILED
                failed.append(source.id)
            continue
        for chunk in pending_chunks(session, source.id):
            chunk.status = ChunkStatus.PENDING
        to_reprocess.append(source.id)
    session.commit()
    for source_id in failed:
        pipeline.remove_source_dir(source_id)
    return to_reprocess


def reprocess_sources(
    session: Session, source_ids: list[int], *, processor: ChunkProcessor = stub_processor
) -> None:
    """Retry a published upload or process the remaining chunks for each Source."""
    for source_id in source_ids:
        source = session.get_one(SourceRecord, source_id)
        if source.status in UPLOAD_RESTART_STATUSES:
            try:
                pipeline.process_upload_job(
                    session, source_id, pipeline.published_upload_path(source_id), processor=processor
                )
            except Exception:
                session.rollback()
                logger.exception("Could not resume upload %d", source_id)
            continue
        process_chunks(
            session,
            pending_chunks(session, source_id),
            processor=processor,
            executor_factory=pipeline.CHUNK_EXECUTOR_FACTORY,
        )
        pipeline.finalize_source(session, source)


def _reprocess_in_background(source_ids: list[int]) -> None:
    with SessionLocal() as session:
        analyses.submit(reprocess_sources, session, source_ids, processor=configured_processor()).result()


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
