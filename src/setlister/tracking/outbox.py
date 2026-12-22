"""Dedicated SQLite storage for the tracking outbox."""

from __future__ import annotations

import json
import math
import re
import sqlite3
from contextlib import closing
from enum import StrEnum
from pathlib import Path

from pydantic import BaseModel, ConfigDict, InstanceOf, TypeAdapter
from sqlalchemy import (
    URL,
    BigInteger,
    Column,
    Connection,
    Engine,
    ForeignKey,
    Integer,
    MetaData,
    String,
    Table,
    Text,
    UniqueConstraint,
    create_engine,
    event,
    func,
    select,
)
from sqlalchemy.pool import ConnectionPoolEntry

OUTBOX_SCHEMA_VERSION = 1
OUTBOX_BUSY_TIMEOUT_SECONDS = 2.0
OUTBOX_METADATA = MetaData()

_RUNS = Table(
    "tracking_outbox_runs",
    OUTBOX_METADATA,
    Column("analysis_key", String(32), primary_key=True),
    Column("run_kind", String(16), nullable=False),
    Column("run_name", String(64), nullable=False),
    Column("start_time_ms", BigInteger, nullable=False),
    Column("opening_tags", Text, nullable=False),
    Column("state", String(16), nullable=False),
    Column("stop_reason", String(32)),
    Column("identity", String(24), nullable=False),
    Column("create_attempts", Integer, nullable=False, server_default="0"),
    Column("create_since_ms", BigInteger),
    Column("run_id", String(64)),
    Column("artifact_uri", Text),
    Column("duplicate_count", Integer, nullable=False, server_default="0"),
    Column("attempts", Integer, nullable=False, server_default="0"),
    Column("next_attempt_ms", BigInteger),
    Column("lease_owner", String(32)),
    Column("lease_until_ms", BigInteger),
    Column("last_error", String(200)),
    Column("created_ms", BigInteger, nullable=False),
    Column("updated_ms", BigInteger, nullable=False),
)

_EVENTS = Table(
    "tracking_outbox_events",
    OUTBOX_METADATA,
    Column("analysis_key", String(32), ForeignKey(_RUNS.c.analysis_key), primary_key=True),
    Column("seq", Integer, primary_key=True),
    Column("event_id", String(32), nullable=False),
    Column("kind", String(16), nullable=False),
    Column("body", Text, nullable=False),
    Column("state", String(16), nullable=False),
    Column("created_ms", BigInteger, nullable=False),
    Column("sent_ms", BigInteger),
    UniqueConstraint("analysis_key", "event_id"),
)


class OutboxError(Exception): ...


class OutboxPayloadError(OutboxError): ...


class LeaseLostError(OutboxError): ...


def make_outbox_engine(path: Path, *, busy_timeout_seconds: float = OUTBOX_BUSY_TIMEOUT_SECONDS) -> Engine:
    if not path.is_absolute() or path.name == ":memory:":
        raise OutboxError("tracking outbox path must be an absolute file path")
    if not path.parent.is_dir():
        raise OutboxError("tracking outbox directory does not exist")
    if not math.isfinite(busy_timeout_seconds) or not 0 < busy_timeout_seconds <= 30:
        raise OutboxError("tracking outbox busy timeout must be within (0, 30] seconds")

    engine = create_engine(
        URL.create("sqlite", database=str(path)),
        connect_args={"timeout": busy_timeout_seconds, "check_same_thread": False},
    )

    @event.listens_for(engine, "connect")
    def configure(dbapi_connection: sqlite3.Connection, _record: ConnectionPoolEntry) -> None:
        dbapi_connection.isolation_level = None
        with closing(dbapi_connection.cursor()) as cursor:
            cursor.execute("PRAGMA journal_mode=WAL")
            cursor.execute("PRAGMA synchronous=FULL")
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.execute(f"PRAGMA busy_timeout={int(busy_timeout_seconds * 1000)}")

    @event.listens_for(engine, "begin")
    def begin_immediate(conn: Connection) -> None:
        conn.exec_driver_sql("BEGIN IMMEDIATE")

    return engine


def ensure_outbox_schema(engine: Engine) -> None:
    with engine.begin() as conn:
        version = conn.exec_driver_sql("PRAGMA user_version").scalar_one()
        if version not in (0, OUTBOX_SCHEMA_VERSION):
            raise OutboxError("unsupported tracking outbox schema version")
        OUTBOX_METADATA.create_all(conn)
        conn.exec_driver_sql(f"PRAGMA user_version={OUTBOX_SCHEMA_VERSION}")


class RunKind(StrEnum):
    LIVE = "live"
    BACKFILL = "backfill"


class Outcome(StrEnum):
    DONE = "done"
    PARTIAL = "partial"
    FAILED = "failed"


class RowState(StrEnum):
    PENDING = "pending"
    FINALIZED = "finalized"
    STOPPED = "stopped"


class RunIdentity(StrEnum):
    UNRESOLVED = "unresolved"
    CREATE_UNCONFIRMED = "create_unconfirmed"
    RESOLVED = "resolved"


