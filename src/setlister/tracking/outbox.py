"""Dedicated SQLite storage for the tracking outbox."""

from __future__ import annotations

import math
import sqlite3
from contextlib import closing
from pathlib import Path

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
