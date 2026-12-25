"""Read-only access to SQLite snapshots for segmentation audits."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import sqlite3
import sys
from collections import Counter, defaultdict
from collections.abc import Iterable, Mapping, Sequence
from contextlib import closing
from itertools import combinations
from math import floor, fsum
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, ValidationError

from setlister.db.models import ChunkStatus, SegmentLabel
from setlister.segmentation.coverage import (
    LabelSpanStats,
    LoudnessAlignment,
    ScoreHistogram,
    SegmentCoverage,
    ShareComparison,
    compare_shares,
    loudness_alignment,
    score_histogram,
    segment_coverage,
    span_statistics,
)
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
READABLE_FUNCTIONS = frozenset({"json_valid", "json_type", "json_array_length", "CURRENT_TIMESTAMP"})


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


def _validate_snapshot(path: Path) -> Path:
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

    return resolved


def open_readonly(path: Path) -> sqlite3.Connection:
    """Open a local rollback-journal snapshot with restricted SQL access."""
    resolved = _validate_snapshot(path)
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


class DurationEvidence(BaseModel):
    model_config = ConfigDict(frozen=True)

    seconds: float | None
    status: Literal["valid", "missing", "invalid"]
    fraction: float | None
    matches_last_chunk_end: bool | None


class ChunkEvidence(BaseModel):
    model_config = ConfigDict(frozen=True)

    count: int
    by_status: dict[str, int]
    overlap_windows: tuple[tuple[float, float], ...] | None
    overlap_seconds: float | None
    failed_only_seconds: float | None


class Attribution(BaseModel):
    model_config = ConfigDict(frozen=True)

    cross_label_inside_overlap_seconds: float | None
    cross_label_outside_overlap_seconds: float | None
    same_label_inside_overlap_seconds: float | None
    same_label_outside_overlap_seconds: float | None


class SourceAudit(BaseModel):
    model_config = ConfigDict(frozen=True)

    source_id: int
    status: str
    platform: str | None
    created_at: str | None
    updated_at: str | None
    stage: Stage
    models: dict[str, int]
    segment_rows: int
    rejected: dict[str, int]
    duration: DurationEvidence
    coverage: SegmentCoverage
    shares: ShareComparison
    span_statistics: dict[SegmentLabel, LabelSpanStats]
    singing_score_histogram: ScoreHistogram
    chunks: ChunkEvidence
    attribution: Attribution
    loudness: LoudnessAlignment
    missing: tuple[str, ...]


type _Interval = tuple[float, float]
type _TimedChunk = tuple[str, float, float]


def _merged_intervals(intervals: Iterable[_Interval]) -> tuple[_Interval, ...]:
    merged: list[_Interval] = []
    for start, end in sorted(interval for interval in intervals if interval[0] < interval[1]):
        if merged and start <= merged[-1][1]:
            previous_start, previous_end = merged[-1]
            merged[-1] = (previous_start, max(previous_end, end))
        else:
            merged.append((start, end))
    return tuple(merged)


def failed_only_intervals(
    chunks: Sequence[ChunkRow], duration_seconds: float | None
) -> tuple[tuple[float, float], ...] | None:
    """Subtract completed time from failed time within the validated duration."""
    if duration_seconds is None or not chunks:
        return None
    failed: list[_Interval] = []
    done: list[_Interval] = []
    for chunk in chunks:
        if chunk.start_time is None or chunk.end_time is None:
            return None
        bounds = (max(chunk.start_time, 0.0), min(chunk.end_time, duration_seconds))
        if chunk.status == ChunkStatus.FAILED:
            failed.append(bounds)
        elif chunk.status == ChunkStatus.DONE:
            done.append(bounds)

    completed = _merged_intervals(done)
    result: list[_Interval] = []
    i = 0
    for start, end in _merged_intervals(failed):
        cursor = start
        while i < len(completed) and completed[i][0] < end:
            left, right = completed[i]
            if cursor < left:
                result.append((cursor, left))
            cursor = max(cursor, right)
            if cursor >= end:
                # This completed interval may also cover the next failure.
                break
            i += 1
        if cursor < end:
            result.append((cursor, end))
    return tuple(result)


def failed_only_seconds(intervals: Sequence[tuple[float, float]]) -> float:
    return fsum(end - start for start, end in intervals)


def window_coverages(
    spans: Sequence[SegmentSpan], windows: Sequence[tuple[float, float]]
) -> tuple[SegmentCoverage, ...]:
    """Measure each window in its own time coordinates."""
    results: list[SegmentCoverage] = []
    for start, end in windows:
        window_spans = [
            span.model_copy(update={"start": clipped_start - start, "end": clipped_end - start})
            for span in spans
            if (clipped_start := max(span.start, start)) < (clipped_end := min(span.end, end))
        ]
        results.append(segment_coverage(window_spans, end - start))

    return tuple(results)


def _chunk_evidence(
    chunks: Sequence[ChunkRow], timed_chunks: Sequence[_TimedChunk], duration: float | None
) -> ChunkEvidence:
    by_status = dict(sorted(Counter(chunk.status for chunk in chunks).items()))
    windows = None
    overlap = None
    failed_only = failed_only_intervals(chunks, duration)
    if duration is not None and chunks and len(timed_chunks) == len(chunks):
        clipped = [(status, (max(start, 0.0), min(end, duration))) for status, start, end in timed_chunks]
        windows = _merged_intervals(
            (max(start, other_start), min(end, other_end))
            for (_, (start, end)), (_, (other_start, other_end)) in combinations(clipped, 2)
        )
        overlap = fsum(end - start for start, end in windows)
    return ChunkEvidence(
        count=len(chunks),
        by_status=by_status,
        overlap_windows=windows,
        overlap_seconds=overlap,
        failed_only_seconds=None if failed_only is None else failed_only_seconds(failed_only),
    )


def _overlap_attribution(
    spans: Sequence[SegmentSpan], coverage: SegmentCoverage, windows: tuple[_Interval, ...] | None
) -> Attribution:
    if windows is None:
        return Attribution(
            cross_label_inside_overlap_seconds=None,
            cross_label_outside_overlap_seconds=None,
            same_label_inside_overlap_seconds=None,
            same_label_outside_overlap_seconds=None,
        )

    results = window_coverages(spans, windows)
    cross_inside = fsum(window.cross_label_duplicate_seconds or 0.0 for window in results)
    same_inside = fsum(window.same_label_duplicate_seconds or 0.0 for window in results)
    return Attribution(
        cross_label_inside_overlap_seconds=cross_inside,
        cross_label_outside_overlap_seconds=(coverage.cross_label_duplicate_seconds or 0.0) - cross_inside,
        same_label_inside_overlap_seconds=same_inside,
        same_label_outside_overlap_seconds=(coverage.same_label_duplicate_seconds or 0.0) - same_inside,
    )


def audit_source(rows: SourceRows) -> SourceAudit:
    """Summarize stored segmentation and chunk evidence for one source."""
    spans = [segment.span for segment in rows.segments]
    seconds = rows.duration_seconds
    coverage = segment_coverage(spans, seconds)
    duration = coverage.duration_seconds
    timed_chunks = [
        (chunk.status, start, end)
        for chunk in rows.chunks
        if (start := chunk.start_time) is not None and (end := chunk.end_time) is not None
    ]
    chunks = _chunk_evidence(rows.chunks, timed_chunks, duration)

    missing: list[str] = []
    if not rows.chunks:
        missing.append("chunks_missing")
    elif len(timed_chunks) != len(rows.chunks):
        missing.append("chunk_times_missing")

    duration_status: Literal["valid", "missing", "invalid"] = "valid"
    fraction = None
    matches = None
    if duration is None:
        duration_status = "missing" if seconds is None else "invalid"
        missing.append(f"duration_{duration_status}")
    else:
        fraction = duration - floor(duration)
        if chunks.overlap_windows is not None:
            matches = abs(max(end for _, _, end in timed_chunks) - duration) <= 1e-9

    if rows.loudness_unreadable:
        missing.append("loudness_unreadable")
    elif rows.loudness_length is None:
        missing.append("loudness_missing")

    return SourceAudit(
        source_id=rows.source_id,
        status=rows.status,
        platform=rows.platform,
        created_at=rows.created_at,
        updated_at=rows.updated_at,
        stage=rows.stage,
        models=rows.models,
        segment_rows=len(spans),
        rejected=rows.rejected,
        duration=DurationEvidence(
            seconds=seconds, status=duration_status, fraction=fraction, matches_last_chunk_end=matches
        ),
        coverage=coverage,
        shares=compare_shares(coverage),
        span_statistics=span_statistics(spans),
        singing_score_histogram=score_histogram(
            [span.confidence for span in spans if span.label is SegmentLabel.SINGING]
        ),
        chunks=chunks,
        attribution=_overlap_attribution(spans, coverage, chunks.overlap_windows),
        loudness=loudness_alignment(rows.loudness_length, seconds),
        missing=tuple(sorted(missing)),
    )


REPORT_SCHEMA: Literal["096.1"] = "096.1"


class InputProvenance(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    file_name: str
    sha256: str
    size_bytes: int
    schema_sha256: str
    read_mode: Literal["sqlite mode=ro + query_only + authorizer allowlist"]


class Determinability(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    from_rows: tuple[str, ...]
    needs_telemetry: tuple[str, ...]


class AuditReport(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    report_schema: Literal["096.1"]
    coverage_contract: Literal["092"]
    input: InputProvenance
    source_ids: tuple[int, ...] | None
    source_ids_not_found: tuple[int, ...]
    determinability: dict[str, Determinability]
    sources: tuple[SourceAudit, ...]


DETERMINABILITY = {
    "H1": Determinability(
        from_rows=(
            "coverage.raw_seconds and coverage.labels.*.raw of the stored rows",
            "stage: whether the stored rows are post_merge",
        ),
        needs_telemetry=(
            "the aggregation query behind the handoff totals",
            "raw seconds before merging for finished analyses",
        ),
    ),
    "H2": Determinability(
        from_rows=(
            "coverage.out_of_range_seconds",
            "attribution.cross_label_outside_overlap_seconds as a lower bound of merge gap filling",
            "attribution.*_inside_overlap_seconds as the undetermined share",
            "chunks.failed_only_seconds",
        ),
        needs_telemetry=(
            "pre_merge coverage recorded at finalize (092 X1-A)",
            "the split of inside-overlap time between chunk overlap and gap filling",
        ),
    ),
    "H3": Determinability(
        from_rows=(
            "loudness.actual, loudness.expected and loudness.delta",
            "duration.fraction",
            "duration.matches_last_chunk_end",
        ),
        needs_telemetry=("whether duration_seconds was probed or derived from the last chunk",),
    ),
}


def build_report(path: Path, source_ids: Sequence[int] | None = None) -> AuditReport:
    resolved = _validate_snapshot(path)
    try:
        with resolved.open("rb") as file:
            digest = hashlib.file_digest(file, "sha256").hexdigest()
            size = os.fstat(file.fileno()).st_size
    except OSError:
        raise AuditInputError(f"{path.name}: unreadable") from None

    selected = None if source_ids is None else tuple(sorted(set(source_ids)))
    with closing(open_readonly(path)) as connection:
        rows = load_sources(connection, selected)
        schema = "\n".join(
            f"{kind}\t{name}\t{sql or ''}"
            for kind, name, sql in connection.execute(
                "SELECT type, name, sql FROM sqlite_master ORDER BY type, name"
            )
        )
    found = {row.source_id for row in rows}
    return AuditReport(
        report_schema=REPORT_SCHEMA,
        coverage_contract="092",
        input=InputProvenance(
            file_name=path.name,
            sha256=digest,
            size_bytes=size,
            schema_sha256=hashlib.sha256(schema.encode("utf-8")).hexdigest(),
            read_mode="sqlite mode=ro + query_only + authorizer allowlist",
        ),
        source_ids=selected,
        source_ids_not_found=tuple(i for i in selected or () if i not in found),
        determinability=DETERMINABILITY,
        sources=tuple(audit_source(row) for row in rows),
    )


def render_report(report: AuditReport) -> str:
    return json.dumps(report.model_dump(mode="json"), sort_keys=True, indent=2, ensure_ascii=False) + "\n"


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("db", type=Path, metavar="DB")
    parser.add_argument("--source-id", type=int, action="append", metavar="N")
    parser.add_argument("--out", type=Path, metavar="PATH")
    args = parser.parse_args(argv)
    try:
        text = render_report(build_report(args.db, args.source_id))
    except AuditInputError as error:
        print(error, file=sys.stderr)
        return 2
    if args.out is None:
        sys.stdout.write(text)
    else:
        try:
            with args.out.open("x", encoding="utf-8", newline="\n") as output:
                output.write(text)
        except OSError:
            print(f"{args.out.name}: cannot create output", file=sys.stderr)
            return 2
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
