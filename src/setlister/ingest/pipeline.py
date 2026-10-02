"""
Background orchestration for a submitted Source: get its audio onto disk
(via download or a prior upload) -> chunk -> record chunks -> update Source
status (tasks/01-ingestion.md ING-4/5).

Chunk-level processing/segmentation (Task 6/7) and retries (Task 8) aren't
wired in yet -- this only gets a Source from `queued` to `segmenting`
(chunks recorded and ready for that later work) or to `failed` if any step
raises.
"""

from __future__ import annotations

from pathlib import Path

from sqlalchemy.orm import Session

from setlister.api.database import SessionLocal
from setlister.api.models import ChunkRecord, SourceRecord
from setlister.ingest.ffmpeg import extract_and_chunk
from setlister.ingest.retry import TransientError, retry_with_backoff
from setlister.ingest.youtube import download_youtube_audio

DOWNLOAD_MAX_ATTEMPTS = 3

DATA_ROOT = Path("data/sources")


def _get_source_or_raise(session: Session, source_id: int) -> SourceRecord:
    source = session.get(SourceRecord, source_id)
    if source is None:
        raise ValueError(f"no SourceRecord with id {source_id}")
    return source


def _extract_chunks_and_finish(session: Session, source: SourceRecord, audio_path: Path) -> None:
    """
    Shared tail of both job pipelines: ffprobe-validate + chunk the audio
    (via `extract_and_chunk`, which raises on a corrupt/invalid file -- that
    propagates up to the caller's `except Exception` and marks `failed`),
    record the resulting chunks, and mark the Source ready for Phase 1.
    """
    source_dir = DATA_ROOT / str(source.id)
    source.status = "extracting_audio"
    session.commit()

    chunks = extract_and_chunk(audio_path, source_dir / "chunks")

    for index, chunk in enumerate(chunks):
        session.add(
            ChunkRecord(
                source_id=source.id,
                chunk_index=index,
                status="pending",
                attempt_count=0,
                audio_path=str(chunk.path),
                start_time=chunk.start_seconds,
                end_time=chunk.end_seconds,
            )
        )

    source.status = "segmenting"
    session.commit()


def process_youtube_job(session: Session, source_id: int, url: str) -> None:
    source = _get_source_or_raise(session, source_id)

    try:
        source.status = "downloading"
        session.commit()

        source_dir = DATA_ROOT / str(source_id)
        audio_path = retry_with_backoff(
            lambda: download_youtube_audio(url, source_dir / "download"),
            max_attempts=DOWNLOAD_MAX_ATTEMPTS,
            retryable_exceptions=(TransientError,),
        )

        _extract_chunks_and_finish(session, source, audio_path)
    except Exception:
        source.status = "failed"
        session.commit()
        raise


def run_youtube_job(source_id: int, url: str) -> None:
    """Entry point for `BackgroundTasks` -- wires its own DB session."""
    with SessionLocal() as session:
        process_youtube_job(session, source_id, url)


def process_upload_job(session: Session, source_id: int, uploaded_path: str | Path) -> None:
    """
    Same as `process_youtube_job` but for a file the user already uploaded
    -- there's no download step, so this goes straight to chunking. A
    corrupt upload is still caught: `extract_and_chunk` ffprobes it first
    and raises, which this marks as `failed`.
    """
    source = _get_source_or_raise(session, source_id)

    try:
        _extract_chunks_and_finish(session, source, Path(uploaded_path))
    except Exception:
        source.status = "failed"
        session.commit()
        raise


def run_upload_job(source_id: int, uploaded_path: str | Path) -> None:
    """Entry point for `BackgroundTasks` -- wires its own DB session."""
    with SessionLocal() as session:
        process_upload_job(session, source_id, uploaded_path)
