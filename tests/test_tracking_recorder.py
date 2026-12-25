"""Check the recorder boundary with a real, isolated outbox."""

import ast
import logging
import sqlite3
import time
from contextlib import closing
from datetime import UTC, datetime, timedelta, timezone
from pathlib import Path

import pytest

from setlister.tracking.config import TrackingConfig
from setlister.tracking.keys import analysis_key
from setlister.tracking.outbox import (
    Outcome,
    RunRecord,
    TrackingOutbox,
    ensure_outbox_schema,
    make_outbox_engine,
)
from setlister.tracking.rest import FailureKind, Operation, TrackingTransportError

pytestmark = pytest.mark.integration


def test_recorder_is_absent_when_disabled_and_never_raises(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    from setlister.tracking import recorder

    path = tmp_path / "outbox.db"
    assert recorder.open_recorder(None, path) is None
    assert not any(tmp_path.iterdir())
    config = TrackingConfig(
        uri="http://mlflow:5000",
        experiment="TrackSync/service-analysis-dev",
        salt=b"s" * 32,
        timeout_seconds=5.0,
        git_sha=None,
    )
    assert recorder.open_recorder(config, tmp_path / "missing" / "outbox.db") is None
    assert caplog.record_tuples == [
        ("setlister.tracking", logging.WARNING, "tracking recorder open_recorder skipped: OutboxError")
    ]
    caplog.clear()
    active = recorder.open_recorder(config, path)
    assert active is not None
    dt = datetime(2026, 1, 1)
    record = RunRecord(params={}, tags={}, metrics=[])

    def finish(target: recorder.OutboxRecorder, source: int, outcome: Outcome) -> bool:
        return target.analysis_finished(
            source, dt, started_at=dt, tags={}, outcome=outcome, ended_at=dt, record=record
        )

    assert active.analysis_started(1, dt, started_at=dt, tags={})
    assert active.analysis_progress(1, dt, chunks_done=2, at=dt)
    assert active.analysis_progress(1, dt, chunks_done=2, at=dt)
    assert not active.analysis_progress(1, dt, chunks_done=1, at=dt)
    assert finish(active, 1, Outcome.DONE)
    assert not finish(active, 1, Outcome.FAILED)
    assert finish(active, 2, Outcome.DONE)
    assert not caplog.records

    engine = make_outbox_engine(path, busy_timeout_seconds=0.2)
    try:
        box = TrackingOutbox(engine)
        limited = recorder.OutboxRecorder(box, salt=config.salt)
        with closing(sqlite3.connect(path)) as lock:
            lock.execute("BEGIN IMMEDIATE")
            for call in (
                lambda: limited.analysis_started(3, dt, started_at=dt, tags={}),
                lambda: limited.analysis_progress(3, dt, chunks_done=1, at=dt),
                lambda: finish(limited, 3, Outcome.DONE),
            ):
                before = time.monotonic()
                assert call() is False
                assert time.monotonic() - before < 1.5

        invalid = recorder.OutboxRecorder(box, salt=b"s" * 31)
        assert not invalid.analysis_started(3, dt, started_at=dt, tags={})
        assert not limited.analysis_started(3, dt, started_at=dt, tags={"title": "private"})
        assert caplog.messages == [
            "tracking recorder analysis_started skipped: OperationalError",
            "tracking recorder analysis_progress skipped: OperationalError",
            "tracking recorder analysis_finished skipped: OperationalError",
            "tracking recorder analysis_started skipped: AnalysisKeyError",
            "tracking recorder analysis_started skipped: OutboxPayloadError",
        ]
        assert all(r.levelno == logging.WARNING and not r.exc_info for r in caplog.records)
    finally:
        engine.dispose()

    tree = ast.parse(Path(recorder.__file__).read_text(encoding="utf-8"))
    imports = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imports.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            module = node.module or ""
            imports.add(module)
            imports.update(f"{module}.{alias.name}" for alias in node.names)
    assert not {"httpx", "rest", "sender"}.intersection(part for name in imports for part in name.split("."))


def test_recorder_keeps_only_anonymous_values(tmp_path: Path, caplog: pytest.LogCaptureFixture) -> None:
    from setlister.tracking.recorder import OutboxRecorder

    path = tmp_path / "outbox.db"
    engine = make_outbox_engine(path)
    salt = b"q" * 32
    source = 987654321
    dt = datetime(2031, 7, 9, 8, 7, 6, 543210)
    aware = dt.replace(tzinfo=UTC).astimezone(timezone(timedelta(hours=9)))
    key = analysis_key(salt, source, dt)
    ms = (dt - datetime(1970, 1, 1)) // timedelta(milliseconds=1)
    caplog.set_level(logging.DEBUG, logger="setlister.tracking")
    try:
        ensure_outbox_schema(engine)
        box = TrackingOutbox(engine)
        active = OutboxRecorder(box, salt=salt)
        assert active.analysis_started(source, dt, started_at=aware, tags={})
        assert active.analysis_progress(source, aware, chunks_done=2, at=dt + timedelta(seconds=1))
        assert active.analysis_finished(
            source,
            dt,
            started_at=dt,
            tags={},
            outcome=Outcome.DONE,
            ended_at=dt + timedelta(seconds=2),
            record=RunRecord(params={}, tags={}, metrics=[]),
        )
        row = box.snapshot(key)
        assert row is not None and row.opening.start_time_ms == row.created_ms == ms
        progress, terminal = box.events(key)
        assert progress.created_ms == ms + 1000
        assert terminal.terminal is not None
        assert terminal.terminal.end_time_ms == terminal.created_ms == ms + 2000
        now = ms + 3000
        claim = box.claim_next("a" * 32, now_ms=now)
        assert claim is not None
        error = TrackingTransportError(Operation.CREATE_RUN, FailureKind.UNKNOWN_OUTCOME, 503)
        box.record_failure(claim, FailureKind.TRANSIENT, str(error), now_ms=now)
        row = box.snapshot(key)
        assert row is not None and row.last_error == "MLflow create_run failed: unknown_outcome (HTTP 503)"
        assert not active.analysis_started(source, dt, started_at=dt, tags={"title": "987654321"})
    finally:
        engine.dispose()

    with closing(sqlite3.connect(path)) as conn:
        stored = str(conn.execute("SELECT * FROM tracking_outbox_runs").fetchall())
        stored += str(conn.execute("SELECT * FROM tracking_outbox_events").fetchall())
    assert key in stored and f"analysis-{key[:8]}" in stored
    assert caplog.messages == ["tracking recorder analysis_started skipped: OutboxPayloadError"]
    for raw in ("987654321", "2031-07-09", "qqqq", "mlflow:5000"):
        assert raw not in stored + caplog.text
