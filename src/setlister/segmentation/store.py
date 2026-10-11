"""
Persistence for classified segments (specs/015). Only the main process calls this -- workers return spans
-- and nothing here commits: the caller decides which writes share a transaction.
"""

from __future__ import annotations

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from setlister.db.models import SegmentRecord
from setlister.segmentation.spans import SegmentSpan, merge_segments

# SQLite hands a deleted row's id to the next insert; the session must forget the deleted objects first.
_DROP_LOADED_ROWS = {"synchronize_session": "fetch"}


def _record(source_id: int, chunk_index: int | None, span: SegmentSpan) -> SegmentRecord:
    return SegmentRecord(
        source_id=source_id,
        chunk_index=chunk_index,
        start_time=span.start,
        end_time=span.end,
        label=span.label,
        confidence=span.confidence,
        model=span.model,
    )


def replace_chunk_segments(
    session: Session, source_id: int, chunk_index: int, spans: list[SegmentSpan]
) -> None:
    """
    Stores a chunk's video-relative spans in place of whatever that chunk stored before, so running a chunk
    again (restart reprocessing) never doubles its segments. Other chunks' rows stay, even where their
    times overlap this chunk's.
    """
    session.execute(
        delete(SegmentRecord).where(
            SegmentRecord.source_id == source_id, SegmentRecord.chunk_index == chunk_index
        )
    )
    session.add_all(_record(source_id, chunk_index, span) for span in spans)
    session.flush()


def list_segments(session: Session, source_id: int) -> list[SegmentRecord]:
    """A job's segments by start time, then id."""
    return list(
        session.scalars(
            select(SegmentRecord)
            .where(SegmentRecord.source_id == source_id)
            .order_by(SegmentRecord.start_time, SegmentRecord.id)
        )
    )


def merge_stored_segments(session: Session, source_id: int) -> list[SegmentSpan]:
    """
    Merges a job's stored segments (specs/015) and stores the result in their place, no longer tied to a
    chunk. Spans already merged stay apart (they are more than the merge gap from each other), so doing
    this again changes nothing.
    """
    stored = [
        SegmentSpan(
            start=record.start_time,
            end=record.end_time,
            label=record.label,
            confidence=record.confidence,
            model=record.model,
        )
        for record in list_segments(session, source_id)
    ]
    merged = merge_segments(stored)
    session.execute(
        delete(SegmentRecord).where(SegmentRecord.source_id == source_id), execution_options=_DROP_LOADED_ROWS
    )
    session.add_all(_record(source_id, None, span) for span in merged)
    session.flush()
    return merged
