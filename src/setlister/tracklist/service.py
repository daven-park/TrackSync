"""Tracklist rules (specs/012). Plain functions over a Session; nothing here knows about HTTP."""

from __future__ import annotations

from collections.abc import Sequence
from uuid import uuid4

from sqlalchemy import delete, select, update
from sqlalchemy.orm import Session

from setlister.catalog.models import Song
from setlister.db.models import (
    CorrectionAction,
    SourceRecord,
    TrackCorrectionRecord,
    TrackKind,
    TrackMethod,
    TrackRecord,
    TrackSuggestionRecord,
    UserRecord,
)
from setlister.segmentation.spans import SegmentSpan
from setlister.tracklist.schemas import TrackCreate, TrackSnapshot, TrackUpdate


class TrackValidationError(ValueError):
    """A track the request shape allows but the tracklist rules don't (the router turns it into a 422)."""


def _check_times(start_time: float, end_time: float | None, duration: float | None) -> None:
    """The cross-field and video-length rules of docs/contracts/domains/tracklist.md, in contract order."""
    if end_time is not None and end_time <= start_time:
        raise TrackValidationError("endTime must be greater than startTime")
    if duration is None:
        return
    if start_time >= duration:
        raise TrackValidationError("startTime must be less than the video duration")
    if end_time is not None and end_time > duration:
        raise TrackValidationError("endTime must not exceed the video duration")


def list_tracks(session: Session, source_id: int) -> list[TrackRecord]:
    """A job's tracks by start time, then id (docs/contracts/domains/tracklist.md)."""
    return list(
        session.scalars(
            select(TrackRecord)
            .where(TrackRecord.source_id == source_id)
            .order_by(TrackRecord.start_time, TrackRecord.id)
        )
    )


def save_track_suggestions(
    session: Session, track: TrackRecord, songs: list[Song], scores: Sequence[float] | None = None
) -> None:
    if scores is not None and len(scores) != len(songs):
        raise ValueError("scores must match songs")
    session.add_all(
        TrackSuggestionRecord(
            id=str(uuid4()),
            track_id=track.id,
            song_id=song.song_id,
            title=song.title,
            artist=song.artist,
            rank=rank,
            score=float(scores[rank - 1]) if scores is not None else None,
        )
        for rank, song in enumerate(songs, start=1)
    )


def list_track_suggestions(session: Session, source_id: int) -> dict[int, list[TrackSuggestionRecord]]:
    rows = session.scalars(
        select(TrackSuggestionRecord)
        .join(TrackRecord)
        .where(
            TrackRecord.source_id == source_id,
            TrackRecord.kind == TrackKind.SONG,
            TrackRecord.method == TrackMethod.SEGMENT,
            TrackRecord.title.is_(None),
        )
        .order_by(TrackSuggestionRecord.track_id, TrackSuggestionRecord.rank)
    )
    results: dict[int, list[TrackSuggestionRecord]] = {}
    for row in rows:
        results.setdefault(row.track_id, []).append(row)
    return results


def add_track(session: Session, source: SourceRecord, data: TrackCreate) -> TrackRecord:
    """A person's track: `method=manual`, no confidence."""
    _check_times(data.start_time, data.end_time, source.duration_seconds)
    if data.kind is TrackKind.CHAPTER and data.artist is not None:
        raise TrackValidationError("chapter artist must be null")
    track = TrackRecord(
        source_id=source.id,
        start_time=data.start_time,
        end_time=data.end_time,
        title=data.title,
        artist=data.artist,
        note=data.note,
        kind=data.kind,
        method=TrackMethod.MANUAL,
    )
    session.add(track)
    session.commit()
    session.refresh(track)
    return track


def _snapshot(track: TrackRecord) -> TrackSnapshot:
    return TrackSnapshot.model_validate(track)


def update_track(
    session: Session, source: SourceRecord, track: TrackRecord, data: TrackUpdate, user: UserRecord
) -> TrackRecord:
    """
    A chapter conversion sets manual method and clears confidence. Rules run on the merged result,
    so changing only `startTime` is checked against the stored `endTime` and the other way round.
    A machine-made track whose values really change also gets a correction row (specs/016), saved by the
    same commit as the change.
    """
    # The schema rejects an explicit null `startTime`, so None here means "not sent". `endTime` may be a
    # real null (clear it), which only `model_fields_set` can tell from absent.
    start_time = track.start_time if data.start_time is None else data.start_time
    end_time = data.end_time if "end_time" in data.model_fields_set else track.end_time
    _check_times(start_time, end_time, source.duration_seconds)
    kind = track.kind if data.kind is None else data.kind
    title = track.title if data.title is None else data.title
    artist = data.artist if "artist" in data.model_fields_set else track.artist
    if kind is TrackKind.CHAPTER:
        if title is None:
            raise TrackValidationError("chapter title is required")
        if artist is not None:
            raise TrackValidationError("chapter artist must be null")
    before = _snapshot(track)
    for name in data.model_fields_set:
        setattr(track, name, getattr(data, name))
    if track.kind is TrackKind.CHAPTER:
        track.method = TrackMethod.MANUAL
        track.confidence = None
    if track.start_time != before.start_time or track.end_time != before.end_time:
        session.execute(delete(TrackSuggestionRecord).where(TrackSuggestionRecord.track_id == track.id))
    _record_update(session, track, user, before)
    session.commit()
    session.refresh(track)
    return track


