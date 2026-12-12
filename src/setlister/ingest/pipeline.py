"""
Background orchestration for a submitted Source: get its audio onto disk
(via download or a prior upload) -> chunk -> record chunks -> process chunks
-> update Source status (specs/001 ING-4/5, specs/002).
"""

from __future__ import annotations

import logging
import os
import shutil
from collections.abc import Callable
from concurrent.futures import Executor, ProcessPoolExecutor
from contextlib import suppress
from functools import partial
from pathlib import Path

from sqlalchemy.orm import Session

from setlister.catalog.models import Song
from setlister.db.database import SessionLocal
from setlister.db.models import (
    ChunkRecord,
    ChunkStatus,
    SourceLoudnessRecord,
    SourceRecord,
    SourceStatus,
    TrackMethod,
    TrackRecord,
)
from setlister.ingest.ffmpeg import extract_and_chunk
from setlister.ingest.loudness import stitch_loudness
from setlister.ingest.notifications import notify_job_finished
from setlister.ingest.orchestrator import ChunkProcessor, process_chunks, stub_processor
from setlister.ingest.retry import TransientError, retry_with_backoff
from setlister.ingest.youtube import download_youtube_audio
from setlister.segmentation.spans import candidate_spans
from setlister.segmentation.store import merge_stored_segments
from setlister.tracklist.service import replace_candidate_tracks, save_track_suggestions

DOWNLOAD_MAX_ATTEMPTS = 3
RECOGNITION_WINDOW_SECONDS = 20.0
type Recognizer = Callable[[Path, float], tuple[str, str] | list[Song] | None]
# The separate loopback launcher installs the recognizer before the application starts.
LOCAL_RECOGNIZER: Recognizer | None = None
logger = logging.getLogger(__name__)


def data_root() -> Path:
    """Overridable so the e2e backend keeps its audio out of the dev `data/sources` (specs/009)."""
    return Path(os.environ.get("SETLISTER_DATA_ROOT", "data/sources"))


DATA_ROOT = data_root()


def published_upload_path(source_id: int) -> Path:
    return DATA_ROOT / str(source_id) / "upload.ready"


# A module setting rather than an argument: the BackgroundTasks entry points
# take no arguments, so tests swap this for a thread pool instead of
# spawning real processes (specs/002 contract).
# Two workers: each one loads torch and the 330 MB PANNs checkpoint (specs/018 R6).
MAX_CHUNK_WORKERS = 2
CHUNK_EXECUTOR_FACTORY: Callable[[], Executor] = partial(ProcessPoolExecutor, max_workers=MAX_CHUNK_WORKERS)


def _get_source_or_raise(session: Session, source_id: int) -> SourceRecord:
    source = session.get(SourceRecord, source_id)
    if source is None:
        raise ValueError(f"no SourceRecord with id {source_id}")
    return source


def _extract_chunks_and_finish(
    session: Session, source: SourceRecord, audio_path: Path, processor: ChunkProcessor
) -> None:
    """
    Shared tail of both job pipelines: ffprobe-validate + chunk the audio
    (via `extract_and_chunk`, which raises on a corrupt/invalid file -- that
    propagates up to the caller's `except Exception` and marks `failed`),
    record the resulting chunks, then process them.
    """
    source_dir = DATA_ROOT / str(source.id)
    source.status = SourceStatus.EXTRACTING_AUDIO
    session.commit()

    chunks = extract_and_chunk(audio_path, source_dir / "chunks")

    records = [
        ChunkRecord(
            source_id=source.id,
            chunk_index=index,
            status=ChunkStatus.PENDING,
            attempt_count=0,
            audio_path=str(chunk.path),
            start_time=chunk.start_seconds,
            end_time=chunk.end_seconds,
        )
        for index, chunk in enumerate(chunks)
    ]
    session.add_all(records)

    # Uploads have no probed duration (specs/005); the last chunk ends at the end of the audio.
    if source.duration_seconds is None:
        source.duration_seconds = chunks[-1].end_seconds
    source.status = SourceStatus.SEGMENTING
    session.commit()

    process_chunks(session, records, processor=processor, executor_factory=CHUNK_EXECUTOR_FACTORY)
    finalize_source(session, source)


