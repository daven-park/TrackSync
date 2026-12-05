import logging
from pathlib import Path

from sqlalchemy.orm import Session

from setlister.db.models import (
    NotificationKind,
    NotificationRecord,
    SegmentLabel,
    SourceRecord,
    StreamMonitorRecord,
)
from setlister.ingest import pipeline
from setlister.ingest.live import extract_window
from setlister.ingest.orchestrator import ChunkProcessor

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
