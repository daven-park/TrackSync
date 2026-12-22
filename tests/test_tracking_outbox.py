"""Exercise the tracking outbox against isolated SQLite files."""

from __future__ import annotations

import sqlite3
from contextlib import closing
from pathlib import Path

import pytest
from sqlalchemy import func, select
from sqlalchemy.exc import OperationalError

from setlister.tracking import outbox as ob
from setlister.tracking.outbox import OutboxError, ensure_outbox_schema, make_outbox_engine

pytestmark = pytest.mark.integration


def test_outbox_engine_uses_durable_serialized_sqlite(tmp_path: Path) -> None:
    path = tmp_path / "outbox.db"
    engine = make_outbox_engine(path)
    assert not path.exists()
    other = make_outbox_engine(path, busy_timeout_seconds=0.1)
    try:
        ensure_outbox_schema(engine)
        ensure_outbox_schema(engine)
        with engine.begin() as conn:
            assert conn.exec_driver_sql("PRAGMA journal_mode").scalar_one() == "wal"
            assert conn.exec_driver_sql("PRAGMA synchronous").scalar_one() == 2
            assert conn.exec_driver_sql("PRAGMA foreign_keys").scalar_one() == 1
            assert conn.exec_driver_sql("PRAGMA user_version").scalar_one() == 1
            assert conn.exec_driver_sql("PRAGMA busy_timeout").scalar_one() == 2000
            tables = conn.exec_driver_sql("SELECT name FROM sqlite_master WHERE type='table'")
            assert set(tables.scalars()) == {"tracking_outbox_runs", "tracking_outbox_events"}

        with engine.begin(), pytest.raises(OperationalError, match="database is locked"), other.begin():
            pytest.fail("second writer acquired the lock")
        with other.begin() as conn:
            assert conn.exec_driver_sql("PRAGMA busy_timeout").scalar_one() == 100
    finally:
        other.dispose()
        engine.dispose()


_PATH_ERROR = "tracking outbox path must be an absolute file path"
_TIMEOUT_ERROR = "tracking outbox busy timeout must be within (0, 30] seconds"


@pytest.mark.parametrize(
    ("location", "timeout", "message"),
    [
        ("relative", 2, _PATH_ERROR),
        ("memory", 2, _PATH_ERROR),
        ("absolute_memory", 2, _PATH_ERROR),
        ("missing", 2, "tracking outbox directory does not exist"),
        ("file", 0, _TIMEOUT_ERROR),
        ("file", 31, _TIMEOUT_ERROR),
        ("file", float("nan"), _TIMEOUT_ERROR),
        ("file", float("inf"), _TIMEOUT_ERROR),
        ("version", 2, "unsupported tracking outbox schema version"),
    ],
)
def test_outbox_engine_rejects_unsafe_locations_and_versions(
    tmp_path: Path, location: str, timeout: float, message: str
) -> None:
    path = tmp_path / "outbox.db"
    if location == "version":
        with closing(sqlite3.connect(path)) as db:
            db.execute("PRAGMA user_version=7")
        engine = make_outbox_engine(path)
        try:
            with pytest.raises(OutboxError) as caught:
                ensure_outbox_schema(engine)
        finally:
            engine.dispose()
        with closing(sqlite3.connect(path)) as db:
            assert db.execute("PRAGMA user_version").fetchone() == (7,)
            assert db.execute("SELECT name FROM sqlite_master").fetchall() == []
    else:
        paths = {
            "relative": Path("outbox.db"),
            "memory": Path(":memory:"),
            "absolute_memory": tmp_path / ":memory:",
            "missing": tmp_path / "missing" / "outbox.db",
            "file": path,
        }
        with pytest.raises(OutboxError) as caught:
            make_outbox_engine(paths[location], busy_timeout_seconds=timeout)
        assert not (tmp_path / "missing").exists()
        assert not path.exists()
    assert str(caught.value) == message
    assert str(tmp_path) not in str(caught.value)


_KEY = "0" * 32


