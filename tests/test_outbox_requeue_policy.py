import sqlite3
from collections.abc import Iterator
from contextlib import closing, contextmanager
from pathlib import Path

import pytest
from outbox_requeue_fixtures import (
    FINALIZED_KEY,
    LIVE_KEY,
    PENDING_KEY,
    RESOLVED_KEY,
    UPLOAD_KEY,
    fingerprint,
    requeue_outbox,
)
from pydantic import ValidationError

from setlister.tracking.outbox import RunIdentity, StopReason
from setlister.tracking.outbox_requeue import (
    RequeueRefusal,
    RequeueRefused,
    RowGuard,
    TableCounts,
    open_outbox_read_write,
    read_requeue_guard,
)

pytestmark = pytest.mark.integration


def change(path: Path, sql: str, params: tuple[str | None, ...] = ()) -> None:
    with closing(sqlite3.connect(path)) as db, db:
        db.execute(sql, params)


def stopped_variant(
    path: Path, key: str, *, stop_reason: StopReason, identity: RunIdentity, spool: bool, run_id: bool
) -> None:
    change(
        path,
        "UPDATE tracking_outbox_runs SET stop_reason=?, identity=?, run_id=? WHERE analysis_key=?",
        (stop_reason, identity, "b" * 32 if run_id else None, key),
    )
    if spool:
        change(
            path, "UPDATE tracking_outbox_artifacts SET analysis_key=? WHERE analysis_key=?", (key, LIVE_KEY)
        )


@contextmanager
def observed_read(path: Path) -> Iterator[sqlite3.Connection]:
    before = fingerprint(path)
    statements: list[str] = []
    with closing(open_outbox_read_write(path)) as db:
        db.execute("BEGIN")
        db.set_trace_callback(statements.append)
        yield db
        assert db.in_transaction and db.total_changes == 0
        db.rollback()
    assert before == fingerprint(path)
    assert not list(path.parent.glob("tracking-outbox-requeue-*"))
    sql = " ".join(statements).lower()
    assert "pragma user_version" in sql
    for forbidden in (
        "update ",
        "opening_tags",
        "run_name",
        "artifact_uri",
        "body",
        "sha256",
        "last_error",
        "select *",
    ):
        assert forbidden not in sql


def refused(path: Path, key: str, reason: RequeueRefusal) -> None:
    with observed_read(path) as db, pytest.raises(RequeueRefused) as exc:
        read_requeue_guard(db, key)
    assert exc.value.reason is reason


@pytest.mark.parametrize(
    ("key", "reason", "identity", "attempts", "updated"),
    [
        (RESOLVED_KEY, StopReason.PERMANENT, RunIdentity.RESOLVED, 1, 2103),
        (UPLOAD_KEY, StopReason.ATTEMPTS_EXHAUSTED, RunIdentity.UNRESOLVED, 48, 3000),
    ],
)
def test_allowed_rows_return_their_guard(
    tmp_path: Path, key: str, reason: StopReason, identity: RunIdentity, attempts: int, updated: int
) -> None:
    path = requeue_outbox(tmp_path)
    with closing(sqlite3.connect(path)) as db:
        counts = [
            db.execute(f"SELECT count(*) FROM tracking_outbox_{table}").fetchone()[0]
            for table in ("runs", "events", "artifacts")
        ]
    with observed_read(path) as db:
        guard, totals = read_requeue_guard(db, key)
    assert totals == TableCounts(runs=counts[0], events=counts[1], artifacts=counts[2])
    assert guard == RowGuard(
        analysis_key=key,
        stop_reason=reason,
        identity=identity,
        attempts=attempts,
        create_attempts=0,
        updated_ms=updated,
    )
    assert guard.stop_reason is reason and guard.identity is identity
    for field in ("stop_reason", "identity"):
        with pytest.raises(ValidationError):
            RowGuard.model_validate({**guard.model_dump(), field: getattr(guard, field).value})


