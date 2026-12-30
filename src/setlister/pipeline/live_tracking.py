"""Record fresh analyses in the tracking outbox through the 112 hooks (specs/116). Off until installed."""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import replace
from datetime import UTC, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from setlister.db.database import SessionLocal
from setlister.db.models import SourceRecord
from setlister.ingest import pipeline as ingest_pipeline
from setlister.ingest.pipeline import AnalysisHooks, AnalysisTiming
from setlister.pipeline.analysis_snapshot import epoch_ms, read_analysis_snapshot
from setlister.pipeline.backfill_plan import assemble_run
from setlister.pipeline.live_facts import IncompleteTimingError, live_analysis_facts
from setlister.recognition.bundle import bundle_catalog_sha256
from setlister.recognition.service import BUNDLE_ENV
from setlister.tracking.config import TrackingConfig, TrackingConfigError, load_tracking_config
from setlister.tracking.keys import analysis_key
from setlister.tracking.lifecycle import TrackingRuntime, wall_clock_ms
from setlister.tracking.outbox import RunKind
from setlister.tracking.payload import RunContext, build_opening_tags
from setlister.tracking.recorder import OutboxRecorder

type RuntimeGetter = Callable[[], TrackingRuntime | None]
type SessionFactory = Callable[[], Session]


class AnalysisNotTerminalError(ValueError):
    """The finished hook found no terminal analysis to record."""


def _at(ms: int) -> datetime:
    return datetime(1970, 1, 1, tzinfo=UTC) + timedelta(milliseconds=ms)


def _registered_ms(timing: AnalysisTiming) -> int:
    for value in (timing.download_started_ms, timing.extract_started_ms, timing.terminal_ms):
        if value is not None:
            return value
    raise IncompleteTimingError("timing has no terminal commit")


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

    def hooks(self) -> AnalysisHooks:
        return AnalysisHooks(started=self.started, progress=self.progress, finished=self.finished)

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

    def finished(self, source_id: int, timing: AnalysisTiming) -> None:
        recorder = self._recorder()
        if recorder is None:
            return
        with self._session_factory() as session:
            snapshot = read_analysis_snapshot(session, source_id)
        if snapshot is None:
            raise AnalysisNotTerminalError("analysis is not terminal")
        as_of_ms = self._clock_ms()
        registered_ms = _registered_ms(timing)
        facts = live_analysis_facts(
            snapshot,
            timing,
            git_sha=self._config.git_sha,
            registered_ms=registered_ms,
            as_of_ms=as_of_ms,
            catalog_sha256=self._config.catalog_sha256,
        )
        plan = assemble_run(
            snapshot,
            facts,
            analysis_key=analysis_key(self._config.salt, source_id, snapshot.created_at),
            start_time_ms=registered_ms,
        )
        recorder.analysis_finished(
            source_id,
            snapshot.created_at,
            started_at=_at(plan.opening.start_time_ms),
            tags=plan.opening.tags,
            outcome=plan.terminal.outcome,
            ended_at=_at(plan.terminal.end_time_ms),
            record=plan.terminal.record,
            artifacts=plan.artifacts,
        )


def install_live_tracking(environ: Mapping[str, str], *, runtime: RuntimeGetter) -> bool:
    """Install the live hooks when tracking is configured;
    the app then uploads artifacts too (specs/116 D1).
    """
    if ingest_pipeline.ANALYSIS_HOOKS is not None:
        raise RuntimeError("analysis hooks are already installed")
    try:
        config = load_tracking_config(environ)
    except TrackingConfigError:
        return False
    if config is None:
        return False
    config = replace(config, catalog_sha256=bundle_catalog_sha256(environ.get(BUNDLE_ENV)))
    ingest_pipeline.ANALYSIS_HOOKS = LiveTracking(config, runtime=runtime).hooks()
    return True
