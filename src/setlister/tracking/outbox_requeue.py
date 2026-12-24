import argparse
import re
import sqlite3
import sys
import time
from collections.abc import Callable, Sequence
from enum import StrEnum
from pathlib import Path
from typing import Annotated, NoReturn, TextIO
from urllib.parse import quote

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, StrictInt, ValidationError

from setlister.tracking.artifacts import canonical_json
from setlister.tracking.outbox import OUTBOX_SCHEMA_VERSION, RowState, RunIdentity, StopReason

REQUEUE_BUSY_TIMEOUT_SECONDS = 2.0
ANALYSIS_KEY_PATTERN = re.compile(r"[0-9a-f]{32}")


BACKFILL_OUTBOX_FILENAME = "backfill-outbox.db"
_BACKFILL_SPOOL_SQL = (
    "SELECT (SELECT count(*) FROM tracking_outbox_artifacts WHERE analysis_key = :key AND sha256 = :sha256), "
    "(SELECT count(*) FROM tracking_outbox_runs WHERE run_kind != 'backfill')"
)


class RequeueRefusal(StrEnum):
    USAGE = "usage"
    OUTBOX_UNAVAILABLE = "outbox_unavailable"
    PATH_REFUSED = "path_refused"
    UNSUPPORTED_SCHEMA = "unsupported_schema"
    INVALID_STORED_DATA = "invalid_stored_data"
    NOT_FOUND = "not_found"
    NOT_STOPPED = "not_stopped"
    REASON_NOT_ALLOWED = "reason_not_allowed"
    IDENTITY_UNCONFIRMED = "identity_unconfirmed"
    SPOOL_PRESENT = "spool_present"
    BACKUP_FAILED = "backup_failed"
    OUTBOX_BUSY = "outbox_busy"
    STALE_STATE = "stale_state"
    SPOOL_MISMATCH = "spool_mismatch"


class RequeueRefused(Exception):
    def __init__(self, reason: RequeueRefusal, *, backup_name: str | None = None) -> None:
        super().__init__(reason.value)
        self.reason = reason
        self.backup_name = backup_name


def _validate_key(key: str) -> str:
    if not ANALYSIS_KEY_PATTERN.fullmatch(key):
        raise RequeueRefused(RequeueRefusal.USAGE)
    return key


AnalysisKey = Annotated[str, AfterValidator(_validate_key)]


class RequeueArgs(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)
    outbox: Path
    analysis_key: AnalysisKey


class _RequeueParser(argparse.ArgumentParser):
    def error(self, message: str) -> NoReturn:
        raise RequeueRefused(RequeueRefusal.USAGE)


def parse_requeue_args(argv: Sequence[str]) -> RequeueArgs:
    parser = _RequeueParser(prog="outbox_requeue", add_help=False, allow_abbrev=False)
    parser.add_argument("--outbox", action="append", default=[])
    parser.add_argument("--key", action="append", default=[])
    parser.add_argument("--confirm", action="count", default=0)
    args = parser.parse_args(argv)
    if len(args.outbox) != 1 or len(args.key) != 1 or args.confirm != 1:
        raise RequeueRefused(RequeueRefusal.USAGE)
    raw: str = args.outbox[0]
    if not raw or raw.startswith(("sqlite:", "file:")) or "://" in raw:
        raise RequeueRefused(RequeueRefusal.USAGE)
    return RequeueArgs(outbox=Path(raw), analysis_key=args.key[0])


def outbox_read_write_uri(path: Path) -> str:
    posix = path.as_posix()
    if not re.match("/", posix):
        posix = "/" + posix
    return "file:" + quote(posix, safe="/:") + "?mode=rw"


def check_outbox_path(path: Path) -> Path:
    try:
        if path.is_symlink():
            raise RequeueRefused(RequeueRefusal.PATH_REFUSED)
        resolved = path.resolve(strict=True)
        if not resolved.is_file():
            raise RequeueRefused(RequeueRefusal.OUTBOX_UNAVAILABLE)
        if resolved.stat().st_nlink != 1:
            raise RequeueRefused(RequeueRefusal.PATH_REFUSED)
        return resolved
    except (OSError, ValueError):
        raise RequeueRefused(RequeueRefusal.OUTBOX_UNAVAILABLE) from None


def open_outbox_read_write(path: Path) -> sqlite3.Connection:
    db = None
    try:
        db = sqlite3.connect(
            outbox_read_write_uri(path), uri=True, isolation_level=None, timeout=REQUEUE_BUSY_TIMEOUT_SECONDS
        )
        db.execute("PRAGMA synchronous=FULL")
        db.execute("SELECT count(*) FROM sqlite_master")
        return db
    except sqlite3.Error:
        if db is not None:
            db.close()
        raise RequeueRefused(RequeueRefusal.OUTBOX_UNAVAILABLE) from None


