from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from setlister.api.auth import get_current_user
from setlister.api.ownership import owned_job
from setlister.api.schemas import ConfirmSongSuggestionIn, TrackOut
from setlister.db.database import get_db
from setlister.db.models import SourceRecord, TrackRecord, UserRecord
from setlister.tracklist.schemas import TrackCreate, TrackUpdate
from setlister.tracklist.service import (
    TrackSuggestionUnavailable,
    TrackValidationError,
    add_track,
    confirm_track_suggestion,
    delete_track,
    update_track,
)

router = APIRouter(prefix="/jobs/{job_id}/tracks", tags=["tracks"])


def _job_track(db: Session, source: SourceRecord, track_id: int) -> TrackRecord:
    track = db.get(TrackRecord, track_id)
    if track is None or track.source_id != source.id:
        raise HTTPException(status_code=404, detail="no track with that id")
    return track


@router.post("", response_model=TrackOut, status_code=201)
def create_track(
    body: TrackCreate,
    source: SourceRecord = Depends(owned_job),
    db: Session = Depends(get_db),
) -> TrackOut:
    try:
        track = add_track(db, source, body)
    except TrackValidationError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    return TrackOut.model_validate(track)


@router.patch("/{track_id}", response_model=TrackOut)
def patch_track(
    track_id: int,
    body: TrackUpdate,
    source: SourceRecord = Depends(owned_job),
    user: UserRecord = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> TrackOut:
    track = _job_track(db, source, track_id)
    try:
        track = update_track(db, source, track, body, user)
    except TrackValidationError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    return TrackOut.model_validate(track)


@router.post("/{track_id}/confirm-suggestion", response_model=TrackOut)
def confirm_suggestion(
    track_id: int,
    body: ConfirmSongSuggestionIn,
    source: SourceRecord = Depends(owned_job),
    user: UserRecord = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> TrackOut:
    track = _job_track(db, source, track_id)
    try:
        saved = confirm_track_suggestion(db, track, user, str(body.suggestion_id))
    except TrackSuggestionUnavailable as error:
        raise HTTPException(status_code=409, detail="song suggestion no longer available") from error
    return TrackOut.model_validate(saved)


@router.delete("/{track_id}", status_code=204)
def remove_track(
    track_id: int,
    source: SourceRecord = Depends(owned_job),
    user: UserRecord = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> None:
    delete_track(db, _job_track(db, source, track_id), user)
