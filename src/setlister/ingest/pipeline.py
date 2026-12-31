"""
Background orchestration for a submitted Source: get its audio onto disk
(via download or a prior upload) -> chunk -> record chunks -> process chunks
-> update Source status (specs/001 ING-4/5, specs/002).
"""

from __future__ import annotations

import logging
import math
import os
import shutil
import threading
import time
from collections.abc import Callable
from concurrent.futures import Executor, Future, ProcessPoolExecutor
from contextlib import suppress
from dataclasses import dataclass
from functools import partial
from pathlib import Path
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StrictFloat, StrictInt
from sqlalchemy import select
from sqlalchemy.orm import Session

from setlister.catalog.models import Song
from setlister.db.database import SessionLocal
from setlister.db.models import (
    ChunkRecord,
    ChunkStatus,
    SegmentRecord,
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
from setlister.ingest.youtube import BOT_CHECK_COOLDOWN, BotCheckError, download_youtube_audio
from setlister.recognition.candidates import (
    RecognitionMode,
    RecognitionStats,
    SkipReason,
    combine_stats,
    recognize_candidates,
)
from setlister.recognition.runtime import RecognitionRuntime, RuntimeReport, RuntimeStatus
from setlister.segmentation.spans import SegmentSpan, candidate_spans
from setlister.segmentation.store import merge_stored_segments
from setlister.tracklist.service import replace_candidate_tracks, save_track_suggestions

DOWNLOAD_MAX_ATTEMPTS = 3
DOWNLOAD_BACKOFF_SECONDS = 30.0
RECOGNITION_WINDOW_SECONDS = 20.0
type Recognizer = Callable[[Path, float], tuple[str, str] | list[Song] | None]
# The separate loopback launcher installs the recognizer before the application starts.
LOCAL_RECOGNIZER: Recognizer | None = None
SONG_RECOGNITION: RecognitionRuntime | None = None
logger = logging.getLogger(__name__)


EpochMs = Annotated[StrictInt, Field(ge=0)]
Seconds = Annotated[StrictFloat, Field(ge=0, allow_inf_nan=False)]


class AnalysisTiming(BaseModel):
    """What one fresh analysis measured while it ran (specs/111) -- times, counts, settings and spans only."""

    model_config = ConfigDict(frozen=True, extra="forbid", hide_input_in_errors=True)

    download_started_ms: EpochMs | None = None  # DOWNLOADING 커밋 직후(YouTube만)
    extract_started_ms: EpochMs | None = None  # EXTRACTING_AUDIO 커밋 직후
    segmenting_started_ms: EpochMs | None = None  # SEGMENTING 커밋 직후
    finalize_started_ms: EpochMs | None = None  # finalize_source 진입
    terminal_ms: EpochMs | None = None  # 마지막 종료 상태 커밋 직후, 오디오 삭제 전
    chunk_wall_seconds: tuple[Seconds, ...] | None = None  # 제출 순서, 모든 청크 결과가 왔을 때만
    chunk_seconds: Seconds | None = None  # extract_and_chunk에 넘긴 값(청크를 만든 뒤)
    chunk_overlap_seconds: Seconds | None = None
    chunk_workers: Annotated[StrictInt, Field(ge=1)] | None = None  # 운영 풀 팩토리일 때만
    classifier: str | None = None  # 처리 함수의 f"{__module__}.{__qualname__}"
    classifier_is_stub: bool | None = None  # processor is stub_processor
    pre_merge: tuple[SegmentSpan, ...] | None = None  # finalize_source 병합 직전 구간 행
    resource_supported: bool = False  # 측정기 생성 인자 그대로
    children_cpu_seconds: Seconds | None = None  # 둘은 함께 값이거나 함께 None
    children_max_rss_mib: Seconds | None = None
    recognition_stats: RecognitionStats | None = None
    recognition_runtime: RuntimeReport | None = None


type AnalysisStarted = Callable[[int, int], None]  # (source_id, started_ms) 첫 단계 커밋 직후
type AnalysisProgress = Callable[[int, int, int], None]  # (source_id, chunks_done, at_ms) 청크 결과 커밋 직후
type AnalysisFinished = Callable[[int, AnalysisTiming], None]  # (source_id, timing) 종료 커밋·오디오 삭제 뒤


class ChildUsage(BaseModel):  # T4
    model_config = ConfigDict(frozen=True, extra="forbid", hide_input_in_errors=True)

    cpu_seconds: Seconds  # 회수된 자식의 user + system CPU 누적 초
    max_rss_kib: Annotated[StrictInt, Field(ge=0)]  # 회수된 자식 중 최대 RSS, KiB(Linux ru_maxrss 단위)


type ChildUsageReader = Callable[[], ChildUsage]


def utc_now_ms() -> int:
    """UTC epoch milliseconds from an integer clock (102 *_ms)."""
    return time.time_ns() // 1_000_000


def _read_pre_merge(session: Session, source_id: int) -> tuple[SegmentSpan, ...]:
    with session.no_autoflush:
        rows = session.execute(
            select(
                SegmentRecord.start_time,
                SegmentRecord.end_time,
                SegmentRecord.label,
                SegmentRecord.confidence,
                SegmentRecord.model,
            )
            .where(SegmentRecord.source_id == source_id)
            .order_by(SegmentRecord.start_time, SegmentRecord.id)
        ).all()
    return tuple(
        SegmentSpan(start=r.start_time, end=r.end_time, label=r.label, confidence=r.confidence, model=r.model)
        for r in rows
    )


class AnalysisTimer:
    """Measures one fresh analysis (specs/111). It only records: no failure of its own reaches the job."""

    def __init__(
        self,
        *,
        wall_ms: Callable[[], int] = utc_now_ms,
        monotonic_ns: Callable[[], int] = time.monotonic_ns,
        children_usage: ChildUsageReader | None = None,  # T4. 111 제품 코드는 넘기지 않는다
        resource_supported: bool = False,
        hooks: AnalysisHooks | None = None,
    ) -> None:
        self._hooks = hooks
        self._audio_removed = False
        self._finished = False
        self._stage_seen = False
        self._registered = 0
        self._done = 0
        self._lock = threading.Lock()
        self._wall_ms = wall_ms
        self._monotonic_ns = monotonic_ns
        self._children_usage = children_usage
        self._source_id: int | None = None
        self._classifier: str | None = None
        self._classifier_is_stub: bool | None = None
        self._times: dict[str, int] = {}
        self._chunk_seconds: float | None = None
        self._chunk_overlap_seconds: float | None = None
        self._chunk_workers: int | None = None
        self._submitted: int | None = None
        self._pre_merge_spans: tuple[SegmentSpan, ...] | None = None
        self._walls: dict[int, float] = {}
        self._resource_supported = resource_supported
        self._shared = False
        self._start_usage: ChildUsage | None = None
        self._end_usage: ChildUsage | None = None
        self._recognition_stats: RecognitionStats | None = None
        self._recognition_runtime: RuntimeReport | None = None

    def timing(self) -> AnalysisTiming:
        with self._lock:
            walls = None
            if self._submitted == len(self._walls):
                walls = tuple(self._walls[i] for i in range(len(self._walls)))
            start, end = self._start_usage, self._end_usage
            cpu = rss = None
            if (
                not self._shared
                and start is not None
                and end is not None
                and end.cpu_seconds >= start.cpu_seconds
                and end.max_rss_kib > start.max_rss_kib
            ):
                cpu = end.cpu_seconds - start.cpu_seconds
                rss = end.max_rss_kib / 1024
            return AnalysisTiming(
                children_cpu_seconds=cpu,
                children_max_rss_mib=rss,
                pre_merge=self._pre_merge_spans,
                chunk_seconds=self._chunk_seconds,
                chunk_overlap_seconds=self._chunk_overlap_seconds,
                chunk_workers=self._chunk_workers,
                chunk_wall_seconds=walls,
                download_started_ms=self._times.get("download"),
                extract_started_ms=self._times.get("extract"),
                segmenting_started_ms=self._times.get("segmenting"),
                finalize_started_ms=self._times.get("finalize"),
                terminal_ms=self._times.get("terminal"),
                classifier=self._classifier,
                classifier_is_stub=self._classifier_is_stub,
                resource_supported=self._resource_supported,
                recognition_stats=self._recognition_stats,
                recognition_runtime=self._recognition_runtime,
            )

    def _recognition(self, stats: RecognitionStats, report: RuntimeReport | None) -> None:
        try:
            with self._lock:
                self._recognition_stats = stats
                self._recognition_runtime = report
        except Exception as error:
            logger.warning("Analysis recognition timing skipped: %s", type(error).__name__)

    def _begin(self, source_id: int, processor: ChunkProcessor) -> None:
        with self._lock:
            self._source_id = source_id
            self._classifier_is_stub = processor is stub_processor
            try:
                module = getattr(processor, "__module__", None)
                qualname = getattr(processor, "__qualname__", None)
                if isinstance(module, str) and isinstance(qualname, str):
                    self._classifier = f"{module}.{qualname}"
            except Exception:
                logger.warning("Analysis timing skipped %s for source %s", "begin", source_id)

        usage = self._read_usage()
        with self._lock:
            self._start_usage = usage

    def _read_usage(self) -> ChildUsage | None:
        if self._resource_supported and self._children_usage is not None:
            try:
                return self._children_usage()
            except Exception:
                logger.warning("Analysis timing skipped %s for source %s", "resource", self._source_id)
        return None

    def _stage(self, name: Literal["download", "extract", "segmenting", "finalize"]) -> None:
        with self._lock:
            first = not self._stage_seen
            self._stage_seen = True
            hooks, source_id = self._hooks, self._source_id
        value = self._record_time(name)
        if first and hooks is not None and source_id is not None and value is not None:
            try:
                hooks.started(source_id, value)
            except Exception:
                logger.warning("Analysis hook skipped %s for source %s", "started", source_id)

    def _chunks_committed(self) -> None:
        with self._lock:
            hooks, source_id = self._hooks, self._source_id
            if hooks is None or source_id is None or self._submitted != self._registered:
                return
            done = self._done
        try:
            value = self._wall_ms()
        except Exception:
            logger.warning("Analysis timing skipped %s for source %s", "progress", source_id)
            return
        try:
            hooks.progress(source_id, done, value)
        except Exception:
            logger.warning("Analysis hook skipped %s for source %s", "progress", source_id)

    def _cleaned(self) -> None:
        with self._lock:
            self._audio_removed = True

    def _finish(self) -> None:
        with self._lock:
            hooks = self._hooks
            source_id = self._source_id
            if hooks is None or source_id is None or not self._audio_removed or self._finished:
                return
            self._finished = True

        try:
            timing = self.timing()
            hooks.finished(source_id, timing)
        except Exception:
            logger.warning("Analysis hook skipped %s for source %s", "finished", source_id)

    def _terminal(self) -> None:
        self._record_time("terminal")
        usage = self._read_usage()
        with self._lock:
            self._end_usage = usage

    def _record_time(self, step: str) -> int | None:
        # An injected clock can wait for another analysis to enter the ledger.
        try:
            value = self._wall_ms()
        except Exception:
            with self._lock:
                self._times.pop(step, None)
            logger.warning("Analysis timing skipped %s for source %s", step, self._source_id)
            return None
        else:
            with self._lock:
                self._times[step] = value
            return value

    def _pre_merge(self, session: Session, source_id: int) -> None:
        try:
            spans = _read_pre_merge(session, source_id)
        except Exception:
            spans = None
            logger.warning("Analysis timing skipped %s for source %s", "pre_merge", source_id)
        with self._lock:
            self._pre_merge_spans = spans

    def _chunk_settings(self, seconds: int, overlap: int) -> None:
        with self._lock:
            try:
                self._chunk_seconds, self._chunk_overlap_seconds = float(seconds), float(overlap)
            except Exception:
                logger.warning("Analysis timing skipped %s for source %s", "chunk_settings", self._source_id)

    def _executor_factory(self, factory: Callable[[], Executor]) -> Callable[[], Executor]:
        with self._lock:
            try:
                self._chunk_workers = (
                    MAX_CHUNK_WORKERS if factory is _PRODUCTION_CHUNK_EXECUTOR_FACTORY else None
                )
                self._submitted = 0
                return lambda: _TimedExecutor(factory(), self)
            except Exception:
                logger.warning("Analysis timing skipped %s for source %s", "executor", self._source_id)
                return factory


@dataclass(frozen=True, slots=True, kw_only=True)
class AnalysisHooks:
    """Where a fresh analysis tells the outside it started, progressed and finished (specs/112).

    Off unless installed.
    """

    started: AnalysisStarted
    progress: AnalysisProgress
    finished: AnalysisFinished


# A separate launcher installs the hooks before the application starts (specs/112 F2);
# nothing in the tree does.
ANALYSIS_HOOKS: AnalysisHooks | None = None


def fresh_analysis_timer() -> AnalysisTimer | None:
    """A timer for a new analysis when hooks are installed, read once here (specs/112 R2)."""
    hooks = ANALYSIS_HOOKS
    return None if hooks is None else AnalysisTimer(hooks=hooks)


class _ActivityLedger:
    """Analyses running in this process, so a children-rusage delta shared with another one is dropped."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._active: dict[int, AnalysisTimer | None] = {}
        self._next = 0

    def enter(self, timer: AnalysisTimer | None) -> int:
        with self._lock:
            self._next += 1
            self._active[self._next] = timer
            if len(self._active) > 1:
                for active in self._active.values():
                    if active is not None:
                        with active._lock:
                            active._shared = True
            return self._next

    def leave(self, token: int) -> None:
        with self._lock:
            del self._active[token]


_ACTIVITY = _ActivityLedger()


class _TimedExecutor(Executor):
    def __init__(self, inner: Executor, timer: AnalysisTimer) -> None:
        self._inner = inner
        self._timer = timer

    def submit[**P, T](self, fn: Callable[P, T], /, *args: P.args, **kwargs: P.kwargs) -> Future[T]:
        timer = self._timer
        try:
            start = timer._monotonic_ns()
        except Exception:
            start = None
            logger.warning("Analysis timing skipped %s for source %s", "chunk_wall", timer._source_id)

        future = self._inner.submit(fn, *args, **kwargs)
        with timer._lock:
            index = timer._submitted or 0
            timer._submitted = index + 1

        def finished(result: Future[T]) -> None:
            if start is not None:
                try:
                    seconds = (timer._monotonic_ns() - start) / 1e9
                    with timer._lock:
                        timer._walls[index] = seconds
                except Exception:
                    logger.warning("Analysis timing skipped %s for source %s", "chunk_wall", timer._source_id)
            try:
                if not result.cancelled() and result.exception() is None:
                    with timer._lock:
                        timer._done += 1
            except Exception:
                logger.warning("Analysis timing skipped %s for source %s", "chunk_wall", timer._source_id)

        try:
            future.add_done_callback(finished)
            with timer._lock:
                timer._registered += 1
        except Exception:
            logger.warning("Analysis timing skipped %s for source %s", "chunk_wall", timer._source_id)
        return future

    def shutdown(self, wait: bool = True, *, cancel_futures: bool = False) -> None:
        self._inner.shutdown(wait, cancel_futures=cancel_futures)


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
_PRODUCTION_CHUNK_EXECUTOR_FACTORY = CHUNK_EXECUTOR_FACTORY
CHUNK_SECONDS = 600
CHUNK_OVERLAP_SECONDS = 15


def _get_source_or_raise(session: Session, source_id: int) -> SourceRecord:
    source = session.get(SourceRecord, source_id)
    if source is None:
        raise ValueError(f"no SourceRecord with id {source_id}")
    return source


def _extract_chunks_and_finish(
    session: Session,
    source: SourceRecord,
    audio_path: Path,
    processor: ChunkProcessor,
    timer: AnalysisTimer | None,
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
    if timer is not None:
        timer._stage("extract")

    if timer is None:
        chunks = extract_and_chunk(audio_path, source_dir / "chunks")
    else:
        chunks = extract_and_chunk(
            audio_path,
            source_dir / "chunks",
            chunk_seconds=CHUNK_SECONDS,
            overlap_seconds=CHUNK_OVERLAP_SECONDS,
        )
        timer._chunk_settings(CHUNK_SECONDS, CHUNK_OVERLAP_SECONDS)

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
    if timer is not None:
        timer._stage("segmenting")

    process_chunks(
        session,
        records,
        processor=processor,
        executor_factory=CHUNK_EXECUTOR_FACTORY
        if timer is None
        else timer._executor_factory(CHUNK_EXECUTOR_FACTORY),
    )
    if timer is not None:
        timer._chunks_committed()
    finalize_source(session, source, timer=timer)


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


def _suggest_songs(
    session: Session,
    source_id: int,
    runtime: RecognitionRuntime,
    chunks: list[ChunkRecord],
    candidates: list[TrackRecord],
) -> RecognitionStats:
    stats: list[RecognitionStats] = []
    top_k = 3
    try:
        prepared = runtime.prepare()
        top_k = prepared.policy.top_k
        if prepared.ranker is not None:
            for track in candidates:
                stats.append(recognize_candidates(session, prepared.ranker, prepared.policy, chunks, [track]))
                session.commit()
    except Exception as error:
        session.rollback()
        logger.warning("Song suggestions stopped for source %d: %s", source_id, type(error).__name__)
    combined = combine_stats(stats, candidates=len(candidates), top_k=top_k)
    if combined.mode is RecognitionMode.SUGGEST and combined.candidates > 0:
        logger.info(
            "Song suggestions for source %d: %d candidates, %d ranked, "
            "skipped %d no_window / %d empty / %d failed, %d windows, inference %.1fs",
            source_id,
            combined.candidates,
            combined.ranked,
            combined.skipped[SkipReason.NO_WINDOW],
            combined.skipped[SkipReason.EMPTY],
            combined.skipped[SkipReason.FAILED],
            len(combined.window_seconds or []),
            math.fsum(combined.window_seconds or []),
        )
    return combined


def finalize_source(session: Session, source: SourceRecord, *, timer: AnalysisTimer | None = None) -> None:
    """
    Merge the job's segments and remake its track candidates (specs/015), decide its terminal status from
    its chunks (specs/002), then drop its audio (specs/004). Service suggestions commit intermediate
    candidates without marking the job finished, so restart recovery can still remake them (specs/122).
    """
    token = _ACTIVITY.enter(None) if timer is None else None
    try:
        if timer is not None:
            timer._stage("finalize")
            timer._pre_merge(session, source.id)
        spans = merge_stored_segments(session, source.id)
        candidates = replace_candidate_tracks(session, source.id, candidate_spans(spans))
        chunks = (
            session.query(ChunkRecord).filter_by(source_id=source.id).order_by(ChunkRecord.chunk_index).all()
        )
        if LOCAL_RECOGNIZER is not None:
            _recognize_local_candidates(session, LOCAL_RECOGNIZER, chunks, candidates)
        else:
            runtime = SONG_RECOGNITION
            stats = combine_stats([], candidates=len(candidates), top_k=3)
            if runtime is not None and runtime.status in (RuntimeStatus.PENDING, RuntimeStatus.READY):
                # Release the SQLite write lock before loading the model or scoring audio.
                session.commit()
                stats = _suggest_songs(session, source.id, runtime, chunks, candidates)
            if timer is not None:
                timer._recognition(stats, None if runtime is None else runtime.report())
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
        if timer is not None:
            timer._terminal()
        remove_source_dir(source.id)
        if timer is not None:
            timer._cleaned()
    finally:
        if token is not None:
            _ACTIVITY.leave(token)


def remove_source_dir(source_id: int) -> None:
    """
    Delete the job's audio (download/upload + chunks) once it is terminal
    (specs/004). Already gone is fine; any other error propagates -- a
    logged failure beats audio silently left on disk.
    """
    with suppress(FileNotFoundError):
        shutil.rmtree(DATA_ROOT / str(source_id))


def _log_download_retry(attempt: int, error: Exception) -> None:
    prefix, _, category = str(error).partition(": ")
    if prefix != "yt-dlp failed to download" or category not in {"access", "network", "timeout"}:
        category = "unknown"
    logger.warning(
        "YouTube download: %s, retry %d/%d in %.0fs",
        category,
        attempt,
        DOWNLOAD_MAX_ATTEMPTS,
        DOWNLOAD_BACKOFF_SECONDS,
    )


def process_youtube_job(
    session: Session,
    source_id: int,
    url: str,
    *,
    processor: ChunkProcessor = stub_processor,
    timer: AnalysisTimer | None = None,
) -> None:
    source = _get_source_or_raise(session, source_id)
    token = _ACTIVITY.enter(timer)
    try:
        if timer is not None:
            timer._begin(source_id, processor)

        try:
            source.status = SourceStatus.DOWNLOADING
            session.commit()
            if timer is not None:
                timer._stage("download")

            source_dir = DATA_ROOT / str(source_id)
            max_attempts = DOWNLOAD_MAX_ATTEMPTS if BOT_CHECK_COOLDOWN.retries_allowed() else 1
            try:
                audio_path = retry_with_backoff(
                    lambda: download_youtube_audio(url, source_dir / "download"),
                    max_attempts=max_attempts,
                    retryable_exceptions=(TransientError,),
                    backoff_seconds=DOWNLOAD_BACKOFF_SECONDS,
                    on_retry=_log_download_retry,
                )
            except BotCheckError:
                if max_attempts > 1:
                    BOT_CHECK_COOLDOWN.exhausted()
                raise

            _extract_chunks_and_finish(session, source, audio_path, processor, timer)
        except Exception:
            source.status = SourceStatus.FAILED
            notify_job_finished(session, source)
            session.commit()
            if timer is not None:
                timer._terminal()
            remove_source_dir(source_id)
            if timer is not None:
                timer._cleaned()
            raise
    finally:
        _ACTIVITY.leave(token)
        if timer is not None:
            timer._finish()


def run_youtube_job(source_id: int, url: str, *, processor: ChunkProcessor = stub_processor) -> None:
    """Entry point for `BackgroundTasks` -- wires its own DB session."""
    timer = fresh_analysis_timer()
    try:
        with SessionLocal() as session:
            if timer is None:
                process_youtube_job(session, source_id, url, processor=processor)
            else:
                process_youtube_job(session, source_id, url, processor=processor, timer=timer)
    except Exception as exc:
        logger.warning("Analysis failed for source %d: %s", source_id, type(exc).__name__)


def process_upload_job(
    session: Session,
    source_id: int,
    uploaded_path: str | Path,
    *,
    processor: ChunkProcessor = stub_processor,
    timer: AnalysisTimer | None = None,
) -> None:
    """
    Same as `process_youtube_job` but for a file the user already uploaded
    -- there's no download step, so this goes straight to chunking. A
    corrupt upload is still caught: `extract_and_chunk` ffprobes it first
    and raises, which this marks as `failed`.
    """
    source = _get_source_or_raise(session, source_id)
    token = _ACTIVITY.enter(timer)
    try:
        if timer is not None:
            timer._begin(source_id, processor)

        try:
            _extract_chunks_and_finish(session, source, Path(uploaded_path), processor, timer)
        except Exception:
            source.status = SourceStatus.FAILED
            notify_job_finished(session, source)
            session.commit()
            if timer is not None:
                timer._terminal()
            remove_source_dir(source_id)
            if timer is not None:
                timer._cleaned()
            raise
    finally:
        _ACTIVITY.leave(token)
        if timer is not None:
            timer._finish()


def run_upload_job(
    source_id: int, uploaded_path: str | Path, *, processor: ChunkProcessor = stub_processor
) -> None:
    """Entry point for `BackgroundTasks` -- wires its own DB session."""
    timer = fresh_analysis_timer()
    try:
        with SessionLocal() as session:
            if timer is None:
                process_upload_job(session, source_id, uploaded_path, processor=processor)
            else:
                process_upload_job(session, source_id, uploaded_path, processor=processor, timer=timer)
    except Exception as exc:
        logger.warning("Analysis failed for source %d: %s", source_id, type(exc).__name__)