@pytest.mark.parametrize("reason", list(StopReason))
@pytest.mark.parametrize("identity", list(RunIdentity))
@pytest.mark.parametrize("spool", [True, False])
def test_reason_identity_spool_matrix(
    tmp_path: Path, reason: StopReason, identity: RunIdentity, spool: bool
) -> None:
    path = requeue_outbox(tmp_path)
    stopped_variant(
        path,
        RESOLVED_KEY,
        stop_reason=reason,
        identity=identity,
        spool=spool,
        run_id=identity is RunIdentity.RESOLVED,
    )
    if reason not in (StopReason.PERMANENT, StopReason.ATTEMPTS_EXHAUSTED):
        refused(path, RESOLVED_KEY, RequeueRefusal.REASON_NOT_ALLOWED)
    elif identity is RunIdentity.CREATE_UNCONFIRMED:
        refused(path, RESOLVED_KEY, RequeueRefusal.IDENTITY_UNCONFIRMED)
    elif spool:
        refused(path, RESOLVED_KEY, RequeueRefusal.SPOOL_PRESENT)
    else:
        with observed_read(path) as db:
            guard, _ = read_requeue_guard(db, RESOLVED_KEY)
        assert guard.stop_reason is reason and guard.identity is identity


@pytest.mark.parametrize(
    ("key", "assignment", "expected"),
    [
        (RESOLVED_KEY, "stop_reason=NULL", RequeueRefusal.REASON_NOT_ALLOWED),
        (RESOLVED_KEY, "stop_reason='future_reason'", RequeueRefusal.REASON_NOT_ALLOWED),
        (RESOLVED_KEY, "identity='odd'", RequeueRefusal.IDENTITY_UNCONFIRMED),
        (PENDING_KEY, None, RequeueRefusal.NOT_STOPPED),
        (FINALIZED_KEY, None, RequeueRefusal.NOT_STOPPED),
        (RESOLVED_KEY, "state='paused'", RequeueRefusal.NOT_STOPPED),
        ("0f" * 16, None, RequeueRefusal.NOT_FOUND),
    ],
)
def test_unknown_and_missing_rows_are_refused(
    tmp_path: Path, key: str, assignment: str | None, expected: RequeueRefusal
) -> None:
    path = requeue_outbox(tmp_path)
    if assignment:
        change(path, f"UPDATE tracking_outbox_runs SET {assignment} WHERE analysis_key=?", (key,))
    refused(path, key, expected)


@pytest.mark.parametrize(
    "assignment",
    [
        "run_id=NULL",
        "identity='unresolved'",
        "attempts='abc'",
        "attempts=-1",
        "updated_ms=1.5",
        "create_attempts=-1",
    ],
)
def test_inconsistent_stored_values_are_refused(tmp_path: Path, assignment: str) -> None:
    path = requeue_outbox(tmp_path)
    change(path, f"UPDATE tracking_outbox_runs SET {assignment} WHERE analysis_key=?", (RESOLVED_KEY,))
    refused(path, RESOLVED_KEY, RequeueRefusal.INVALID_STORED_DATA)


@pytest.mark.parametrize(
    "sql",
    [
        "PRAGMA user_version=1",
        "PRAGMA user_version=3",
        "DROP TABLE tracking_outbox_artifacts",
        "ALTER TABLE tracking_outbox_runs RENAME COLUMN lease_until_ms TO missing",
    ],
)
def test_unsupported_schemas_are_refused(tmp_path: Path, sql: str) -> None:
    path = requeue_outbox(tmp_path)
    change(path, sql)
    refused(path, RESOLVED_KEY, RequeueRefusal.UNSUPPORTED_SCHEMA)


def test_refusals_write_nothing(tmp_path: Path) -> None:
    path = requeue_outbox(tmp_path)
    change(path, "UPDATE tracking_outbox_runs SET run_id=NULL, attempts=-1 WHERE analysis_key=?", (LIVE_KEY,))
    refused(path, LIVE_KEY, RequeueRefusal.SPOOL_PRESENT)
