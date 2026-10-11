from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from setlister.api.auth import get_current_user
from setlister.api.schemas import SegmentOut, TimelineOut, TrackOut
from setlister.db.database import get_db
from setlister.db.models import SourceRecord, UserRecord
from setlister.segmentation.store import list_segments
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

    return TimelineOut(
        segments=[SegmentOut.model_validate(segment) for segment in list_segments(db, source.id)],
        sourceTitle=source.title,
        platform=source.platform,
        sourceUrl=source.source_url,
        durationSeconds=source.duration_seconds,
        tracks=[TrackOut.model_validate(track) for track in list_tracks(db, source.id)],
    )
