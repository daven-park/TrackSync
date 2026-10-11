from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from setlister.api.auth import get_current_user
from setlister.api.schemas import TrackOut
from setlister.db.database import get_db
from setlister.db.models import SourceRecord, TrackRecord, UserRecord
from setlister.tracklist.schemas import TrackCreate, TrackUpdate
from setlister.tracklist.service import TrackValidationError, add_track, delete_track, update_track

# Included by routers/jobs.py, which supplies the `/jobs` prefix.
router = APIRouter(prefix="/{job_id}/tracks", tags=["tracks"])


def _owned_job(db: Session, job_id: int, user: UserRecord) -> SourceRecord:
    source = db.get(SourceRecord, job_id)
    if source is None or source.user_id != user.id:
        raise HTTPException(status_code=404, detail="no job with that id")
    return source


def _job_track(db: Session, source: SourceRecord, track_id: int) -> TrackRecord:
    track = db.get(TrackRecord, track_id)
    if track is None or track.source_id != source.id:
        raise HTTPException(status_code=404, detail="no track with that id")
    return track


@router.post("", response_model=TrackOut, status_code=201)
def create_track(
    job_id: int,
    body: TrackCreate,
    user: UserRecord = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> TrackOut:
    source = _owned_job(db, job_id, user)
    try:
        track = add_track(db, source, body)
    except TrackValidationError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    return TrackOut.model_validate(track)


@router.patch("/{track_id}", response_model=TrackOut)
def patch_track(
    job_id: int,
    track_id: int,
    body: TrackUpdate,
    user: UserRecord = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> TrackOut:
    source = _owned_job(db, job_id, user)
    track = _job_track(db, source, track_id)
    try:
        track = update_track(db, source, track, body)
    except TrackValidationError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    return TrackOut.model_validate(track)


@router.delete("/{track_id}", status_code=204)
def remove_track(
    job_id: int,
    track_id: int,
    user: UserRecord = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> None:
    source = _owned_job(db, job_id, user)
    delete_track(db, _job_track(db, source, track_id))