def _recognize_local_candidates(
    session: Session, recognizer: Recognizer, chunks: list[ChunkRecord], candidates: list[TrackRecord]
) -> None:
    windows = [
        (Path(chunk.audio_path), start, end)
        for chunk in chunks
        if chunk.status is ChunkStatus.DONE
        and (start := chunk.start_time) is not None
        and (end := chunk.end_time) is not None
    ]
    for track in candidates:
        selected = next(
            (
                (audio, track.start_time - start)
                for audio, start, end in windows
                if start <= track.start_time
                and track.start_time + RECOGNITION_WINDOW_SECONDS <= end
                and audio.is_file()
            ),
            None,
        )
        if selected is None:
            continue
        try:
            match = recognizer(*selected)
        except Exception:
            logger.warning("Local recognition failed for track %d", track.id, exc_info=True)
            continue
        if isinstance(match, list):
            save_track_suggestions(session, track, match)
        elif match is not None:
            track.title, track.artist = match
            track.confidence = None
            track.method = TrackMethod.EMBEDDING


def finalize_source(session: Session, source: SourceRecord) -> None:
    """
    Merge the job's segments and remake its track candidates (specs/015), decide its terminal status from
    its chunks (specs/002) and commit all of that at once, then drop its audio (specs/004). If anything
    before the commit fails nothing changes, so the restart reprocessing (specs/003) redoes it whole.
    """
    spans = merge_stored_segments(session, source.id)
    candidates = replace_candidate_tracks(session, source.id, candidate_spans(spans))
    chunks = session.query(ChunkRecord).filter_by(source_id=source.id).order_by(ChunkRecord.chunk_index).all()
    if LOCAL_RECOGNIZER is not None:
        _recognize_local_candidates(session, LOCAL_RECOGNIZER, chunks, candidates)
    statuses = [chunk.status for chunk in chunks]
    if ChunkStatus.FAILED not in statuses:
        source.status = SourceStatus.DONE
    elif ChunkStatus.DONE in statuses:
        source.status = SourceStatus.PARTIAL
    else:
        source.status = SourceStatus.FAILED
    notify_job_finished(session, source)
    windows = [
        (Path(chunk.audio_path), start, end)
        for chunk in chunks
        if (start := chunk.start_time) is not None and (end := chunk.end_time) is not None
    ]
    if windows and len(windows) == len(chunks) and all(path.is_file() for path, _, _ in windows):
        try:
            values = stitch_loudness(windows)
        except Exception:
            logger.warning("Loudness failed for source %d", source.id, exc_info=True)
        else:
            session.merge(SourceLoudnessRecord(source_id=source.id, values=values))
    session.commit()
    remove_source_dir(source.id)


def remove_source_dir(source_id: int) -> None:
    """
    Delete the job's audio (download/upload + chunks) once it is terminal
    (specs/004). Already gone is fine; any other error propagates -- a
    logged failure beats audio silently left on disk.
    """
    with suppress(FileNotFoundError):
        shutil.rmtree(DATA_ROOT / str(source_id))


def process_youtube_job(
    session: Session, source_id: int, url: str, *, processor: ChunkProcessor = stub_processor
) -> None:
    source = _get_source_or_raise(session, source_id)

    try:
        source.status = SourceStatus.DOWNLOADING
        session.commit()

        source_dir = DATA_ROOT / str(source_id)
        audio_path = retry_with_backoff(
            lambda: download_youtube_audio(url, source_dir / "download"),
            max_attempts=DOWNLOAD_MAX_ATTEMPTS,
            retryable_exceptions=(TransientError,),
        )

        _extract_chunks_and_finish(session, source, audio_path, processor)
    except Exception:
        source.status = SourceStatus.FAILED
        notify_job_finished(session, source)
        session.commit()
        remove_source_dir(source_id)
        raise


def run_youtube_job(source_id: int, url: str, *, processor: ChunkProcessor = stub_processor) -> None:
    """Entry point for `BackgroundTasks` -- wires its own DB session."""
    with SessionLocal() as session:
        process_youtube_job(session, source_id, url, processor=processor)


def process_upload_job(
    session: Session, source_id: int, uploaded_path: str | Path, *, processor: ChunkProcessor = stub_processor
) -> None:
    """
    Same as `process_youtube_job` but for a file the user already uploaded
    -- there's no download step, so this goes straight to chunking. A
    corrupt upload is still caught: `extract_and_chunk` ffprobes it first
    and raises, which this marks as `failed`.
    """
    source = _get_source_or_raise(session, source_id)

    try:
        _extract_chunks_and_finish(session, source, Path(uploaded_path), processor)
    except Exception:
        source.status = SourceStatus.FAILED
        notify_job_finished(session, source)
        session.commit()
        remove_source_dir(source_id)
        raise


def run_upload_job(
    source_id: int, uploaded_path: str | Path, *, processor: ChunkProcessor = stub_processor
) -> None:
    """Entry point for `BackgroundTasks` -- wires its own DB session."""
    with SessionLocal() as session:
        process_upload_job(session, source_id, uploaded_path, processor=processor)
