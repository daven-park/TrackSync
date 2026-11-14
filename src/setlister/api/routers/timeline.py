from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from setlister.api.ownership import owned_video
from setlister.api.schemas import SegmentOut, TimelineOut, TrackOut
from setlister.db.database import get_db
from setlister.db.models import SourceRecord
from setlister.segmentation.store import list_segments
from setlister.tracklist.service import list_tracks

router = APIRouter(prefix="/timeline", tags=["timeline"])


@router.get("/{job_id}", response_model=TimelineOut)
def get_timeline(
    source: SourceRecord = Depends(owned_video),
    db: Session = Depends(get_db),
) -> TimelineOut:
    return TimelineOut(
        segments=[SegmentOut.model_validate(segment) for segment in list_segments(db, source.id)],
        sourceTitle=source.title,
        platform=source.platform,
        sourceUrl=source.source_url,
        thumbnailUrl=source.thumbnail_url,
        channelName=source.channel_name,
        durationSeconds=source.duration_seconds,
        tracks=[TrackOut.model_validate(track) for track in list_tracks(db, source.id)],
    )
