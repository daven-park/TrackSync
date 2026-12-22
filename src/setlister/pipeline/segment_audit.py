"""Read-only access to SQLite snapshots for segmentation audits."""

from __future__ import annotations

import os
import sqlite3
from collections.abc import Mapping
from pathlib import Path


class AuditInputError(Exception):
    """The input is unsuitable for a read-only audit."""


READABLE_COLUMNS: Mapping[str, frozenset[str]] = {
    "sources": frozenset({"id", "status", "platform", "duration_seconds", "created_at", "updated_at"}),
    "chunks": frozenset({"source_id", "chunk_index", "status", "attempt_count", "start_time", "end_time"}),
    "segments": frozenset(
        {"id", "source_id", "chunk_index", "start_time", "end_time", "label", "confidence", "model"}
    ),
    "source_loudness": frozenset({"source_id", "values"}),
    "sqlite_master": frozenset({"type", "name", "sql"}),
    "sqlite_schema": frozenset({"type", "name", "sql"}),
}
READABLE_FUNCTIONS = frozenset({"json_valid", "json_type", "json_array_length"})


def _authorize(
    action: int, arg1: str | None, arg2: str | None, db_name: str | None, trigger: str | None
) -> int:
    if action == sqlite3.SQLITE_SELECT:
        return sqlite3.SQLITE_OK
    if action == sqlite3.SQLITE_READ:
        columns = READABLE_COLUMNS.get(arg1 or "")
        if columns is not None and (arg2 in columns or arg2 == ""):
            return sqlite3.SQLITE_OK
    if action == sqlite3.SQLITE_FUNCTION and arg2 in READABLE_FUNCTIONS:
        return sqlite3.SQLITE_OK
    return sqlite3.SQLITE_DENY


def open_readonly(path: Path) -> sqlite3.Connection:
    """Open a local rollback-journal snapshot with restricted SQL access."""
    name = path.name
    if not path.is_file():
        raise AuditInputError(f"{name}: not a regular file") from None
    resolved = path.resolve()
    if any(
        os.path.lexists(f"{candidate}{suffix}")
        for candidate in (path, resolved)
        for suffix in ("-wal", "-shm", "-journal")
    ):
        raise AuditInputError(f"{name}: sidecar file present") from None

    configured_url = os.environ.get("SETLISTER_DATABASE_URL", "")
    if configured_url.startswith("sqlite:///"):
        configured = Path(configured_url.removeprefix("sqlite:///").partition("?")[0])
        if configured.is_file() and os.path.samefile(path, configured):
            raise AuditInputError(f"{name}: configured database") from None
    default = Path("data/setlister.db")
    if default.is_file() and os.path.samefile(path, default):
        raise AuditInputError(f"{name}: default database") from None

    try:
        with resolved.open("rb") as file:
            header = file.read(100)
    except OSError:
        raise AuditInputError(f"{name}: unreadable") from None
    if len(header) < 100 or header[:16] != b"SQLite format 3\x00":
        raise AuditInputError(f"{name}: not a SQLite database header") from None
    if header[18] == 2 or header[19] == 2:
        raise AuditInputError(f"{name}: WAL-mode database; make a rollback-journal backup") from None
    if (header[18], header[19]) != (1, 1):
        raise AuditInputError(f"{name}: unsupported file format version") from None

    connection = sqlite3.connect(resolved.as_uri() + "?mode=ro", uri=True)
    try:
        connection.execute("PRAGMA query_only = ON")
        connection.set_authorizer(_authorize)
    except BaseException:
        connection.close()
        raise
    return connection
