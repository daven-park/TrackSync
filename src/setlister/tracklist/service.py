"""Tracklist rules (specs/012). Plain functions over a Session; nothing here knows about HTTP."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from setlister.db.models import TrackRecord


def list_tracks(session: Session, source_id: int) -> list[TrackRecord]:
    """A job's tracks by start time, then id (docs/contracts/domains/tracklist.md)."""
    return list(
        session.scalars(
            select(TrackRecord)
            .where(TrackRecord.source_id == source_id)
            .order_by(TrackRecord.start_time, TrackRecord.id)
        )
    )
