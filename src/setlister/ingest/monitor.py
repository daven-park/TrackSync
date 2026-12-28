import datetime
import logging
import signal
import subprocess
import threading
import time
from collections.abc import Callable
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from setlister.db.database import SessionLocal
from setlister.db.models import (
    MonitorStopReason,
    NotificationKind,
    NotificationRecord,
    SegmentLabel,
    SourceRecord,
    SourceStatus,
    StreamMonitorRecord,
)
from setlister.ingest import pipeline
from setlister.ingest.analysis_queue import analyses
from setlister.ingest.ffmpeg import probe_duration
from setlister.ingest.live import (
    CHECK_SECONDS,
    MAX_RECORDING_SECONDS,
    POLL_SECONDS,
    extract_window,
    recorder_command,
)
from setlister.ingest.notifications import notify_job_finished
from setlister.ingest.orchestrator import ChunkProcessor, configured_processor

logger = logging.getLogger(__name__)


def live_path(source_id: int) -> Path:
    """<data root>/<id>/live/live.ts"""
    return pipeline.DATA_ROOT / str(source_id) / "live" / "live.ts"


def check_window(
    session: Session,
    source: SourceRecord,
    monitor: StreamMonitorRecord,
    recording: Path,
    start: float,
    end: float,
    processor: ChunkProcessor,
) -> None:
    window = recording.parent / "window.wav"
    try:
        extract_window(recording, start, end - start, window)
        singing = [span for span in processor(str(window)) if span.label == SegmentLabel.SINGING]
    except Exception:
        logger.exception("Could not check the recording window for source %s", source.id)
        return
    finally:
        window.unlink(missing_ok=True)

    if singing:
        monitor.detected_segments += len(singing)
        monitor.last_detected_seconds = start + max(span.start for span in singing)
        session.add(
            NotificationRecord(user_id=source.user_id, source_id=source.id, kind=NotificationKind.STREAM_SONG)
        )
    session.commit()


def finish_monitor(
    session: Session,
    source: SourceRecord,
    monitor: StreamMonitorRecord,
    reason: MonitorStopReason,
    processor: ChunkProcessor,
    *,
    timer_factory: Callable[[], pipeline.AnalysisTimer | None] | None = None,
) -> None:
    monitor.stop_reason = reason
    monitor.ended_at = datetime.datetime.now(datetime.UTC)
    recording = live_path(source.id)
    if not recording.exists() or recording.stat().st_size == 0:
        source.status = SourceStatus.FAILED
        notify_job_finished(session, source)
        session.commit()
        pipeline.remove_source_dir(source.id)
        return

    source_id = source.id
    source.status = SourceStatus.QUEUED
    session.commit()
    timer = None if timer_factory is None else timer_factory()
    try:
        if timer is None:
            analyses.submit(
                pipeline.process_upload_job, session, source_id, recording, processor=processor
            ).result()
        else:
            analyses.submit(
                pipeline.process_upload_job,
                session,
                source_id,
                recording,
                processor=processor,
                timer=timer,
            ).result()
    except Exception:
        logger.exception("Could not analyse the recording for source %s", source.id)


# Windows targets CTRL_BREAK_EVENT at a process group. Keep the server outside that group.
_RECORDER_GROUP: int = getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
_RECORDER_STOP: int = getattr(signal, "CTRL_BREAK_EVENT", signal.SIGINT)


def _start_recorder(command: list[str]) -> subprocess.Popen[bytes]:
    return subprocess.Popen(command, creationflags=_RECORDER_GROUP)


def run_monitor(
    source_id: int,
    url: str,
    *,
    processor: ChunkProcessor,
    popen: Callable[[list[str]], subprocess.Popen[bytes]] = _start_recorder,
    clock: Callable[[], float] = time.monotonic,
    sleep: Callable[[float], None] = time.sleep,
) -> None:
    # ponytail: One recording occupies a BackgroundTasks thread for up to eight hours.
    # One per user is acceptable for now; more concurrency needs a dedicated worker.
    with SessionLocal() as session:
        source = session.get_one(SourceRecord, source_id)
        monitor = session.get_one(StreamMonitorRecord, source_id)
        recording = live_path(source_id)
        try:
            recording.parent.mkdir(parents=True, exist_ok=True)
        except OSError:
            logger.exception("Could not prepare recording storage for source %s", source_id)
            monitor.stop_reason = MonitorStopReason.INTERRUPTED
            monitor.ended_at = datetime.datetime.now(datetime.UTC)
            source.status = SourceStatus.FAILED
            notify_job_finished(session, source)
            session.commit()
            return
        # The loop explicitly refreshes stop_requested on each iteration.
        session.expire_on_commit = False
        process: subprocess.Popen[bytes] | None = None
        try:
            process = popen(recorder_command(url, recording))
            started = last_check = clock()
            checked = 0.0
            while True:
                if process.poll() is not None:
                    reason = MonitorStopReason.ENDED
                    break
                session.refresh(monitor)
                if monitor.stop_requested:
                    reason = MonitorStopReason.STOPPED
                    break
                if clock() - started >= MAX_RECORDING_SECONDS:
                    reason = MonitorStopReason.LIMIT
                    break
                if clock() - last_check >= CHECK_SECONDS:
                    try:
                        recorded = probe_duration(recording)
                    except Exception:
                        logger.exception("Could not read recording duration for source %s", source_id)
                    else:
                        if recorded > checked:
                            check_window(session, source, monitor, recording, checked, recorded, processor)
                            checked = recorded
                    last_check = clock()
                # Do not reserve a pool connection for the lifetime of the recording.
                session.commit()
                sleep(POLL_SECONDS)
            if reason != MonitorStopReason.ENDED:
                process.send_signal(_RECORDER_STOP)
                try:
                    process.wait(timeout=30)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait()
        except Exception:
            logger.exception("Could not monitor the recording for source %s", source_id)
            if process is not None and process.poll() is None:
                process.kill()
                process.wait()
            session.rollback()
            reason = MonitorStopReason.INTERRUPTED
        session.expire_on_commit = True
        if pipeline.ANALYSIS_HOOKS is None:
            finish_monitor(session, source, monitor, reason, processor)
        else:
            finish_monitor(
                session, source, monitor, reason, processor, timer_factory=pipeline.fresh_analysis_timer
            )


def recover_monitors(session: Session) -> list[int]:
    source_ids: list[int] = []
    sources = session.scalars(
        select(SourceRecord).where(SourceRecord.status == SourceStatus.RECORDING).order_by(SourceRecord.id)
    )
    for source in sources:
        if session.get(StreamMonitorRecord, source.id) is None:
            source.status = SourceStatus.FAILED
        else:
            source_ids.append(source.id)
    session.commit()
    return source_ids


def recover_monitors_on_startup() -> threading.Thread:
    with SessionLocal() as session:
        source_ids = recover_monitors(session)

    def finish_in_background() -> None:
        with SessionLocal() as session:
            for source_id in source_ids:
                source = session.get_one(SourceRecord, source_id)
                monitor = session.get_one(StreamMonitorRecord, source_id)
                finish_monitor(
                    session, source, monitor, MonitorStopReason.INTERRUPTED, configured_processor()
                )

    thread = threading.Thread(target=finish_in_background, daemon=True)
    thread.start()
    return thread
