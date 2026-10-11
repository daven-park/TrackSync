from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from setlister.api.auth import get_current_user
from setlister.api.schemas import SegmentOut, TimelineOut, TrackOut
from setlister.db.database import get_db
from setlister.db.models import ChunkRecord, SourceRecord, UserRecord
from setlister.tracklist.service import list_tracks

router = APIRouter(prefix="/timeline", tags=["timeline"])


@router.get("/{video_id}", response_model=TimelineOut)
def get_timeline(
    video_id: int,
    user: UserRecord = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> TimelineOut:
    source = db.get(SourceRecord, video_id)
    if source is None or source.user_id != user.id:
        raise HTTPException(status_code=404, detail="no video with that id")

    chunks = db.query(ChunkRecord).filter_by(source_id=source.id).order_by(ChunkRecord.chunk_index).all()

    return TimelineOut(
        segments=[
            SegmentOut(startTime=chunk.start_time, endTime=chunk.end_time, status=chunk.status)
            for chunk in chunks
        ],
        sourceTitle=source.title,
        platform=source.platform,
        sourceUrl=source.source_url,
        durationSeconds=source.duration_seconds,
        tracks=[TrackOut.model_validate(track) for track in list_tracks(db, source.id)],
    )
