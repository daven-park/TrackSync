from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from sqlalchemy import insert, literal, select
from sqlalchemy.orm import Session

from setlister.api.auth import get_current_user, require_verified_user
from setlister.api.schemas import MonitorListOut, MonitorOut, MonitorStartIn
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
    active = select(SourceRecord.id).where(
        SourceRecord.user_id == user.id, SourceRecord.status == SourceStatus.RECORDING
    )
    if db.scalar(active) is not None:
        raise HTTPException(status_code=409, detail="a monitor is already recording")
    try:
        probe = probe_live(url)
    except LiveProbeError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    # SQLite serializes writes. Check again inside the INSERT after the network call.
    candidate = select(
        literal(user.id),
        literal(SourceStatus.RECORDING.value),
        literal(Platform.YOUTUBE.value),
        literal(url),
        literal(probe.title),
        literal(probe.channel_name),
        literal(probe.thumbnail_url),
    ).where(~active.exists())
    source = db.scalar(
        insert(SourceRecord)
        .from_select(
            ["user_id", "status", "platform", "source_url", "title", "channel_name", "thumbnail_url"],
            candidate,
        )
        .returning(SourceRecord)
    )
    if source is None:
        raise HTTPException(status_code=409, detail="a monitor is already recording")
    monitor = StreamMonitorRecord(source_id=source.id, user_id=user.id)
    db.add(monitor)
    db.commit()
    db.refresh(source)
    db.refresh(monitor)
    background_tasks.add_task(run_monitor, source.id, url, processor=processor)
    return _monitor_out(source, monitor)


def _monitor_out(source: SourceRecord, monitor: StreamMonitorRecord) -> MonitorOut:
    return MonitorOut.model_validate(
        {
            "jobId": source.id,
            "url": source.source_url,
            "title": source.title,
            "channelName": source.channel_name,
            "thumbnailUrl": source.thumbnail_url,
            "status": source.status,
            "startedAt": source.created_at,
            "endedAt": monitor.ended_at,
            "stopReason": monitor.stop_reason,
            "detectedSegments": monitor.detected_segments,
            "lastDetectedSeconds": monitor.last_detected_seconds,
            "maxSeconds": MAX_RECORDING_SECONDS,
        }
    )


@router.get("", response_model=MonitorListOut)
def list_monitors(
    user: UserRecord = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> MonitorListOut:
    rows = db.execute(
        select(SourceRecord, StreamMonitorRecord)
        .join(StreamMonitorRecord, StreamMonitorRecord.source_id == SourceRecord.id)
        .where(SourceRecord.user_id == user.id, StreamMonitorRecord.user_id == user.id)
        .order_by(SourceRecord.id.desc())
        .limit(20)
    ).all()
    return MonitorListOut(items=[_monitor_out(source, monitor) for source, monitor in rows])


@router.post("/{job_id}/stop", response_model=MonitorOut, status_code=202)
def stop_monitor(
    job_id: int,
    user: UserRecord = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> MonitorOut:
    row = db.execute(
        select(SourceRecord, StreamMonitorRecord)
        .join(StreamMonitorRecord, StreamMonitorRecord.source_id == SourceRecord.id)
        .where(
            SourceRecord.id == job_id,
            SourceRecord.user_id == user.id,
            StreamMonitorRecord.user_id == user.id,
        )
    ).one_or_none()
    if row is None:
        raise HTTPException(status_code=404, detail="monitor not found")
    source, monitor = row
    if source.status != SourceStatus.RECORDING:
        raise HTTPException(status_code=409, detail="monitor is not recording")
    monitor.stop_requested = True
    db.commit()
    return _monitor_out(source, monitor)