def _opening(key: str = _KEY) -> ob.RunOpening:
    return ob.RunOpening(
        analysis_key=key,
        run_kind=ob.RunKind.LIVE,
        run_name=f"analysis-{key[:8]}",
        start_time_ms=1,
        tags={"tracksync.terminal_at_source": "true"},
    )


def _terminal() -> ob.TerminalEvent:
    return ob.TerminalEvent(
        outcome=ob.Outcome.DONE,
        end_time_ms=10,
        record=ob.RunRecord(
            params={"classifier.checkpoint_sha256": "abc"},
            tags={},
            metrics=[ob.RecordMetric(key="tracks.auto_titled", value=2)],
        ),
    )


def test_events_are_idempotent_ordered_and_terminal_wins(tmp_path: Path) -> None:
    engine = make_outbox_engine(tmp_path / "outbox.db")
    try:
        ensure_outbox_schema(engine)
        box = ob.TrackingOutbox(engine)
        opening = _opening()
        terminal = _terminal()
        result = ob.EnqueueResult
        assert box.snapshot(_KEY) is None
        assert box.add_progress(_KEY, 3, now_ms=1) == result.NOT_REGISTERED
        assert box.register(opening, now_ms=2) == result.ADDED
        row = box.snapshot(_KEY)
        assert row and row.opening == opening and row.state == ob.RowState.PENDING
        assert row.identity == ob.RunIdentity.UNRESOLVED and row.next_attempt_ms == 2
        assert box.register(opening.model_copy(update={"start_time_ms": 2}), now_ms=3) == result.DUPLICATE
        assert box.snapshot(_KEY) == row
        assert box.add_progress(_KEY, 3, now_ms=3) == result.ADDED
        assert box.add_progress(_KEY, 3, now_ms=4) == result.DUPLICATE
        assert box.add_progress(_KEY, 5, now_ms=5) == result.ADDED
        assert box.add_progress(_KEY, 4, now_ms=6) == result.STALE
        assert box.add_progress(_KEY, 3, now_ms=7) == result.DUPLICATE
        assert [(e.seq, e.chunks_done, e.state) for e in box.events(_KEY)] == [
            (1, 3, "superseded"),
            (2, 5, "pending"),
        ]
        assert box.add_terminal(opening, terminal, now_ms=10) == result.ADDED
        assert box.add_terminal(opening, terminal, now_ms=11) == result.DUPLICATE
        failed = terminal.model_copy(update={"outcome": ob.Outcome.FAILED})
        assert box.add_terminal(opening, failed, now_ms=12) == result.CONFLICT
        assert box.add_progress(_KEY, 6, now_ms=13) == result.AFTER_TERMINAL
        events = box.events(_KEY)
        assert [(e.seq, e.event_id, e.state) for e in events] == [
            (1, "progress:3", "superseded"),
            (2, "progress:5", "superseded"),
            (3, "terminal", "pending"),
        ]
        assert events[-1].terminal == terminal and events[-1].created_ms == 10
        other = _opening("1" * 32)
        assert box.add_terminal(other, terminal, now_ms=14) == result.ADDED
        row = box.snapshot(other.analysis_key)
        assert row and row.opening == other
        assert [e.seq for e in box.events(other.analysis_key)] == [1]
        runs = ob.OUTBOX_METADATA.tables["tracking_outbox_runs"]
        third = "2" * 32
        assert box.register(_opening(third), now_ms=15) == result.ADDED
        for n, state, due, expected in [
            (1, "pending", 99, 99),
            (2, "pending", None, 16),
            (3, "stopped", None, None),
        ]:
            with engine.begin() as conn:
                conn.execute(
                    runs.update().where(runs.c.analysis_key == third).values(state=state, next_attempt_ms=due)
                )
            assert box.add_progress(third, n, now_ms=16) == result.ADDED
            row = box.snapshot(third)
            assert row and row.next_attempt_ms == expected
        with engine.begin() as conn:
            conn.execute(runs.update().where(runs.c.analysis_key == third).values(state="finalized"))
        assert box.add_progress(third, 4, now_ms=17) == result.AFTER_TERMINAL
    finally:
        engine.dispose()


