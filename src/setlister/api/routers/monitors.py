from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from setlister.api.auth import require_verified_user
from setlister.api.schemas import MonitorOut, MonitorStartIn
from setlister.db.database import get_db
from setlister.db.models import Platform, SourceRecord, SourceStatus, StreamMonitorRecord, UserRecord
from setlister.ingest.live import MAX_RECORDING_SECONDS, LiveProbeError, probe_live
from setlister.ingest.monitor import run_monitor
from setlister.ingest.orchestrator import configured_processor
from setlister.ingest.youtube_url import canonical_playback_url

router = APIRouter(prefix="/monitors", tags=["monitors"])


@router.post("", response_model=MonitorOut, status_code=201)
def start_monitor(
    body: MonitorStartIn,
    background_tasks: BackgroundTasks,
    user: UserRecord = Depends(require_verified_user),
    db: Session = Depends(get_db),
) -> MonitorOut:
    processor = configured_processor()
    if not body.consent:
        raise HTTPException(status_code=422, detail="consent is required")
    try:
        url = canonical_playback_url(body.url)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail="invalid YouTube URL") from exc
    if url is None:
        raise HTTPException(status_code=422, detail="invalid YouTube URL")
    recording = db.scalar(
        select(SourceRecord.id).where(
            SourceRecord.user_id == user.id, SourceRecord.status == SourceStatus.RECORDING
        )
    )
    if recording is not None:
        raise HTTPException(status_code=409, detail="a monitor is already recording")
    try:
        probe = probe_live(url)
    except LiveProbeError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    source = SourceRecord(
        user_id=user.id,
        status=SourceStatus.RECORDING,
        platform=Platform.YOUTUBE,
        source_url=url,
        title=probe.title,
        channel_name=probe.channel_name,
        thumbnail_url=probe.thumbnail_url,
    )
    db.add(source)
    db.flush()
    monitor = StreamMonitorRecord(source_id=source.id, user_id=user.id)
    db.add(monitor)
    db.commit()
    db.refresh(source)
    db.refresh(monitor)
    background_tasks.add_task(run_monitor, source.id, url, processor=processor)
    return MonitorOut(
        jobId=source.id,
        url=url,
        title=source.title,
        channelName=source.channel_name,
        thumbnailUrl=source.thumbnail_url,
        status=source.status,
        startedAt=source.created_at,
        endedAt=monitor.ended_at,
        stopReason=monitor.stop_reason,
        detectedSegments=monitor.detected_segments,
        lastDetectedSeconds=monitor.last_detected_seconds,
        maxSeconds=MAX_RECORDING_SECONDS,
    )
