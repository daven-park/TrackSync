"""Tracklist rules (specs/012). Plain functions over a Session; nothing here knows about HTTP."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from setlister.db.models import SourceRecord, TrackMethod, TrackRecord
from setlister.tracklist.schemas import TrackCreate


def list_tracks(session: Session, source_id: int) -> list[TrackRecord]:
    """A job's tracks by start time, then id (docs/contracts/domains/tracklist.md)."""
    return list(
        session.scalars(
            select(TrackRecord)
            .where(TrackRecord.source_id == source_id)
            .order_by(TrackRecord.start_time, TrackRecord.id)
        )
    )


def add_track(session: Session, source: SourceRecord, data: TrackCreate) -> TrackRecord:
    """A person's track: `method=manual`, no confidence."""
    track = TrackRecord(
        source_id=source.id,
        start_time=data.start_time,
        end_time=data.end_time,
        title=data.title,
        artist=data.artist,
        method=TrackMethod.MANUAL,
    )
    session.add(track)
    session.commit()
    session.refresh(track)
    return track
