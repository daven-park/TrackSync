"""Dedicated SQLite storage for the tracking outbox."""

from __future__ import annotations

import hashlib
import json
import math
import re
import secrets
import sqlite3
from contextlib import closing
from enum import StrEnum
from pathlib import Path

from pydantic import BaseModel, ConfigDict, InstanceOf, TypeAdapter
from sqlalchemy import (
    URL,
    BigInteger,
    Column,
    ColumnElement,
    Connection,
    Engine,
    ForeignKey,
    Integer,
    MetaData,
    RowMapping,
    String,
    Table,
    Text,
    UniqueConstraint,
    and_,
    create_engine,
    event,
    func,
    or_,
    select,
)
from sqlalchemy.pool import ConnectionPoolEntry

from setlister.tracking.rest import FailureKind, MlflowRun

LEASE_SECONDS = 120
OUTBOX_SCHEMA_VERSION = 2
ARTIFACT_SPOOL_MAX_BYTES = 8 * 1024 * 1024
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

_ARTIFACTS = Table(
    "tracking_outbox_artifacts",
    OUTBOX_METADATA,
    Column("analysis_key", String(32), ForeignKey(_RUNS.c.analysis_key), primary_key=True),
    Column("artifact_schema_version", String(8), nullable=False),
    Column("body", Text, nullable=False),
    Column("sha256", String(64), nullable=False),
    Column("size_bytes", Integer, nullable=False),
    Column("created_ms", BigInteger, nullable=False),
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
        if version not in (0, 1, OUTBOX_SCHEMA_VERSION):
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


class ArtifactSpool(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")
    artifact_schema_version: str
    body: str


class SpooledArtifacts(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")
    artifact_schema_version: str
    body: str
    sha256: str
    size_bytes: int
    created_ms: int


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


def _validate_spool(spool: ArtifactSpool) -> None:
    if not re.fullmatch(r"[1-9][0-9]{0,7}", spool.artifact_schema_version):
        raise OutboxPayloadError("artifact spool version has an invalid format")
    if not re.fullmatch(r"[\x20-\x7e]+", spool.body):
        raise OutboxPayloadError("artifact spool body must be printable ascii")
    if len(spool.body) > ARTIFACT_SPOOL_MAX_BYTES:
        raise OutboxPayloadError("artifact spool body exceeds the size limit")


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


class Claim(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")
    analysis_key: str
    owner: str
    lease_until_ms: int
    opening: RunOpening
    identity: RunIdentity
    run_id: str | None
    artifact_uri: str | None
    create_attempts: int
    create_since_ms: int | None
    attempts: int


def new_owner_token() -> str:
    return secrets.token_hex(16)


def _opening(row: RowMapping) -> RunOpening:
    return RunOpening(
        analysis_key=row["analysis_key"],
        run_kind=row["run_kind"],
        run_name=row["run_name"],
        start_time_ms=row["start_time_ms"],
        tags=_TAGS.validate_json(row["opening_tags"]),
    )


def _claim(conn: Connection, key: str) -> Claim:
    row = conn.execute(select(_RUNS).where(_RUNS.c.analysis_key == key)).mappings().one()
    return Claim(
        analysis_key=key,
        owner=row["lease_owner"],
        lease_until_ms=row["lease_until_ms"],
        opening=_opening(row),
        identity=row["identity"],
        run_id=row["run_id"],
        artifact_uri=row["artifact_uri"],
        create_attempts=row["create_attempts"],
        create_since_ms=row["create_since_ms"],
        attempts=row["attempts"],
    )


def _fence(claim: Claim, now_ms: int) -> ColumnElement[bool]:
    return and_(
        _RUNS.c.analysis_key == claim.analysis_key,
        _RUNS.c.lease_owner == claim.owner,
        _RUNS.c.lease_until_ms >= now_ms,
        _RUNS.c.state == RowState.PENDING,
    )


def _update_owned(conn: Connection, claim: Claim, now_ms: int, **values: object) -> None:
    result = conn.execute(_RUNS.update().where(_fence(claim, now_ms)).values(updated_ms=now_ms, **values))
    if not result.rowcount:
        raise LeaseLostError("tracking outbox lease was lost")


def _pending(key: str) -> ColumnElement[bool]:
    return and_(_EVENTS.c.analysis_key == key, _EVENTS.c.state == EventState.PENDING)


def _send_event(conn: Connection, claim: Claim, seq: int, now_ms: int) -> None:
    _update_owned(conn, claim, now_ms)
    result = conn.execute(
        _EVENTS.update()
        .where(
            _pending(claim.analysis_key),
            _EVENTS.c.seq == seq,
            select(_RUNS.c.analysis_key).where(_fence(claim, now_ms)).exists(),
        )
        .values(state=EventState.SENT, sent_ms=now_ms)
    )
    if not result.rowcount:
        raise OutboxError("event is not pending")


BACKOFF_BASE_SECONDS = 30
BACKOFF_CAP_SECONDS = 3600
MAX_ATTEMPTS = 48


class StopReason(StrEnum):
    PERMANENT = "permanent"
    ATTEMPTS_EXHAUSTED = "attempts_exhausted"
    PAYLOAD_INVALID = "payload_invalid"
    CREATE_UNCONFIRMED_LIMIT = "create_unconfirmed_limit"
    ARTIFACTS_ABSENT = "artifacts_absent"
    ARTIFACTS_UNSUPPORTED_VERSION = "artifacts_unsupported_version"
    ARTIFACTS_CORRUPT = "artifacts_corrupt"


def backoff_seconds(attempts: int) -> int:
    if isinstance(attempts, bool) or attempts < 1:
        raise ValueError("attempts must be a positive integer")
    return min(BACKOFF_BASE_SECONDS << (min(attempts, MAX_ATTEMPTS) - 1), BACKOFF_CAP_SECONDS)


def _sanitize_error(error: str) -> str:
    if not error or re.search(r"://|[@\x00-\x1f\x7f]", error):
        return "error_redacted"
    return error[:200]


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

    def add_terminal(
        self,
        opening: RunOpening,
        terminal: TerminalEvent,
        *,
        now_ms: int,
        artifact_spool: ArtifactSpool | None = None,
    ) -> EnqueueResult:
        _validate_opening(opening, min(now_ms, terminal.end_time_ms))
        _validate_record(terminal.record)
        if artifact_spool is not None:
            _validate_spool(artifact_spool)
        body = json.dumps(terminal.model_dump(mode="json"), sort_keys=True, separators=(",", ":"))
        with self._engine.begin() as conn:
            _register(conn, opening, now_ms)
            previous = _event_body(conn, opening.analysis_key, "terminal")
            if previous is not None:
                return EnqueueResult.DUPLICATE if previous == body else EnqueueResult.CONFLICT
            result = _append(conn, opening.analysis_key, EventKind.TERMINAL, "terminal", body, now_ms)
            if artifact_spool is not None:
                conn.execute(
                    _ARTIFACTS.insert().values(
                        analysis_key=opening.analysis_key,
                        artifact_schema_version=artifact_spool.artifact_schema_version,
                        body=artifact_spool.body,
                        sha256=hashlib.sha256(artifact_spool.body.encode("ascii")).hexdigest(),
                        size_bytes=len(artifact_spool.body),
                        created_ms=now_ms,
                    )
                )
            return result

    def artifact_spool(self, analysis_key: str) -> SpooledArtifacts | None:
        with self._engine.begin() as conn:
            row = (
                conn.execute(select(_ARTIFACTS).where(_ARTIFACTS.c.analysis_key == analysis_key))
                .mappings()
                .one_or_none()
            )
            if row is None:
                return None
            return SpooledArtifacts(**{name: row[name] for name in SpooledArtifacts.model_fields})

    def snapshot(self, analysis_key: str) -> OutboxRow | None:
        with self._engine.begin() as conn:
            row = (
                conn.execute(select(_RUNS).where(_RUNS.c.analysis_key == analysis_key))
                .mappings()
                .one_or_none()
            )
            if row is None:
                return None
            fields = {name: row[name] for name in OutboxRow.model_fields if name != "opening"}
            return OutboxRow(opening=_opening(row), **fields)

    def events(self, analysis_key: str) -> list[OutboxEvent]:
        return self._events(_EVENTS.c.analysis_key == analysis_key)

    def pending_events(self, claim: Claim) -> list[OutboxEvent]:
        return self._events(_pending(claim.analysis_key))

    def _events(self, condition: ColumnElement[bool]) -> list[OutboxEvent]:
        with self._engine.begin() as conn:
            rows = conn.execute(select(_EVENTS).where(condition).order_by(_EVENTS.c.seq))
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

    def claim_next(self, owner: str, *, now_ms: int, analysis_key: str | None = None) -> Claim | None:
        if not re.fullmatch(r"[0-9a-f]{32}", owner):
            raise OutboxError("lease owner must be 32 lowercase hex characters")
        with self._engine.begin() as conn:
            query = (
                select(_RUNS.c.analysis_key)
                .where(
                    _RUNS.c.state == RowState.PENDING,
                    _RUNS.c.next_attempt_ms.is_not(None),
                    _RUNS.c.next_attempt_ms <= now_ms,
                    or_(_RUNS.c.lease_until_ms.is_(None), _RUNS.c.lease_until_ms < now_ms),
                )
                .order_by(_RUNS.c.next_attempt_ms, _RUNS.c.created_ms, _RUNS.c.analysis_key)
                .limit(1)
            )
            if analysis_key is not None:
                query = query.where(_RUNS.c.analysis_key == analysis_key)
            key = conn.scalar(query)
            if key is None:
                return None
            conn.execute(
                _RUNS.update()
                .where(_RUNS.c.analysis_key == key)
                .values(lease_owner=owner, lease_until_ms=now_ms + LEASE_SECONDS * 1000, updated_ms=now_ms)
            )
            return _claim(conn, key)

    def renew(self, claim: Claim, *, now_ms: int) -> Claim:
        with self._engine.begin() as conn:
            _update_owned(conn, claim, now_ms, lease_until_ms=now_ms + LEASE_SECONDS * 1000)
            return _claim(conn, claim.analysis_key)

    def set_run_id(self, claim: Claim, run: MlflowRun, *, duplicate_count: int, now_ms: int) -> Claim:
        with self._engine.begin() as conn:
            fence = _fence(claim, now_ms)
            result = conn.execute(
                _RUNS.update()
                .where(fence, or_(_RUNS.c.run_id.is_(None), _RUNS.c.run_id == run.run_id))
                .values(
                    identity=RunIdentity.RESOLVED,
                    run_id=run.run_id,
                    artifact_uri=run.artifact_uri,
                    duplicate_count=duplicate_count,
                    updated_ms=now_ms,
                )
            )
            if not result.rowcount:
                if conn.scalar(select(_RUNS.c.analysis_key).where(fence)) is None:
                    raise LeaseLostError("tracking outbox lease was lost")
                raise OutboxError("run id is already fixed")
            return _claim(conn, claim.analysis_key)

    def mark_create_intent(self, claim: Claim, *, now_ms: int) -> Claim:
        with self._engine.begin() as conn:
            _update_owned(
                conn,
                claim,
                now_ms,
                identity=RunIdentity.CREATE_UNCONFIRMED,
                create_attempts=_RUNS.c.create_attempts + 1,
                create_since_ms=now_ms,
            )
            return _claim(conn, claim.analysis_key)

    def clear_create_intent(self, claim: Claim, *, now_ms: int) -> Claim:
        with self._engine.begin() as conn:
            _update_owned(conn, claim, now_ms, identity=RunIdentity.UNRESOLVED)
            return _claim(conn, claim.analysis_key)

    def mark_event_sent(self, claim: Claim, seq: int, *, now_ms: int) -> None:
        with self._engine.begin() as conn:
            try:
                _send_event(conn, claim, seq, now_ms)
            except LeaseLostError:
                raise
            except OutboxError:
                state = conn.scalar(
                    select(_EVENTS.c.state).where(
                        _EVENTS.c.analysis_key == claim.analysis_key, _EVENTS.c.seq == seq
                    )
                )
                if state != EventState.SUPERSEDED:
                    raise

    def finalize(self, claim: Claim, seq: int, *, now_ms: int) -> None:
        with self._engine.begin() as conn:
            _send_event(conn, claim, seq, now_ms)
            _update_owned(
                conn,
                claim,
                now_ms,
                state=RowState.FINALIZED,
                attempts=0,
                next_attempt_ms=None,
                lease_owner=None,
                lease_until_ms=None,
                last_error=None,
            )
            conn.execute(_ARTIFACTS.delete().where(_ARTIFACTS.c.analysis_key == claim.analysis_key))

    def release(self, claim: Claim, *, now_ms: int) -> None:
        with self._engine.begin() as conn:
            pending = conn.scalar(select(_EVENTS.c.seq).where(_pending(claim.analysis_key)).limit(1))
            _update_owned(
                conn,
                claim,
                now_ms,
                attempts=0,
                last_error=None,
                lease_owner=None,
                lease_until_ms=None,
                next_attempt_ms=now_ms if pending is not None else None,
            )

    def record_failure(self, claim: Claim, kind: FailureKind, error: str, *, now_ms: int) -> RowState:
        with self._engine.begin() as conn:
            previous = conn.scalar(select(_RUNS.c.attempts).where(_fence(claim, now_ms)))
            if previous is None:
                raise LeaseLostError("tracking outbox lease was lost")
            attempts = previous + 1
            reason = None
            if kind == FailureKind.PERMANENT:
                reason = StopReason.PERMANENT
            elif attempts >= MAX_ATTEMPTS:
                reason = StopReason.ATTEMPTS_EXHAUSTED
            state = RowState.STOPPED if reason else RowState.PENDING
            _update_owned(
                conn,
                claim,
                now_ms,
                state=state,
                stop_reason=reason,
                attempts=attempts,
                next_attempt_ms=None if reason else now_ms + backoff_seconds(attempts) * 1000,
                last_error=_sanitize_error(error),
                lease_owner=None,
                lease_until_ms=None,
            )
            return state

    def stop(self, claim: Claim, reason: StopReason, error: str, *, now_ms: int) -> None:
        with self._engine.begin() as conn:
            _update_owned(
                conn,
                claim,
                now_ms,
                state=RowState.STOPPED,
                stop_reason=reason,
                next_attempt_ms=None,
                last_error=_sanitize_error(error),
                lease_owner=None,
                lease_until_ms=None,
            )

    def requeue(self, analysis_key: str, *, now_ms: int) -> bool:
        with self._engine.begin() as conn:
            result = conn.execute(
                _RUNS.update()
                .where(_RUNS.c.analysis_key == analysis_key, _RUNS.c.state == RowState.STOPPED)
                .values(
                    state=RowState.PENDING,
                    stop_reason=None,
                    attempts=0,
                    create_attempts=0,
                    last_error=None,
                    next_attempt_ms=now_ms,
                    lease_owner=None,
                    lease_until_ms=None,
                    updated_ms=now_ms,
                )
            )
            return result.rowcount == 1