class TrackSuggestionUnavailable(ValueError):
    """The suggestion is stale, belongs to a different track, or was already resolved."""


def _record_update(session: Session, track: TrackRecord, user: UserRecord, before: TrackSnapshot) -> None:
    after = _snapshot(track)
    if before.method is not TrackMethod.MANUAL and after != before:
        session.add(
            TrackCorrectionRecord(
                track_id=track.id,
                source_id=track.source_id,
                user_id=user.id,
                action=CorrectionAction.UPDATE,
                before_json=before.model_dump(mode="json"),
                after_json=after.model_dump(mode="json"),
            )
        )


def confirm_track_suggestion(
    session: Session, track: TrackRecord, user: UserRecord, suggestion_id: str
) -> TrackRecord:
    suggestion = session.get(TrackSuggestionRecord, suggestion_id)
    if suggestion is None or suggestion.track_id != track.id:
        raise TrackSuggestionUnavailable

    before = _snapshot(track)
    still_available = (
        select(TrackSuggestionRecord.id)
        .where(TrackSuggestionRecord.id == suggestion_id, TrackSuggestionRecord.track_id == track.id)
        .exists()
    )
    changed = session.scalar(
        update(TrackRecord)
        .where(
            TrackRecord.id == track.id,
            TrackRecord.source_id == track.source_id,
            TrackRecord.title.is_(None),
            TrackRecord.kind == TrackKind.SONG,
            TrackRecord.method == TrackMethod.SEGMENT,
            still_available,
        )
        .values(title=suggestion.title, artist=suggestion.artist, confidence=None)
        .returning(TrackRecord),
        execution_options={"populate_existing": True},
    )
    if changed is None:
        raise TrackSuggestionUnavailable

    _record_update(session, changed, user, before)
    session.commit()
    session.refresh(changed)
    return changed


def delete_track(session: Session, track: TrackRecord, user: UserRecord) -> None:
    """
    A machine-made track also leaves a `delete` correction (no `track_id`: the track is gone). SQLite
    reuses deleted ids and does not enforce foreign keys, so earlier corrections stop pointing at the track
    here, in the same commit -- or they would point at whichever track gets this id next.
    """
    session.execute(
        update(TrackCorrectionRecord).where(TrackCorrectionRecord.track_id == track.id).values(track_id=None)
    )
    if track.method is not TrackMethod.MANUAL:
        session.add(
            TrackCorrectionRecord(
                track_id=None,
                source_id=track.source_id,
                user_id=user.id,
                action=CorrectionAction.DELETE,
                before_json=_snapshot(track).model_dump(mode="json"),
            )
        )
    session.execute(delete(TrackSuggestionRecord).where(TrackSuggestionRecord.track_id == track.id))
    session.delete(track)
    session.commit()


def _overlaps(track: TrackRecord, span: SegmentSpan) -> bool:
    """Touching does not count. A track with no end is a point: it overlaps when its start falls inside."""
    if track.end_time is None:
        return span.start <= track.start_time < span.end
    return track.start_time < span.end and track.end_time > span.start


def replace_candidate_tracks(session: Session, source_id: int, spans: list[SegmentSpan]) -> list[TrackRecord]:
    """
    Remakes a job's track candidates (specs/015): the untitled `segment` tracks are dropped and one is made
    per span and returned. A named track stays, and its time is not offered again
    as a candidate. Corrections that pointed at a dropped candidate keep their row but lose `track_id`
    (specs/016). Does not commit: finalizing commits this together with the job's end state.
    """
    candidates = (
        TrackRecord.source_id == source_id,
        TrackRecord.kind == TrackKind.SONG,
        TrackRecord.method == TrackMethod.SEGMENT,
        TrackRecord.title.is_(None),
    )
    candidate_ids = select(TrackRecord.id).where(*candidates)
    session.execute(delete(TrackSuggestionRecord).where(TrackSuggestionRecord.track_id.in_(candidate_ids)))
    # Not a user correction, so no `delete` row -- but the ids are about to be reused (see delete_track).
    session.execute(
        update(TrackCorrectionRecord)
        .where(TrackCorrectionRecord.track_id.in_(candidate_ids))
        .values(track_id=None)
    )
    session.execute(
        delete(TrackRecord).where(*candidates), execution_options={"synchronize_session": "fetch"}
    )
    named = list(
        session.scalars(
            select(TrackRecord).where(
                TrackRecord.source_id == source_id,
                TrackRecord.kind == TrackKind.SONG,
                TrackRecord.title.is_not(None),
            )
        )
    )
    created = [
        TrackRecord(
            source_id=source_id,
            start_time=span.start,
            end_time=span.end,
            confidence=span.confidence,
            method=TrackMethod.SEGMENT,
        )
        for span in spans
        if not any(_overlaps(track, span) for track in named)
    ]
    session.add_all(created)
    session.flush()
    return created
