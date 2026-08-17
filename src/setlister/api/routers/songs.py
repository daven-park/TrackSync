from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from setlister.api.database import get_db
from setlister.api.models import SongRecord
from setlister.api.schemas import SongOut

router = APIRouter(prefix="/songs", tags=["songs"])


@router.get("", response_model=list[SongOut])
def list_songs(db: Session = Depends(get_db)) -> list[SongRecord]:
    return list(db.scalars(select(SongRecord).order_by(SongRecord.title)))


@router.get("/{song_id}", response_model=SongOut)
def get_song(song_id: str, db: Session = Depends(get_db)) -> SongRecord:
    song = db.get(SongRecord, song_id)
    if song is None:
        raise HTTPException(status_code=404, detail=f"song {song_id!r} not found")
    return song
