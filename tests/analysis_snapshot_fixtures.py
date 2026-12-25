from collections.abc import Iterator
from contextlib import contextmanager
from datetime import datetime

import pytest
from segment_facts_fixtures import f1_spans
from sqlalchemy import Engine, event
from sqlalchemy.orm import Session, sessionmaker
from tracking_payload_fixtures import T0 as T0

from setlister.db.database import Base, make_engine
from setlister.db.models import (
    ChunkRecord,
    ChunkStatus,
    Platform,
    SegmentRecord,
    SourceLoudnessRecord,
    SourceRecord,
    SourceStatus,
    TrackKind,
    TrackMethod,
    TrackRecord,
    TrackSuggestionRecord,
    UserRecord,
)
from setlister.pipeline.analysis_snapshot import AnalysisSnapshot, epoch_ms, snapshot_analysis_facts
from setlister.tracking.outbox import RunKind
from setlister.tracking.payload import AnalysisFacts

pytestmark = pytest.mark.unit
SECRET = "SYNTHETIC-PRIVATE-TEXT"
CREATED = datetime(2026, 1, 1)
UPDATED = datetime(2026, 1, 1, 0, 4, 30)


@contextmanager
def memory_db() -> Iterator[tuple[Engine, Session, int]]:
    engine = make_engine("sqlite:///:memory:")
    try:
        Base.metadata.create_all(engine)
        with sessionmaker(bind=engine)() as session:
            user = UserRecord(google_sub=SECRET, email=f"{SECRET}@example.com")
            session.add(user)
            session.flush()
            yield engine, session, user.id
    finally:
        engine.dispose()


def capture_sql(engine: Engine) -> list[str]:
    statements: list[str] = []

    def capture(
        connection: object,
        cursor: object,
        statement: str,
        parameters: object,
        context: object,
        executemany: bool,
    ) -> None:
        statements.append(statement)

    event.listen(engine, "before_cursor_execute", capture)
    return statements


def add_source(
    session: Session, user_id: int, status: SourceStatus, platform: Platform | None, duration: float | None
) -> int:
    url = f"https://example.com/{SECRET}"
    source = SourceRecord(
        user_id=user_id,
        status=status,
        platform=platform,
        duration_seconds=duration,
        title=SECRET,
        channel_name=SECRET,
        source_url=url,
        thumbnail_url=url,
        created_at=CREATED,
        updated_at=UPDATED,
    )
    session.add(source)
    session.flush()
    return source.id


def seed_s1(session: Session, user_id: int) -> int:
    sid = add_source(session, user_id, SourceStatus.PARTIAL, Platform.YOUTUBE, 25.4)
    for index, status, start, end in ((0, ChunkStatus.DONE, 0.0, 15.0), (1, ChunkStatus.FAILED, 13.0, 25.4)):
        session.add(
            ChunkRecord(
                source_id=sid,
                chunk_index=index,
                status=status,
                start_time=start,
                end_time=end,
                audio_path=SECRET,
            )
        )
    for i, span in enumerate(f1_spans()):
        session.add(
            SegmentRecord(
                source_id=sid,
                start_time=span.start,
                end_time=span.end,
                label=span.label,
                confidence={0: 0.3, 1: 0.8}.get(i),
                model="panns@1",
            )
        )
    last = TrackRecord(
        source_id=sid,
        start_time=8.0,
        end_time=25.4,
        kind=TrackKind.SONG,
        method=TrackMethod.SEGMENT,
        confidence=0.9,
    )
    session.add_all(
        [
            TrackRecord(
                source_id=sid,
                start_time=0.0,
                end_time=5.0,
                kind=TrackKind.SONG,
                method=TrackMethod.SEGMENT,
                confidence=0.42,
            ),
            TrackRecord(
                source_id=sid,
                start_time=0.0,
                kind=TrackKind.CHAPTER,
                method=TrackMethod.MANUAL,
                title=SECRET,
                note=SECRET,
            ),
            last,
            SourceLoudnessRecord(source_id=sid, values=[50] * 26),
        ]
    )
    session.flush()
    for rank in range(1, 4):
        session.add(
            TrackSuggestionRecord(
                id=f"s{rank}", rank=rank, track_id=last.id, song_id=SECRET, title=SECRET, artist=SECRET
            )
        )
    session.commit()
    return sid


def seed_s2(session: Session, user_id: int) -> int:
    sid = add_source(session, user_id, SourceStatus.FAILED, Platform.UPLOAD, None)
    session.commit()
    return sid


def live_facts(snapshot: AnalysisSnapshot) -> AnalysisFacts:
    return snapshot_analysis_facts(
        snapshot,
        run_kind=RunKind.LIVE,
        git_sha="0123abc",
        registered_ms=T0 + 60000,
        terminal_ms=T0 + 270000,
        as_of_ms=T0 + 270000,
        classifier_is_stub=False,
        resource_supported=True,
    )


def backfill_facts(snapshot: AnalysisSnapshot) -> AnalysisFacts:
    return snapshot_analysis_facts(
        snapshot,
        run_kind=RunKind.BACKFILL,
        git_sha="0123abc",
        registered_ms=T0 + 2592000000,
        terminal_ms=epoch_ms(snapshot.updated_at),
        as_of_ms=T0 + 2592000000,
        classifier_is_stub=False,
        resource_supported=False,
    )


def upload_live_facts(snapshot: AnalysisSnapshot) -> AnalysisFacts:
    return snapshot_analysis_facts(
        snapshot,
        run_kind=RunKind.LIVE,
        git_sha=None,
        registered_ms=T0 + 30000,
        terminal_ms=T0 + 90000,
        as_of_ms=T0 + 90000,
        classifier_is_stub=False,
        resource_supported=False,
    )