@pytest.mark.parametrize(
    ("case", "message"),
    [
        ("key", "analysis key must be 32 lowercase hex characters"),
        ("name", "run name must match the analysis key"),
        ("start", "times must be non-negative"),
        ("end", "times must be non-negative"),
        ("now", "times must be non-negative"),
        ("bool", "progress chunks_done must be a non-negative integer"),
        ("negative", "progress chunks_done must be a non-negative integer"),
        ("source_url", "tag key is not allowed for privacy"),
        ("user.email", "tag key is not allowed for privacy"),
        ("note", "tag key is not allowed for privacy"),
        ("Bad Key", "tag key has an invalid format"),
        ("channel_name", "param key is not allowed for privacy"),
        ("track.title", "metric key is not allowed for privacy"),
        ("xsource_id", "tag key is not allowed for privacy"),
        ("xuser_id", "tag key is not allowed for privacy"),
        ("reserved", "tags must not set reserved tracksync keys"),
        ("terminal", "tags must not set reserved tracksync keys"),
        ("url", "tag value looks like a URL or email"),
        ("email", "param value looks like a URL or email"),
        ("nan", "metric value must be finite"),
        ("inf", "metric value must be finite"),
        ("step", "metric step must be a non-negative integer"),
        ("bool_step", "metric step must be a non-negative integer"),
    ],
)
def test_private_or_reserved_payload_is_rejected_before_writing(
    tmp_path: Path, case: str, message: str
) -> None:
    engine = make_outbox_engine(tmp_path / "outbox.db")

    def counts() -> list[int]:
        with engine.begin() as conn:
            return [
                conn.scalar(select(func.count()).select_from(table)) or 0
                for table in ob.OUTBOX_METADATA.sorted_tables
            ]

    try:
        ensure_outbox_schema(engine)
        box = ob.TrackingOutbox(engine)
        opening = _opening()
        terminal = _terminal()
        before = counts()
        with pytest.raises(ob.OutboxPayloadError) as caught:
            if case in ("bool", "negative"):
                box.add_progress(_KEY, True if case == "bool" else -1, now_ms=2)
            elif case in ("key", "name", "start", "now"):
                box.register(
                    opening.model_copy(
                        update={
                            "analysis_key": "ABC" if case == "key" else _KEY,
                            "run_name": "wrong" if case == "name" else opening.run_name,
                            "start_time_ms": -1 if case == "start" else 1,
                        }
                    ),
                    now_ms=-1 if case == "now" else 2,
                )
            elif case in (
                "reserved",
                "url",
                "source_url",
                "user.email",
                "note",
                "Bad Key",
                "xsource_id",
                "xuser_id",
            ):
                tag = {"reserved": "tracksync.outcome", "url": "safe"}.get(case, case)
                opening.tags[tag] = "https://example.invalid/x" if case == "url" else "ok"
                box.register(opening, now_ms=2)
            else:
                record = terminal.record
                if case == "terminal":
                    record.tags["tracksync.outcome"] = "done"
                elif case == "end":
                    terminal = terminal.model_copy(update={"end_time_ms": -1})
                elif case in ("channel_name", "email"):
                    record.params["channel_name" if case == "channel_name" else "safe"] = "a@b.co"
                else:
                    step = True if case == "bool_step" else -1 if case == "step" else 0
                    record.metrics.append(
                        ob.RecordMetric(
                            key="track.title" if case == "track.title" else "safe",
                            value=float(case) if case in ("nan", "inf") else 1,
                            step=step,
                        )
                    )
                box.add_terminal(opening, terminal, now_ms=10)
        assert str(caught.value) == message
        assert "example.invalid" not in str(caught.value) and "a@b.co" not in str(caught.value)
        assert counts() == before == [0, 0]
        assert box.add_terminal(_opening(), _terminal(), now_ms=10) == ob.EnqueueResult.ADDED
    finally:
        engine.dispose()
