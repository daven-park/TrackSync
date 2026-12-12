from __future__ import annotations

import secrets

from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from setlister.api.ownership import owned_job
from setlister.api.schemas import SharedTimelineOut, SharedTrackOut, ShareOut
from setlister.db.database import get_db
from setlister.db.models import ShareLinkRecord, SourceRecord
from setlister.tracklist.service import list_tracks

router = APIRouter(tags=["shares"])


@router.get("/jobs/{job_id}/share", response_model=ShareOut)
def get_share(
    source: SourceRecord = Depends(owned_job),
    db: Session = Depends(get_db),
) -> ShareOut:
    share = db.scalar(select(ShareLinkRecord).where(ShareLinkRecord.source_id == source.id))
    return ShareOut(token=share.token if share is not None else None)


@router.post("/jobs/{job_id}/share", response_model=ShareOut)
def create_share(
    source: SourceRecord = Depends(owned_job),
    db: Session = Depends(get_db),
) -> ShareOut:
    share = db.scalar(select(ShareLinkRecord).where(ShareLinkRecord.source_id == source.id))
    if share is None:
        share = ShareLinkRecord(source_id=source.id, token=secrets.token_urlsafe(24))
        db.add(share)
        db.commit()
    return ShareOut(token=share.token)


@router.delete("/jobs/{job_id}/share", status_code=204)
def delete_share(
    source: SourceRecord = Depends(owned_job),
    db: Session = Depends(get_db),
) -> Response:
    share = db.scalar(select(ShareLinkRecord).where(ShareLinkRecord.source_id == source.id))
    if share is not None:
        db.delete(share)
        db.commit()
    return Response(status_code=204)


@router.get("/shared/{token}", response_model=SharedTimelineOut)
def get_shared_timeline(token: str, db: Session = Depends(get_db)) -> SharedTimelineOut:
    source = db.scalar(
        select(SourceRecord)
        .join(ShareLinkRecord, ShareLinkRecord.source_id == SourceRecord.id)
        .where(ShareLinkRecord.token == token)
    )
    if source is None:
        raise HTTPException(status_code=404, detail="share link not found")
    return SharedTimelineOut(
        sourceTitle=source.title,
        platform=source.platform,
        channelName=source.channel_name,
        durationSeconds=source.duration_seconds,
        tracks=[
            SharedTrackOut.model_validate(track)
            for track in list_tracks(db, source.id)
            if track.title is not None
        ],
    )
