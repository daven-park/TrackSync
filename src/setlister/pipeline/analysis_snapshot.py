"""Read a finished analysis from the app DB into tracking facts, without its titles or links."""

from datetime import UTC, datetime, timedelta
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
from setlister.pipeline.segment_facts import segment_facts
from setlister.segmentation.coverage import score_histogram
from setlister.segmentation.spans import SegmentSpan
from setlister.tracking.artifacts import ArtifactFacts, ScoreHistogramFacts, SegmentRow, TrackRow
from setlister.tracking.outbox import Outcome, RunKind
from setlister.tracking.payload import (
    AnalysisFacts,
    ChunkFacts,
    ClassifierFacts,
    RunContext,
    StageTimes,
    TrackFacts,
)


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


class UnmergedSegmentsError(ValueError):
    """The stored segments are chunk rows, not finalize_source's merged result."""


def epoch_ms(value: datetime) -> int:
    """UTC epoch milliseconds; a naive value is UTC, as 094 analysis_key and the 099 recorder read it."""
    utc = value.replace(tzinfo=UTC) if value.utcoffset() is None else value.astimezone(UTC)
    return (utc - datetime(1970, 1, 1, tzinfo=UTC)) // timedelta(milliseconds=1)


def snapshot_analysis_facts(
    snapshot: AnalysisSnapshot,
    *,
    run_kind: RunKind,
    git_sha: str | None,
    registered_ms: int,
    terminal_ms: int,
    as_of_ms: int,
    classifier_is_stub: bool,
    resource_supported: bool,
) -> AnalysisFacts:
    if snapshot.segment_stage in ("pre_merge", "mixed"):
        raise UnmergedSegmentsError("stored segments are not a merged result")

    candidates = [t for t in snapshot.tracks if t.kind == "song" and t.method == "segment"]
    statuses = [c.status for c in snapshot.chunks]
    loudness_length = None if snapshot.loudness is None else len(snapshot.loudness)
    return AnalysisFacts(
        context=RunContext(
            run_kind=run_kind,
            platform=snapshot.platform,
            git_sha=git_sha,
            created_ms=epoch_ms(snapshot.created_at),
            registered_ms=registered_ms,
        ),
        outcome=snapshot.outcome,
        terminal_ms=terminal_ms,
        as_of_ms=as_of_ms,
        duration_seconds=snapshot.duration_seconds,
        stages=StageTimes(),
        classifier=ClassifierFacts(
            models=tuple(sorted({s.model for s in snapshot.segments})), is_stub=classifier_is_stub
        ),
        chunks=ChunkFacts(total=len(statuses), done=statuses.count("done"), failed=statuses.count("failed")),
        tracks=TrackFacts(
            candidates=len(candidates),
            auto_titled=sum(t.method == "embedding" for t in snapshot.tracks),
            with_suggestions=sum(t.suggestion_count > 0 for t in snapshot.tracks),
            suggestions_total=sum(t.suggestion_count for t in snapshot.tracks),
            candidate_scores=tuple(t.singing_score for t in candidates),
        ),
        loudness_values=loudness_length,
        resource=None,
        resource_supported=resource_supported,
        segments=segment_facts(
            post_merge=snapshot.segments,
            pre_merge=None,
            chunks=snapshot.chunks,
            duration_seconds=snapshot.duration_seconds,
            loudness_length=loudness_length,
        ),
        recognition=None,
    )


def snapshot_artifact_facts(
    snapshot: AnalysisSnapshot, analysis: AnalysisFacts, *, analysis_key: str
) -> ArtifactFacts:
    return ArtifactFacts(
        analysis=analysis,
        analysis_key=analysis_key,
        segments=tuple(
            SegmentRow(
                start_seconds=s.start,
                end_seconds=s.end,
                label=s.label.value,
                confidence=s.confidence,
                model=s.model,
            )
            for s in snapshot.segments
        ),
        tracks=snapshot.tracks,
        loudness=snapshot.loudness,
        singing_score_histogram=ScoreHistogramFacts.model_validate(
            score_histogram(analysis.tracks.candidate_scores).model_dump(mode="json")
        ),
    )
