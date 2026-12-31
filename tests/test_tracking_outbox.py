"""Exercise the tracking outbox against isolated SQLite files."""

from __future__ import annotations

import re
import sqlite3
import threading
from collections.abc import Callable, Iterator
from contextlib import closing
from pathlib import Path

import pytest
from sqlalchemy import func, select
from sqlalchemy.exc import OperationalError

from setlister.tracking import outbox as ob
from setlister.tracking.outbox import OutboxError, ensure_outbox_schema, make_outbox_engine
from setlister.tracking.rest import FailureKind, MlflowRun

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
            assert conn.exec_driver_sql("PRAGMA user_version").scalar_one() == 2
            assert conn.exec_driver_sql("PRAGMA busy_timeout").scalar_one() == 2000
            tables = conn.exec_driver_sql("SELECT name FROM sqlite_master WHERE type='table'")
            assert set(tables.scalars()) == {
                "tracking_outbox_runs",
                "tracking_outbox_events",
                "tracking_outbox_artifacts",
            }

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
        assert counts() == before == [0, 0, 0]
        assert box.add_terminal(_opening(), _terminal(), now_ms=10) == ob.EnqueueResult.ADDED
    finally:
        engine.dispose()


def test_only_one_owner_claims_a_due_row(tmp_path: Path) -> None:
    path = tmp_path / "outbox.db"
    engines = [make_outbox_engine(path) for _ in range(2)]
    try:
        ensure_outbox_schema(engines[0])
        box = ob.TrackingOutbox(engines[0])
        box.register(_opening(), now_ms=10)
        owners = [ob.new_owner_token(), ob.new_owner_token()]
        assert owners[0] != owners[1]
        assert all(re.fullmatch("[0-9a-f]{32}", token) for token in owners)
        with pytest.raises(OutboxError, match="lease owner must be 32 lowercase hex characters"):
            box.claim_next("X", now_ms=10)
        assert box.claim_next(owners[0], now_ms=9) is None
        barrier = threading.Barrier(2)
        results: dict[str, ob.Claim | None] = {}

        def race(index: int) -> None:
            sender = ob.TrackingOutbox(engines[index])
            barrier.wait(timeout=10)
            results[owners[index]] = sender.claim_next(owners[index], now_ms=10)

        threads = [threading.Thread(target=race, args=(i,)) for i in range(2)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(timeout=10)
            assert not thread.is_alive()
        assert len(results) == 2
        (winner,) = [c for c in results.values() if c is not None]
        assert results[winner.owner] == winner and winner.opening == _opening()
        assert winner.lease_until_ms == 120010
        (other,) = [owner for owner in owners if owner != winner.owner]
        assert box.claim_next(other, now_ms=120010) is None
        takeover = box.claim_next(other, now_ms=120011)
        assert takeover and takeover.owner == other and takeover.analysis_key == _KEY
        box.release(takeover, now_ms=120012)
        assert box.claim_next(other, now_ms=120012) is None
        runs = ob.OUTBOX_METADATA.tables["tracking_outbox_runs"]
        for state in (ob.RowState.FINALIZED, ob.RowState.STOPPED):
            with engines[0].begin() as conn:
                conn.execute(runs.update().values(state=state, next_attempt_ms=1))
            assert box.claim_next(other, now_ms=120012) is None

        for digit, created in [("4", 1), ("3", 2), ("2", 2), ("1", 3)]:
            box.register(_opening(digit * 32), now_ms=created)
        with engines[0].begin() as conn:
            conn.execute(runs.update().where(runs.c.analysis_key != "1" * 32).values(next_attempt_ms=4))
        for digit in "1423":
            claim = box.claim_next(other, now_ms=5)
            assert claim and claim.analysis_key == digit * 32
    finally:
        for engine in engines:
            engine.dispose()


def test_mark_event_sent_ignores_a_superseded_progress_event(tmp_path: Path) -> None:
    engine = make_outbox_engine(tmp_path / "outbox.db")
    try:
        ensure_outbox_schema(engine)
        box = ob.TrackingOutbox(engine)
        box.register(_opening(), now_ms=1)
        box.add_progress(_KEY, 1, now_ms=2)
        claim = box.claim_next("a" * 32, now_ms=3)
        assert claim is not None
        box.add_progress(_KEY, 2, now_ms=4)

        box.mark_event_sent(claim, 1, now_ms=5)

        assert [(event.seq, event.chunks_done, event.state, event.sent_ms) for event in box.events(_KEY)] == [
            (1, 1, ob.EventState.SUPERSEDED, None),
            (2, 2, ob.EventState.PENDING, None),
        ]
    finally:
        engine.dispose()


_RUN = MlflowRun(run_id="r1", start_time=1, artifact_uri="mlflow-artifacts:/1/r1/artifacts")


@pytest.mark.parametrize(
    "write",
    [
        pytest.param(lambda b, c, t: b.renew(c, now_ms=t), id="renew"),
        pytest.param(lambda b, c, t: b.set_run_id(c, _RUN, duplicate_count=1, now_ms=t), id="set_run_id"),
        pytest.param(lambda b, c, t: b.mark_create_intent(c, now_ms=t), id="mark_create_intent"),
        pytest.param(lambda b, c, t: b.clear_create_intent(c, now_ms=t), id="clear_create_intent"),
        pytest.param(lambda b, c, t: b.mark_event_sent(c, 1, now_ms=t), id="mark_event_sent"),
        pytest.param(lambda b, c, t: b.finalize(c, 1, now_ms=t), id="finalize"),
        pytest.param(lambda b, c, t: b.release(c, now_ms=t), id="release"),
    ],
)
def test_writes_without_the_lease_are_fenced(
    tmp_path: Path, write: Callable[[ob.TrackingOutbox, ob.Claim, int], object]
) -> None:
    engine = make_outbox_engine(tmp_path / "outbox.db")
    try:
        ensure_outbox_schema(engine)
        box = ob.TrackingOutbox(engine)
        box.register(_opening(), now_ms=1)
        box.add_progress(_KEY, 1, now_ms=2)
        runs = ob.OUTBOX_METADATA.tables["tracking_outbox_runs"]
        with engine.begin() as conn:
            conn.execute(runs.update().values(attempts=3, last_error="retry"))
        stale = box.claim_next("a" * 32, now_ms=3)
        assert stale and stale.attempts == 3
        now = stale.lease_until_ms + 1
        with pytest.raises(ob.LeaseLostError):
            write(box, stale, now)
        current = box.claim_next("b" * 32, now_ms=now)
        assert current
        before = box.snapshot(_KEY), box.events(_KEY)
        with pytest.raises(ob.LeaseLostError, match="tracking outbox lease was lost"):
            write(box, stale, now)
        assert before == (box.snapshot(_KEY), box.events(_KEY))

        now = current.lease_until_ms
        current = box.renew(current, now_ms=now)
        assert current.lease_until_ms == now + 120000
        current = box.mark_create_intent(current, now_ms=now)
        current = box.mark_create_intent(current, now_ms=now + 1)
        assert current.identity == ob.RunIdentity.CREATE_UNCONFIRMED
        assert current.create_attempts == 2 and current.create_since_ms == now + 1
        current = box.clear_create_intent(current, now_ms=now + 2)
        assert current.identity == ob.RunIdentity.UNRESOLVED and current.create_attempts == 2
        current = box.set_run_id(current, _RUN, duplicate_count=1, now_ms=now + 3)
        assert current.identity == ob.RunIdentity.RESOLVED
        assert current.run_id == "r1" and current.artifact_uri == _RUN.artifact_uri
        assert box.set_run_id(current, _RUN, duplicate_count=1, now_ms=now + 4) == current
        with pytest.raises(OutboxError, match="run id is already fixed"):
            box.set_run_id(
                current, _RUN.model_copy(update={"run_id": "r2"}), duplicate_count=0, now_ms=now + 5
            )
        box.release(current, now_ms=now + 6)
        row = box.snapshot(_KEY)
        assert row and row.next_attempt_ms == now + 6 and row.attempts == 0 and row.last_error is None
        assert row.lease_owner is None and row.lease_until_ms is None
        assert row.run_id == "r1" and row.duplicate_count == 1
        current = box.claim_next("c" * 32, now_ms=now + 6)
        assert current and box.pending_events(current) == box.events(_KEY)
        box.mark_event_sent(current, 1, now_ms=now + 7)
        assert box.events(_KEY)[0].sent_ms == now + 7
        with pytest.raises(OutboxError, match="event is not pending"):
            box.mark_event_sent(current, 1, now_ms=now + 8)
        assert not box.pending_events(current)
        box.release(current, now_ms=now + 9)
        row = box.snapshot(_KEY)
        assert row and row.next_attempt_ms is None and row.attempts == 0
        box.add_terminal(_opening(), _terminal(), now_ms=now + 10)
        current = box.claim_next("d" * 32, now_ms=now + 10)
        assert current and [e.seq for e in box.pending_events(current)] == [2]
        box.finalize(current, 2, now_ms=now + 11)
        row = box.snapshot(_KEY)
        assert row and row.state == ob.RowState.FINALIZED
        assert (
            row.lease_owner is None
            and row.lease_until_ms is None
            and row.next_attempt_ms is None
            and row.last_error is None
        )
        assert row.attempts == 0
        terminal = box.events(_KEY)[1]
        assert terminal.state == ob.EventState.SENT and terminal.sent_ms == now + 11
    finally:
        engine.dispose()


@pytest.fixture
def retry_box(tmp_path: Path) -> Iterator[ob.TrackingOutbox]:
    engine = make_outbox_engine(tmp_path / "outbox.db")
    try:
        ensure_outbox_schema(engine)
        box = ob.TrackingOutbox(engine)
        box.add_terminal(_opening(), _terminal(), now_ms=10)
        yield box
    finally:
        engine.dispose()


def test_failures_back_off_until_bounded_stop(retry_box: ob.TrackingOutbox) -> None:
    box = retry_box
    for n, delay in [(1, 30), (2, 60), (7, 1920), (8, 3600), (48, 3600)]:
        assert ob.backoff_seconds(n) == delay
    for invalid in (0, -1, True):
        with pytest.raises(ValueError, match="^attempts must be a positive integer$"):
            ob.backoff_seconds(invalid)

    now = 10
    first = box.claim_next("a" * 32, now_ms=now)
    assert first
    assert (
        box.record_failure(first, FailureKind.UNKNOWN_OUTCOME, "unknown", now_ms=now) == ob.RowState.PENDING
    )
    row = box.snapshot(_KEY)
    assert row and row.attempts == 1 and row.next_attempt_ms == now + 30000
    now += 30000
    success = box.claim_next("b" * 32, now_ms=now)
    assert success
    box.release(success, now_ms=now)
    row = box.snapshot(_KEY)
    assert row and row.attempts == 0 and row.last_error is None

    for attempt in range(1, 49):
        claim = box.claim_next("c" * 32, now_ms=now)
        assert claim
        state = box.record_failure(claim, FailureKind.TRANSIENT, str(attempt), now_ms=now)
        row = box.snapshot(_KEY)
        assert row and row.attempts == attempt and row.last_error == str(attempt)
        assert row.lease_owner is None and row.lease_until_ms is None
        if attempt == 48:
            assert state == row.state == ob.RowState.STOPPED
            assert row.stop_reason == "attempts_exhausted" and row.next_attempt_ms is None
        else:
            assert state == row.state == ob.RowState.PENDING and row.stop_reason is None
            assert row.next_attempt_ms == now + min(30000 << (attempt - 1), 3600000)
            now = row.next_attempt_ms
            assert box.claim_next("d" * 32, now_ms=now - 1) is None


def test_stopped_rows_can_be_requeued_and_errors_are_sanitized(retry_box: ob.TrackingOutbox) -> None:
    box = retry_box
    now = 10
    assert not box.requeue("f" * 64, now_ms=now)
    assert not box.requeue(_KEY, now_ms=now)
    claim = box.claim_next("a" * 32, now_ms=now)
    assert claim
    claim = box.mark_create_intent(claim, now_ms=now)
    claim = box.set_run_id(claim, _RUN, duplicate_count=0, now_ms=now)
    events = box.events(_KEY)
    safe = "MLflow create_run failed: unknown_outcome (HTTP 503) TEMPORARILY_UNAVAILABLE"
    assert box.record_failure(claim, FailureKind.PERMANENT, safe, now_ms=now) == ob.RowState.STOPPED
    row = box.snapshot(_KEY)
    assert row and row.state == ob.RowState.STOPPED and row.stop_reason == "permanent"
    assert row.attempts == row.create_attempts == 1 and row.last_error == safe
    assert row.next_attempt_ms is row.lease_owner is row.lease_until_ms is None
    now += 1
    assert box.requeue(_KEY, now_ms=now)
    row = box.snapshot(_KEY)
    assert row and row.state == ob.RowState.PENDING and row.next_attempt_ms == now
    assert row.stop_reason is row.last_error is None and row.attempts == row.create_attempts == 0
    assert row.run_id == "r1" and row.identity == ob.RunIdentity.RESOLVED and box.events(_KEY) == events
    with pytest.raises(ob.LeaseLostError):
        box.record_failure(claim, FailureKind.TRANSIENT, "lost", now_ms=now)
    with pytest.raises(ob.LeaseLostError):
        box.stop(claim, ob.StopReason.PAYLOAD_INVALID, "lost", now_ms=now)

    for error in ("x" * 300, "http://mlflow:5000 down", "x@y.z", "a\nb", "", "a" * 200 + "\x7f"):
        claim = box.claim_next("b" * 32, now_ms=now)
        assert claim
        box.record_failure(claim, FailureKind.TRANSIENT, "retry", now_ms=now)
        now += 30000
        claim = box.claim_next("c" * 32, now_ms=now)
        assert claim
        box.stop(claim, ob.StopReason.PAYLOAD_INVALID, error, now_ms=now)
        row = box.snapshot(_KEY)
        assert row and row.state == ob.RowState.STOPPED and row.stop_reason == "payload_invalid"
        assert row.attempts == 1 and row.next_attempt_ms is row.lease_owner is row.lease_until_ms is None
        assert row.last_error == ("x" * 200 if error == "x" * 300 else "error_redacted")
        assert box.requeue(_KEY, now_ms=now)
    claim = box.claim_next("c" * 32, now_ms=now)
    assert claim
    box.finalize(claim, 1, now_ms=now)
    assert not box.requeue(_KEY, now_ms=now)
