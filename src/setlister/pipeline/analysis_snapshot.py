"""Read a finished analysis from the app DB into tracking facts, without its titles or links."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, StrictInt
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from setlister.db.models import (
    ChunkRecord,
    SegmentRecord,
    SourceLoudnessRecord,
    SourceRecord,
    SourceStatus,
    TrackRecord,
    TrackSuggestionRecord,
)
from setlister.pipeline.segment_audit import ChunkRow, Stage
from setlister.segmentation.spans import SegmentSpan
from setlister.tracking.artifacts import TrackRow
from setlister.tracking.outbox import Outcome


class AnalysisSnapshot(BaseModel):
    """What a finished analysis left in the app DB -- no titles, URLs, channels, notes or song names."""

    model_config = ConfigDict(frozen=True, extra="forbid", hide_input_in_errors=True)

    outcome: Outcome
    platform: Literal["youtube", "upload"] | None
    duration_seconds: float | None  # sources.duration_seconds 원값(102가 결측 판정)
    created_at: datetime  # sources.created_at 원값(094 analysis_key 입력, naive = UTC)
    updated_at: datetime  # sources.updated_at 원값(소급 terminal)
    chunks: tuple[ChunkRow, ...]  # chunk_index 순
    segment_stage: Stage  # 096 판정
    segments: tuple[SegmentSpan, ...]  # (start_time, id) 순
    tracks: tuple[TrackRow, ...]  # (start_time, id) 순
    loudness: tuple[StrictInt, ...] | None  # source_loudness.values, 행 없음 None


TERMINAL_STATUSES: tuple[SourceStatus, ...] = (SourceStatus.DONE, SourceStatus.PARTIAL, SourceStatus.FAILED)


def _segment_stage(chunked: set[bool]) -> Stage:
    if not chunked:
        return "empty"
    if len(chunked) == 2:
        return "mixed"
    return "pre_merge" if True in chunked else "post_merge"


def read_analysis_snapshot(session: Session, source_id: int) -> AnalysisSnapshot | None:
    with session.no_autoflush:
        source = session.execute(
            select(
                SourceRecord.status,
                SourceRecord.platform,
                SourceRecord.duration_seconds,
                SourceRecord.created_at,
                SourceRecord.updated_at,
            ).where(SourceRecord.id == source_id)
        ).one_or_none()
        if source is None or source.status not in TERMINAL_STATUSES:
            return None

        chunk_rows = session.execute(
            select(
                ChunkRecord.chunk_index,
                ChunkRecord.status,
                ChunkRecord.attempt_count,
                ChunkRecord.start_time,
                ChunkRecord.end_time,
            )
            .where(ChunkRecord.source_id == source_id)
            .order_by(ChunkRecord.chunk_index)
        )
        chunks = tuple(
            ChunkRow(
                chunk_index=row.chunk_index,
                status=row.status.value,
                attempt_count=row.attempt_count,
                start_time=row.start_time,
                end_time=row.end_time,
            )
            for row in chunk_rows
        )

        rows = session.execute(
            select(
                SegmentRecord.chunk_index,
                SegmentRecord.start_time,
                SegmentRecord.end_time,
                SegmentRecord.label,
                SegmentRecord.confidence,
                SegmentRecord.model,
            )
            .where(SegmentRecord.source_id == source_id)
            .order_by(SegmentRecord.start_time, SegmentRecord.id)
        ).all()
        stage = _segment_stage({row.chunk_index is not None for row in rows})
        segments = tuple(
            SegmentSpan(
                start=row.start_time,
                end=row.end_time,
                label=row.label,
                confidence=row.confidence,
                model=row.model,
            )
            for row in rows
        )

        counts = (
            select(TrackSuggestionRecord.track_id, func.count().label("n"))
            .group_by(TrackSuggestionRecord.track_id)
            .subquery()
        )
        track_rows = session.execute(
            select(
                TrackRecord.start_time,
                TrackRecord.end_time,
                TrackRecord.kind,
                TrackRecord.method,
                TrackRecord.confidence,
                TrackRecord.title.is_not(None).label("title_present"),
                func.coalesce(counts.c.n, 0).label("n"),
            )
            .outerjoin(counts, counts.c.track_id == TrackRecord.id)
            .where(TrackRecord.source_id == source_id)
            .order_by(TrackRecord.start_time, TrackRecord.id)
        )
        tracks = tuple(
            TrackRow(
                start_seconds=row.start_time,
                end_seconds=row.end_time,
                kind=row.kind.value,
                method=row.method.value,
                singing_score=row.confidence,
                title_present=bool(row.title_present),
                suggestion_count=row.n,
            )
            for row in track_rows
        )

        loudness = session.execute(
            select(SourceLoudnessRecord.values).where(SourceLoudnessRecord.source_id == source_id)
        ).scalar_one_or_none()
        return AnalysisSnapshot.model_validate(
            {
                "outcome": source.status.value,
                "platform": None if source.platform is None else source.platform.value,
                "duration_seconds": source.duration_seconds,
                "created_at": source.created_at,
                "updated_at": source.updated_at,
                "chunks": chunks,
                "segment_stage": stage,
                "segments": segments,
                "tracks": tracks,
                "loudness": loudness,
            }
        )
