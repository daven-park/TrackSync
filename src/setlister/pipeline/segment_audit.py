"""Read-only access to SQLite snapshots for segmentation audits."""

from __future__ import annotations

import os
import sqlite3
from collections import Counter, defaultdict
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, ValidationError

from setlister.db.models import SegmentLabel
from setlister.segmentation.spans import SegmentSpan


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


class StoredSegment(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    span: SegmentSpan
    chunk_index: int | None


class ChunkRow(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    chunk_index: int
    status: str
    attempt_count: int
    start_time: float | None
    end_time: float | None


Stage = Literal["post_merge", "pre_merge", "mixed", "empty"]


class SourceRows(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    source_id: int
    status: str
    platform: str | None
    duration_seconds: float | None
    created_at: str | None
    updated_at: str | None
    stage: Stage
    models: dict[str, int]
    segments: tuple[StoredSegment, ...]
    rejected: dict[str, int]
    chunks: tuple[ChunkRow, ...]
    loudness_length: int | None
    loudness_unreadable: bool


type _SegmentRow = tuple[int, int, int | None, float, float, str, float | None, str]


def _segment_evidence(
    rows: list[_SegmentRow],
) -> tuple[Stage, dict[str, int], tuple[StoredSegment, ...], dict[str, int]]:
    chunked: set[bool] = set()
    models: Counter[str] = Counter()
    segments: list[StoredSegment] = []
    rejected = {"invalid_span": 0, "unknown_label": 0}
    for _, _, chunk_index, start, end, label, confidence, model in rows:
        chunked.add(chunk_index is not None)
        models[model] += 1
        try:
            segment_label = SegmentLabel(label)
        except ValueError:
            rejected["unknown_label"] += 1
            continue
        try:
            span = SegmentSpan(start=start, end=end, label=segment_label, confidence=confidence, model=model)
        except ValidationError:
            rejected["invalid_span"] += 1
            continue
        segments.append(StoredSegment(span=span, chunk_index=chunk_index))

    stage: Stage
    if not chunked:
        stage = "empty"
    elif len(chunked) == 2:
        stage = "mixed"
    elif True in chunked:
        stage = "pre_merge"
    else:
        stage = "post_merge"
    return stage, dict(models), tuple(segments), rejected


def load_sources(connection: sqlite3.Connection, source_ids: Sequence[int] | None = None) -> list[SourceRows]:
    """Read the audit columns from a connection returned by open_readonly."""
    try:
        source_rows = connection.execute(
            "SELECT id, status, platform, duration_seconds, created_at, updated_at FROM sources ORDER BY id;"
        ).fetchall()
        segment_rows = connection.execute(
            "SELECT id, source_id, chunk_index, start_time, end_time, label, confidence, model "
            "FROM segments ORDER BY source_id, start_time, id;"
        ).fetchall()
        chunk_rows = connection.execute(
            "SELECT source_id, chunk_index, status, attempt_count, start_time, end_time "
            "FROM chunks ORDER BY source_id, chunk_index;"
        ).fetchall()
        loudness: dict[int, int | None] = dict(
            connection.execute(
                """SELECT source_id, CASE WHEN json_valid("values") AND json_type("values") = 'array'
                THEN json_array_length("values") END FROM source_loudness;"""
            )
        )
    except sqlite3.OperationalError:
        raise AuditInputError("unsupported schema") from None

    segments_by_source: defaultdict[int, list[_SegmentRow]] = defaultdict(list)
    for segment_row in segment_rows:
        segments_by_source[segment_row[1]].append(segment_row)

    chunks_by_source: defaultdict[int, list[ChunkRow]] = defaultdict(list)
    for source_id, chunk_index, status, attempt_count, start_time, end_time in chunk_rows:
        chunks_by_source[source_id].append(
            ChunkRow(
                chunk_index=chunk_index,
                status=status,
                attempt_count=attempt_count,
                start_time=start_time,
                end_time=end_time,
            )
        )

    # Keep the SQL fixed. The caller's IDs only determine which stored sources produce DTOs.
    selected_ids = None if source_ids is None else set(source_ids)
    sources: list[SourceRows] = []
    for source_id, status, platform, duration_seconds, created_at, updated_at in source_rows:
        if selected_ids is not None and source_id not in selected_ids:
            continue
        stage, models, segments, rejected = _segment_evidence(segments_by_source[source_id])
        loudness_length = loudness.get(source_id)
        sources.append(
            SourceRows(
                source_id=source_id,
                status=status,
                platform=platform,
                duration_seconds=duration_seconds,
                created_at=created_at,
                updated_at=updated_at,
                stage=stage,
                models=models,
                segments=segments,
                rejected=rejected,
                chunks=tuple(chunks_by_source[source_id]),
                loudness_length=loudness_length,
                loudness_unreadable=source_id in loudness and loudness_length is None,
            )
        )
    return sources
