from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from setlister.api.ownership import owned_video
from setlister.api.schemas import SegmentOut, TimelineOut, TrackOut, TrackSuggestionOut
from setlister.db.database import get_db
from setlister.db.models import SourceLoudnessRecord, SourceRecord
from setlister.segmentation.store import list_segments
from setlister.tracklist.service import list_track_suggestions, list_tracks

router = APIRouter(prefix="/timeline", tags=["timeline"])


@router.get("/{job_id}", response_model=TimelineOut)
def get_timeline(
    source: SourceRecord = Depends(owned_video),
    db: Session = Depends(get_db),
) -> TimelineOut:
    suggestions = list_track_suggestions(db, source.id)
    loudness = db.get(SourceLoudnessRecord, source.id)
    return TimelineOut(
        loudness=loudness.values if loudness is not None else None,
        segments=[SegmentOut.model_validate(segment) for segment in list_segments(db, source.id)],
        sourceTitle=source.title,
        platform=source.platform,
        sourceUrl=source.source_url,
        thumbnailUrl=source.thumbnail_url,
        channelName=source.channel_name,
        durationSeconds=source.duration_seconds,
        tracks=[
            TrackOut.model_validate(track).model_copy(
                update={
                    "suggestions": [
                        TrackSuggestionOut.model_validate(row) for row in suggestions.get(track.id, [])
                    ]
                }
            )
            for track in list_tracks(db, source.id)
        ],
    )
