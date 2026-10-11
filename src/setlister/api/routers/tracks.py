from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from setlister.api.auth import get_current_user
from setlister.api.schemas import TrackOut
from setlister.db.database import get_db
from setlister.db.models import SourceRecord, UserRecord
from setlister.tracklist.schemas import TrackCreate
from setlister.tracklist.service import TrackValidationError, add_track

# Included by routers/jobs.py, which supplies the `/jobs` prefix.
router = APIRouter(prefix="/{job_id}/tracks", tags=["tracks"])


def _owned_job(db: Session, job_id: int, user: UserRecord) -> SourceRecord:
    source = db.get(SourceRecord, job_id)
    if source is None or source.user_id != user.id:
        raise HTTPException(status_code=404, detail="no job with that id")
    return source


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