NonNegativeInt = Annotated[StrictInt, Field(ge=0)]
REQUEUE_SCHEMA_VERSION = OUTBOX_SCHEMA_VERSION  # 2
REQUIRED_COLUMNS: dict[str, frozenset[str]] = {
    "tracking_outbox_runs": frozenset(
        {
            "analysis_key",
            "state",
            "stop_reason",
            "identity",
            "run_id",
            "attempts",
            "create_attempts",
            "last_error",
            "next_attempt_ms",
            "lease_owner",
            "lease_until_ms",
            "updated_ms",
        }
    ),
    "tracking_outbox_events": frozenset({"analysis_key"}),
    "tracking_outbox_artifacts": frozenset({"analysis_key"}),
}
REQUEUE_ALLOWED_REASONS = frozenset({StopReason.PERMANENT, StopReason.ATTEMPTS_EXHAUSTED})
REQUEUE_ALLOWED_IDENTITIES = frozenset({RunIdentity.RESOLVED, RunIdentity.UNRESOLVED})


class RowGuard(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)
    analysis_key: AnalysisKey
    stop_reason: StopReason
    identity: RunIdentity
    attempts: NonNegativeInt
    create_attempts: NonNegativeInt
    updated_ms: NonNegativeInt


class TableCounts(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)
    runs: NonNegativeInt
    events: NonNegativeInt
    artifacts: NonNegativeInt


def read_requeue_guard(
    db: sqlite3.Connection, analysis_key: str, *, spool_sha256: str | None = None
) -> tuple[RowGuard, TableCounts]:
    if db.execute("PRAGMA user_version").fetchone()[0] != REQUEUE_SCHEMA_VERSION:
        raise RequeueRefused(RequeueRefusal.UNSUPPORTED_SCHEMA)
    for table, required in REQUIRED_COLUMNS.items():
        columns = {column[1] for column in db.execute(f"PRAGMA table_info({table})")}
        if not required.issubset(columns):
            raise RequeueRefused(RequeueRefusal.UNSUPPORTED_SCHEMA)

    row = db.execute(
        "SELECT state, stop_reason, identity, run_id IS NOT NULL, attempts, create_attempts, updated_ms, "
        "(SELECT count(*) FROM tracking_outbox_artifacts a WHERE a.analysis_key = r.analysis_key) "
        "FROM tracking_outbox_runs r WHERE r.analysis_key = ?",
        (analysis_key,),
    ).fetchone()
    if row is None:
        raise RequeueRefused(RequeueRefusal.NOT_FOUND)
    state, stop_reason, identity, has_run_id, attempts, create_attempts, updated_ms, spool_count = row
    if state != RowState.STOPPED:
        raise RequeueRefused(RequeueRefusal.NOT_STOPPED)
    if stop_reason not in REQUEUE_ALLOWED_REASONS:
        raise RequeueRefused(RequeueRefusal.REASON_NOT_ALLOWED)
    if identity not in REQUEUE_ALLOWED_IDENTITIES:
        raise RequeueRefused(RequeueRefusal.IDENTITY_UNCONFIRMED)
    if spool_sha256 is None:
        if spool_count > 0:
            raise RequeueRefused(RequeueRefusal.SPOOL_PRESENT)
    elif db.execute(_BACKFILL_SPOOL_SQL, {"key": analysis_key, "sha256": spool_sha256}).fetchone() != (1, 0):
        raise RequeueRefused(RequeueRefusal.SPOOL_MISMATCH)
    if (identity == RunIdentity.RESOLVED) != bool(has_run_id):
        raise RequeueRefused(RequeueRefusal.INVALID_STORED_DATA)

    try:
        guard = RowGuard(
            analysis_key=analysis_key,
            stop_reason=StopReason(stop_reason),
            identity=RunIdentity(identity),
            attempts=attempts,
            create_attempts=create_attempts,
            updated_ms=updated_ms,
        )
    except ValidationError:
        raise RequeueRefused(RequeueRefusal.INVALID_STORED_DATA) from None

    runs, events, artifacts = db.execute(
        "SELECT (SELECT count(*) FROM tracking_outbox_runs), "
        "(SELECT count(*) FROM tracking_outbox_events), (SELECT count(*) FROM tracking_outbox_artifacts)"
    ).fetchone()
    return guard, TableCounts(runs=runs, events=events, artifacts=artifacts)


BACKUP_FILE_MODE = 0o600
BACKUP_SIDECAR_SUFFIXES = ("-journal", "-wal", "-shm")


