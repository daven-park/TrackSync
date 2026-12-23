"""Record fresh analyses in the tracking outbox through the 112 hooks (specs/116). Off until installed."""

from __future__ import annotations

from collections.abc import Callable
from datetime import UTC, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from setlister.db.database import SessionLocal
from setlister.db.models import SourceRecord
from setlister.pipeline.analysis_snapshot import epoch_ms
from setlister.tracking.config import TrackingConfig
from setlister.tracking.lifecycle import TrackingRuntime, wall_clock_ms
from setlister.tracking.outbox import RunKind
from setlister.tracking.payload import RunContext, build_opening_tags
from setlister.tracking.recorder import OutboxRecorder

type RuntimeGetter = Callable[[], TrackingRuntime | None]
type SessionFactory = Callable[[], Session]


def _at(ms: int) -> datetime:
    return datetime(1970, 1, 1, tzinfo=UTC) + timedelta(milliseconds=ms)


class LiveTracking:
    def __init__(
        self,
        config: TrackingConfig,
        *,
        runtime: RuntimeGetter,
        session_factory: SessionFactory = SessionLocal,
        clock_ms: Callable[[], int] = wall_clock_ms,
    ) -> None:
        self._config = config
        self._runtime = runtime
        self._session_factory = session_factory
        self._clock_ms = clock_ms

    def _recorder(self) -> OutboxRecorder | None:
        runtime = self._runtime()
        if runtime is None or runtime.closed:
            return None
        return runtime.recorder

    def started(self, source_id: int, started_ms: int) -> None:
        recorder = self._recorder()
        if recorder is None:
            return
        with self._session_factory() as session:
            row = session.execute(
                select(SourceRecord.created_at, SourceRecord.platform).where(SourceRecord.id == source_id)
            ).one()
        tags = build_opening_tags(
            RunContext(
                run_kind=RunKind.LIVE,
                platform=None if row.platform is None else row.platform.value,
                git_sha=self._config.git_sha,
                created_ms=epoch_ms(row.created_at),
                registered_ms=started_ms,
            )
        )
        recorder.analysis_started(source_id, row.created_at, started_at=_at(started_ms), tags=tags)

    def progress(self, source_id: int, chunks_done: int, at_ms: int) -> None:
        recorder = self._recorder()
        if recorder is None:
            return
        with self._session_factory() as session:
            created_at = session.execute(
                select(SourceRecord.created_at).where(SourceRecord.id == source_id)
            ).scalar_one()
        recorder.analysis_progress(source_id, created_at, chunks_done=chunks_done, at=_at(at_ms))