class EventKind(StrEnum):
    PROGRESS = "progress"
    TERMINAL = "terminal"


class EventState(StrEnum):
    PENDING = "pending"
    SENT = "sent"
    SUPERSEDED = "superseded"


class EnqueueResult(StrEnum):
    ADDED = "added"
    DUPLICATE = "duplicate"
    STALE = "stale"
    AFTER_TERMINAL = "after_terminal"
    CONFLICT = "conflict"
    NOT_REGISTERED = "not_registered"


class RecordMetric(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")
    key: str
    value: float
    step: InstanceOf[int] = 0


class RunOpening(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")
    analysis_key: str
    run_kind: RunKind
    run_name: str
    start_time_ms: int
    tags: dict[str, str]


class RunRecord(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")
    params: dict[str, str]
    tags: dict[str, str]
    metrics: list[RecordMetric]


class TerminalEvent(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")
    outcome: Outcome
    end_time_ms: int
    record: RunRecord


class OutboxEvent(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")
    seq: int
    event_id: str
    kind: EventKind
    state: EventState
    created_ms: int
    sent_ms: int | None
    chunks_done: int | None
    terminal: TerminalEvent | None


class OutboxRow(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")
    opening: RunOpening
    state: RowState
    stop_reason: str | None
    identity: RunIdentity
    create_attempts: int
    create_since_ms: int | None
    run_id: str | None
    artifact_uri: str | None
    duplicate_count: int
    attempts: int
    next_attempt_ms: int | None
    lease_owner: str | None
    lease_until_ms: int | None
    last_error: str | None
    created_ms: int
    updated_ms: int


FORBIDDEN_KEY_TOKENS = frozenset(
    {
        "url",
        "uri",
        "email",
        "title",
        "channel",
        "note",
        "notes",
        "memo",
        "token",
        "secret",
        "salt",
        "password",
        "cookie",
        "thumbnail",
        "artist",
    }
)
_RESERVED_TAGS = {"tracksync.analysis_key", "tracksync.outcome", "tracksync.finalized"}
_TAGS = TypeAdapter(dict[str, str])
_PROGRESS = TypeAdapter(dict[str, int])


def _validate_analysis(key: str, now_ms: int) -> None:
    if not re.fullmatch(r"[0-9a-f]{32}", key):
        raise OutboxPayloadError("analysis key must be 32 lowercase hex characters")
    if now_ms < 0:
        raise OutboxPayloadError("times must be non-negative")


def _validate_key(kind: str, key: str) -> None:
    if not re.fullmatch(r"[a-z0-9][a-z0-9_.\-/]{0,249}", key):
        raise OutboxPayloadError(f"{kind} key has an invalid format")
    if (
        not FORBIDDEN_KEY_TOKENS.isdisjoint(re.split(r"[._\-/]", key))
        or "user_id" in key
        or "source_id" in key
    ):
        raise OutboxPayloadError(f"{kind} key is not allowed for privacy")
    if kind == "tag" and key in _RESERVED_TAGS:
        raise OutboxPayloadError("tags must not set reserved tracksync keys")


def _validate_values(kind: str, values: dict[str, str]) -> None:
    for key, value in values.items():
        _validate_key(kind, key)
        if "://" in value or re.search(r"[^\s@]+@[^\s@]+\.[^\s@]+", value):
            raise OutboxPayloadError(f"{kind} value looks like a URL or email")


def _validate_opening(opening: RunOpening, now_ms: int) -> None:
    _validate_analysis(opening.analysis_key, min(now_ms, opening.start_time_ms))
    if opening.run_name != f"analysis-{opening.analysis_key[:8]}":
        raise OutboxPayloadError("run name must match the analysis key")
    _validate_values("tag", opening.tags)


def _validate_record(record: RunRecord) -> None:
    _validate_values("tag", record.tags)
    _validate_values("param", record.params)
    for metric in record.metrics:
        _validate_key("metric", metric.key)
        if not math.isfinite(metric.value):
            raise OutboxPayloadError("metric value must be finite")
        if isinstance(metric.step, bool) or metric.step < 0:
            raise OutboxPayloadError("metric step must be a non-negative integer")


def _register(conn: Connection, opening: RunOpening, now_ms: int) -> EnqueueResult:
    if conn.scalar(select(_RUNS.c.analysis_key).where(_RUNS.c.analysis_key == opening.analysis_key)):
        return EnqueueResult.DUPLICATE
    conn.execute(
        _RUNS.insert().values(
            analysis_key=opening.analysis_key,
            run_kind=opening.run_kind,
            run_name=opening.run_name,
            start_time_ms=opening.start_time_ms,
            opening_tags=json.dumps(opening.tags, sort_keys=True, separators=(",", ":")),
            state=RowState.PENDING,
            identity=RunIdentity.UNRESOLVED,
            next_attempt_ms=now_ms,
            created_ms=now_ms,
            updated_ms=now_ms,
        )
    )
    return EnqueueResult.ADDED


def _append(
    conn: Connection, key: str, kind: EventKind, event_id: str, body: str, now_ms: int
) -> EnqueueResult:
    matches = _EVENTS.c.analysis_key == key
    conn.execute(
        _EVENTS.update()
        .where(matches, _EVENTS.c.kind == EventKind.PROGRESS, _EVENTS.c.state == EventState.PENDING)
        .values(state=EventState.SUPERSEDED)
    )
    last = conn.scalar(select(func.max(_EVENTS.c.seq)).where(matches))
    conn.execute(
        _EVENTS.insert().values(
            analysis_key=key,
            seq=(last or 0) + 1,
            event_id=event_id,
            kind=kind,
            body=body,
            state=EventState.PENDING,
            created_ms=now_ms,
        )
    )
    conn.execute(
        _RUNS.update()
        .where(_RUNS.c.analysis_key == key, _RUNS.c.state == RowState.PENDING)
        .values(next_attempt_ms=func.coalesce(_RUNS.c.next_attempt_ms, now_ms), updated_ms=now_ms)
    )
    return EnqueueResult.ADDED


def _event_body(conn: Connection, key: str, event_id: str) -> str | None:
    body: str | None = conn.scalar(
        select(_EVENTS.c.body).where(_EVENTS.c.analysis_key == key, _EVENTS.c.event_id == event_id)
    )
    return body


class TrackingOutbox:
    def __init__(self, engine: Engine) -> None:
        self._engine = engine

    def register(self, opening: RunOpening, *, now_ms: int) -> EnqueueResult:
        _validate_opening(opening, now_ms)
        with self._engine.begin() as conn:
            return _register(conn, opening, now_ms)

    def add_progress(self, analysis_key: str, chunks_done: int, *, now_ms: int) -> EnqueueResult:
        _validate_analysis(analysis_key, now_ms)
        if isinstance(chunks_done, bool) or chunks_done < 0:
            raise OutboxPayloadError("progress chunks_done must be a non-negative integer")
        with self._engine.begin() as conn:
            state = conn.scalar(select(_RUNS.c.state).where(_RUNS.c.analysis_key == analysis_key))
            if state is None:
                return EnqueueResult.NOT_REGISTERED
            if state == RowState.FINALIZED or _event_body(conn, analysis_key, "terminal") is not None:
                return EnqueueResult.AFTER_TERMINAL
            event_id = f"progress:{chunks_done}"
            if _event_body(conn, analysis_key, event_id) is not None:
                return EnqueueResult.DUPLICATE
            # Accepted progress is strictly increasing, including superseded events.
            latest = conn.scalar(
                select(_EVENTS.c.body)
                .where(_EVENTS.c.analysis_key == analysis_key)
                .order_by(_EVENTS.c.seq.desc())
                .limit(1)
            )
            if latest is not None and chunks_done <= _PROGRESS.validate_json(latest)["chunks_done"]:
                return EnqueueResult.STALE
            body = json.dumps({"chunks_done": chunks_done}, separators=(",", ":"))
            return _append(conn, analysis_key, EventKind.PROGRESS, event_id, body, now_ms)

    def add_terminal(self, opening: RunOpening, terminal: TerminalEvent, *, now_ms: int) -> EnqueueResult:
        _validate_opening(opening, min(now_ms, terminal.end_time_ms))
        _validate_record(terminal.record)
        body = json.dumps(terminal.model_dump(mode="json"), sort_keys=True, separators=(",", ":"))
        with self._engine.begin() as conn:
            _register(conn, opening, now_ms)
            previous = _event_body(conn, opening.analysis_key, "terminal")
            if previous is not None:
                return EnqueueResult.DUPLICATE if previous == body else EnqueueResult.CONFLICT
            return _append(conn, opening.analysis_key, EventKind.TERMINAL, "terminal", body, now_ms)

    def snapshot(self, analysis_key: str) -> OutboxRow | None:
        with self._engine.begin() as conn:
            row = (
                conn.execute(select(_RUNS).where(_RUNS.c.analysis_key == analysis_key))
                .mappings()
                .one_or_none()
            )
            if row is None:
                return None
            fields = dict(row)
            opening = RunOpening(
                analysis_key=fields.pop("analysis_key"),
                run_kind=fields.pop("run_kind"),
                run_name=fields.pop("run_name"),
                start_time_ms=fields.pop("start_time_ms"),
                tags=_TAGS.validate_json(fields.pop("opening_tags")),
            )
            return OutboxRow(opening=opening, **fields)

    def events(self, analysis_key: str) -> list[OutboxEvent]:
        with self._engine.begin() as conn:
            rows = conn.execute(
                select(_EVENTS).where(_EVENTS.c.analysis_key == analysis_key).order_by(_EVENTS.c.seq)
            )
            return [
                OutboxEvent(
                    seq=row.seq,
                    event_id=row.event_id,
                    kind=row.kind,
                    state=row.state,
                    created_ms=row.created_ms,
                    sent_ms=row.sent_ms,
                    chunks_done=_PROGRESS.validate_json(row.body)["chunks_done"]
                    if row.kind == EventKind.PROGRESS
                    else None,
                    terminal=TerminalEvent.model_validate_json(row.body)
                    if row.kind == EventKind.TERMINAL
                    else None,
                )
                for row in rows
            ]