def backup_name(analysis_key: str, now_ms: int) -> str:
    return f"tracking-outbox-requeue-{analysis_key}-{now_ms}.sqlite3"


def stop_on_busy(status: int, remaining: int, pagecount: int) -> None:
    if status in (sqlite3.SQLITE_BUSY, sqlite3.SQLITE_LOCKED):
        raise sqlite3.OperationalError("backup source is busy")


def _copy_backup(source: Path, partial: Path) -> None:
    src = sqlite3.connect(source.as_uri() + "?mode=ro", uri=True, timeout=REQUEUE_BUSY_TIMEOUT_SECONDS)
    try:
        dst = sqlite3.connect(outbox_read_write_uri(partial), uri=True)
        try:
            src.backup(dst, progress=stop_on_busy)
            if dst.execute("PRAGMA journal_mode=DELETE").fetchone() != ("delete",):
                raise RequeueRefused(RequeueRefusal.BACKUP_FAILED)
        finally:
            dst.close()
    finally:
        src.close()


def _verify_backup(
    partial: Path, guard: RowGuard, counts: TableCounts, *, spool_sha256: str | None = None
) -> None:
    db = sqlite3.connect(partial.as_uri() + "?mode=ro", uri=True)
    try:
        if db.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
            raise RequeueRefused(RequeueRefusal.BACKUP_FAILED)
        if db.execute("PRAGMA journal_mode").fetchone() != ("delete",):
            raise RequeueRefused(RequeueRefusal.BACKUP_FAILED)
        db.execute("BEGIN")
        try:
            if (
                read_requeue_guard(db, guard.analysis_key)
                if spool_sha256 is None
                else read_requeue_guard(db, guard.analysis_key, spool_sha256=spool_sha256)
            ) != (guard, counts):
                raise RequeueRefused(RequeueRefusal.BACKUP_FAILED)
        finally:
            db.execute("ROLLBACK")
    finally:
        db.close()


def write_verified_backup(
    source: Path, guard: RowGuard, counts: TableCounts, *, now_ms: int, spool_sha256: str | None = None
) -> str:
    final = source.parent / backup_name(guard.analysis_key, now_ms)
    partial = Path(f"{final}.partial")
    try:
        for base in (final, partial):
            for suffix in ("", *BACKUP_SIDECAR_SUFFIXES):
                candidate = Path(f"{base}{suffix}")
                if candidate.exists() or candidate.is_symlink():
                    raise RequeueRefused(RequeueRefusal.BACKUP_FAILED)
        partial.touch(mode=BACKUP_FILE_MODE, exist_ok=False)
    except OSError as exc:
        raise RequeueRefused(RequeueRefusal.BACKUP_FAILED) from exc

    try:
        _copy_backup(source, partial)
        (
            _verify_backup(partial, guard, counts)
            if spool_sha256 is None
            else _verify_backup(partial, guard, counts, spool_sha256=spool_sha256)
        )
        final.hardlink_to(partial)
        partial.unlink()
    except (OSError, sqlite3.Error, RequeueRefused) as exc:
        raise RequeueRefused(RequeueRefusal.BACKUP_FAILED, backup_name=partial.name) from exc
    return final.name


def apply_requeue(db: sqlite3.Connection, guard: RowGuard, *, now_ms: int) -> None:
    result = db.execute(
        """
        UPDATE tracking_outbox_runs
        SET state = 'pending', stop_reason = NULL, attempts = 0, create_attempts = 0, last_error = NULL,
            next_attempt_ms = :now, lease_owner = NULL, lease_until_ms = NULL, updated_ms = :now
        WHERE analysis_key = :key AND state = 'stopped' AND stop_reason = :stop_reason
          AND identity = :identity
          AND attempts = :attempts AND create_attempts = :create_attempts AND updated_ms = :updated_ms
        """,
        {
            "now": now_ms,
            "key": guard.analysis_key,
            "stop_reason": guard.stop_reason,
            "identity": guard.identity,
            "attempts": guard.attempts,
            "create_attempts": guard.create_attempts,
            "updated_ms": guard.updated_ms,
        },
    )
    if result.rowcount != 1:
        raise RequeueRefused(RequeueRefusal.STALE_STATE)


def _transaction_boundary(db: sqlite3.Connection, statement: str) -> None:
    try:
        db.execute(statement)
    except sqlite3.OperationalError:
        raise RequeueRefused(RequeueRefusal.OUTBOX_BUSY) from None


