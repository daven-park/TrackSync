"""Best-effort local recording for analysis jobs."""

import logging
from collections.abc import Mapping
from datetime import UTC, datetime, timedelta
from pathlib import Path

from sqlalchemy.exc import SQLAlchemyError

from setlister.tracking.artifacts import ArtifactFacts
from setlister.tracking.config import TrackingConfig
from setlister.tracking.keys import analysis_key
from setlister.tracking.outbox import (
    ArtifactSpool,
    EnqueueResult,
    OutboxError,
    Outcome,
    RunKind,
    RunOpening,
    RunRecord,
    TerminalEvent,
    TrackingOutbox,
    ensure_outbox_schema,
    make_outbox_engine,
)
from setlister.tracking.spool import encode_artifact_facts

_LOG = logging.getLogger("setlister.tracking")
_ACCEPTED = (EnqueueResult.ADDED, EnqueueResult.DUPLICATE)


def _warn(method: str, exc: Exception) -> None:
    _LOG.warning("tracking recorder %s skipped: %s", method, type(exc).__name__)


def _milliseconds(dt: datetime) -> int:
    utc = dt.replace(tzinfo=UTC) if dt.utcoffset() is None else dt.astimezone(UTC)
    return (utc - datetime(1970, 1, 1, tzinfo=UTC)) // timedelta(milliseconds=1)


def _opening(key: str, kind: RunKind, started_at: datetime, tags: Mapping[str, str]) -> RunOpening:
    return RunOpening(
        analysis_key=key,
        run_kind=kind,
        run_name=f"analysis-{key[:8]}",
        start_time_ms=_milliseconds(started_at),
        tags=dict(tags),
    )


class OutboxRecorder:
    def __init__(self, outbox: TrackingOutbox, *, salt: bytes) -> None:
        self._outbox = outbox
        self._salt = salt

    def analysis_started(
        self,
        source_id: int,
        created_at: datetime,
        *,
        started_at: datetime,
        tags: Mapping[str, str],
        run_kind: RunKind = RunKind.LIVE,
    ) -> bool:
        try:
            key = analysis_key(self._salt, source_id, created_at)
            opening = _opening(key, run_kind, started_at, tags)
            return self._outbox.register(opening, now_ms=opening.start_time_ms) in _ACCEPTED
        except Exception as exc:
            _warn("analysis_started", exc)
            return False

    def analysis_progress(
        self, source_id: int, created_at: datetime, *, chunks_done: int, at: datetime
    ) -> bool:
        try:
            key = analysis_key(self._salt, source_id, created_at)
            return self._outbox.add_progress(key, chunks_done, now_ms=_milliseconds(at)) in _ACCEPTED
        except Exception as exc:
            _warn("analysis_progress", exc)
            return False

    def analysis_finished(
        self,
        source_id: int,
        created_at: datetime,
        *,
        started_at: datetime,
        tags: Mapping[str, str],
        outcome: Outcome,
        ended_at: datetime,
        record: RunRecord,
        run_kind: RunKind = RunKind.LIVE,
        artifacts: ArtifactFacts | None = None,
    ) -> bool:
        try:
            key = analysis_key(self._salt, source_id, created_at)
            opening = _opening(key, run_kind, started_at, tags)
            terminal = TerminalEvent(outcome=outcome, end_time_ms=_milliseconds(ended_at), record=record)
            spool: ArtifactSpool | None = None
            if artifacts is not None:
                try:
                    spool = encode_artifact_facts(
                        artifacts.model_copy(update={"analysis_key": key}),
                        opening=opening,
                        terminal=terminal,
                    )
                except Exception as exc:
                    _warn("analysis_finished artifacts", exc)
            return (
                self._outbox.add_terminal(
                    opening, terminal, now_ms=terminal.end_time_ms, artifact_spool=spool
                )
                in _ACCEPTED
            )
        except Exception as exc:
            _warn("analysis_finished", exc)
            return False


def open_recorder(config: TrackingConfig | None, path: Path) -> OutboxRecorder | None:
    if config is None:
        return None
    try:
        engine = make_outbox_engine(path)
        ensure_outbox_schema(engine)
        return OutboxRecorder(TrackingOutbox(engine), salt=config.salt)
    except (OutboxError, SQLAlchemyError, OSError) as exc:
        _warn("open_recorder", exc)
        return None