def requeue_one(
    outbox: Path, analysis_key: str, *, now_ms: int, spool_sha256: str | None = None
) -> tuple[RowGuard, str]:
    resolved = check_outbox_path(outbox)
    if spool_sha256 is not None and resolved.name != BACKFILL_OUTBOX_FILENAME:
        raise RequeueRefused(RequeueRefusal.PATH_REFUSED)
    db = open_outbox_read_write(resolved)
    name = None
    try:
        db.execute("BEGIN")
        guard, counts = (
            read_requeue_guard(db, analysis_key)
            if spool_sha256 is None
            else read_requeue_guard(db, analysis_key, spool_sha256=spool_sha256)
        )
        db.execute("ROLLBACK")
        name = (
            write_verified_backup(resolved, guard, counts, now_ms=now_ms)
            if spool_sha256 is None
            else write_verified_backup(resolved, guard, counts, now_ms=now_ms, spool_sha256=spool_sha256)
        )

        _transaction_boundary(db, "BEGIN IMMEDIATE")
        try:
            again, _ = (
                read_requeue_guard(db, analysis_key)
                if spool_sha256 is None
                else read_requeue_guard(db, analysis_key, spool_sha256=spool_sha256)
            )
        except RequeueRefused:
            raise RequeueRefused(RequeueRefusal.STALE_STATE) from None
        if again != guard:
            raise RequeueRefused(RequeueRefusal.STALE_STATE)
        apply_requeue(db, guard, now_ms=now_ms)
        _transaction_boundary(db, "COMMIT")
        return guard, name
    except RequeueRefused as exc:
        if db.in_transaction:
            db.execute("ROLLBACK")
        exc.backup_name = name or exc.backup_name
        raise
    except sqlite3.Error:
        if db.in_transaction:
            db.execute("ROLLBACK")
        raise RequeueRefused(RequeueRefusal.OUTBOX_UNAVAILABLE, backup_name=name) from None
    finally:
        db.close()


REQUEUE_REPORT_SCHEMA = "1"
EXIT_CODES: dict[RequeueRefusal | None, int] = {
    None: 0,
    RequeueRefusal.INVALID_STORED_DATA: 4,
    RequeueRefusal.UNSUPPORTED_SCHEMA: 5,
    RequeueRefusal.OUTBOX_UNAVAILABLE: 6,
    RequeueRefusal.OUTBOX_BUSY: 7,
    RequeueRefusal.PATH_REFUSED: 8,
    RequeueRefusal.NOT_FOUND: 9,
    RequeueRefusal.NOT_STOPPED: 10,
    RequeueRefusal.REASON_NOT_ALLOWED: 11,
    RequeueRefusal.IDENTITY_UNCONFIRMED: 12,
    RequeueRefusal.SPOOL_PRESENT: 13,
    RequeueRefusal.BACKUP_FAILED: 14,
    RequeueRefusal.STALE_STATE: 15,
    RequeueRefusal.USAGE: 64,
    RequeueRefusal.SPOOL_MISMATCH: 16,
}


def wall_clock_ms() -> int:
    return time.time_ns() // 1_000_000


def render_requeued(guard: RowGuard, *, now_ms: int, backup: str) -> bytes:
    return canonical_json(
        {
            "report_schema": REQUEUE_REPORT_SCHEMA,
            "status": "requeued",
            "analysis_key": guard.analysis_key,
            "previous": {
                "stop_reason": guard.stop_reason.value,
                "identity": guard.identity.value,
                "attempts": guard.attempts,
                "create_attempts": guard.create_attempts,
                "updated_ms": guard.updated_ms,
            },
            "requeued_at_ms": now_ms,
            "backup_name": backup,
        }
    )


def render_requeue_refusal(refused: RequeueRefused) -> bytes:
    return canonical_json(
        {
            "report_schema": REQUEUE_REPORT_SCHEMA,
            "status": "refused",
            "reason": refused.reason.value,
            "mutated": False,
            "backup_name": refused.backup_name,
        }
    )


def main(
    argv: Sequence[str] | None = None,
    *,
    stdout: TextIO | None = None,
    clock_ms: Callable[[], int] = wall_clock_ms,
) -> int:
    try:
        args = parse_requeue_args(sys.argv[1:] if argv is None else argv)
        now_ms = clock_ms()
        guard, backup = requeue_one(args.outbox, args.analysis_key, now_ms=now_ms)
    except RequeueRefused as refused:
        report = render_requeue_refusal(refused)
        code = EXIT_CODES[refused.reason]
    else:
        report = render_requeued(guard, now_ms=now_ms, backup=backup)
        code = EXIT_CODES[None]
    output = sys.stdout if stdout is None else stdout
    output.write(report.decode("ascii"))
    return code


if __name__ == "__main__":
    raise SystemExit(main())
