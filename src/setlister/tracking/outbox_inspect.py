import argparse
import re
import sqlite3
import sys
from collections.abc import Sequence
from enum import StrEnum
from pathlib import Path
from typing import Annotated, Literal, NoReturn, TextIO
from urllib.parse import quote

from pydantic import (
    AfterValidator,
    BaseModel,
    ConfigDict,
    Field,
    StrictBool,
    StrictInt,
    ValidationError,
    model_validator,
)

from setlister.tracking.artifacts import canonical_json
from setlister.tracking.outbox import (
    OUTBOX_SCHEMA_VERSION,
    EventState,
    RowState,
    RunIdentity,
    RunKind,
    StopReason,
)

INSPECT_BUSY_TIMEOUT_SECONDS = 2.0


class OutboxUnavailableError(Exception):
    """The outbox could not be opened read-only; the message never carries the path."""


def outbox_read_only_uri(path: Path) -> str:
    posix = path.as_posix()
    if not re.match("/", posix):
        posix = "/" + posix
    return "file:" + quote(posix, safe="/:") + "?mode=ro"


def open_outbox_read_only(path: Path) -> sqlite3.Connection:
    message = "tracking outbox is unavailable"
    try:
        resolved = path.resolve(strict=True)
        if not resolved.is_file():
            raise OutboxUnavailableError(message) from None
    except (OSError, ValueError):
        raise OutboxUnavailableError(message) from None

    db = None
    try:
        db = sqlite3.connect(
            outbox_read_only_uri(resolved),
            uri=True,
            isolation_level=None,
            timeout=INSPECT_BUSY_TIMEOUT_SECONDS,
        )
        db.execute("PRAGMA query_only=ON")
        db.execute("SELECT count(*) FROM sqlite_master").fetchone()
    except sqlite3.Error:
        if db is not None:
            db.close()
        raise OutboxUnavailableError(message) from None
    return db


INSPECT_REPORT_SCHEMA = "1"
UNRECOGNIZED: Literal["unrecognized"] = "unrecognized"
INVALID_VERSION = "invalid"

LAST_ERROR_PATTERN = re.compile(
    r"MLflow (?:get_experiment|create_experiment|search_runs|create_run|log_batch"
    r"|update_run|set_tag|upload_artifact)"
    r" failed: (?:transient|permanent|unknown_outcome)(?: \(HTTP [1-5][0-9]{2}\))?(?: [A-Z_]{1,64})?"
    r"|unexpected [A-Za-z_][A-Za-z0-9_]{0,63}"
    r"|run creation unconfirmed|BatchLimitError|error_redacted"
    r"|permanent|attempts_exhausted|payload_invalid|create_unconfirmed_limit"
    r"|artifacts_absent|artifacts_unsupported_version|artifacts_corrupt"
)


class InspectRefusal(StrEnum):
    USAGE = "usage"
    OUTBOX_UNAVAILABLE = "outbox_unavailable"
    UNSUPPORTED_SCHEMA = "unsupported_schema"
    INVALID_STORED_DATA = "invalid_stored_data"


class InspectRefused(Exception):
    def __init__(self, reason: InspectRefusal) -> None:
        super().__init__(reason.value)
        self.reason = reason


def known_value[E: StrEnum](value: object, allowed: type[E]) -> E | Literal["unrecognized"]:
    if isinstance(value, str) and value in allowed:
        return allowed(value)
    return UNRECOGNIZED


def classify_last_error(value: object) -> str | None:
    if value is None:
        return None
    if isinstance(value, str) and LAST_ERROR_PATTERN.fullmatch(value):
        return value
    return UNRECOGNIZED


def _check_key(value: str) -> str:
    if not re.fullmatch(r"[0-9a-f]{32}", value):
        raise ValueError("analysis key must be 32 lowercase hex characters")
    return value


NonNegativeInt = Annotated[StrictInt, Field(ge=0)]
AnalysisKey = Annotated[str, AfterValidator(_check_key)]


class SpoolSummary(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)
    present: StrictBool
    size_bytes: NonNegativeInt | None
    artifact_schema_version: str | None  # "[1-9][0-9]{0,7}" 또는 "invalid"

    @model_validator(mode="after")
    def check_presence(self) -> "SpoolSummary":
        version = self.artifact_schema_version
        if self.present:
            if self.size_bytes is None or version is None:
                raise ValueError("missing spool metadata")
            if version != INVALID_VERSION and not re.fullmatch(r"[1-9][0-9]{0,7}", version):
                raise ValueError("invalid spool version")
        elif self.size_bytes is not None or version is not None:
            raise ValueError("unexpected spool metadata")
        return self


class StoppedRow(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)
    analysis_key: AnalysisKey
    run_kind: RunKind | Literal["unrecognized"]
    stop_reason: StopReason | Literal["unrecognized"]
    identity: RunIdentity | Literal["unrecognized"]
    run_id_present: StrictBool
    attempts: NonNegativeInt
    create_attempts: NonNegativeInt
    duplicate_count: NonNegativeInt
    last_error: str | None
    created_ms: NonNegativeInt
    updated_ms: NonNegativeInt
    pending_events: NonNegativeInt
    terminal_event: EventState | Literal["absent", "unrecognized"]
    spool: SpoolSummary

    @model_validator(mode="after")
    def check_error(self) -> "StoppedRow":
        if classify_last_error(self.last_error) != self.last_error:
            raise ValueError("unclassified last error")
        return self


class OutboxInspection(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)
    schema_version: Literal[1, 2]
    limit: Annotated[StrictInt, Field(ge=1, le=1000)]
    truncated: StrictBool
    rows_by_state: dict[str, NonNegativeInt]
    stopped_by_reason: dict[str, NonNegativeInt]
    stopped_spool_count: NonNegativeInt
    stopped_spool_bytes: NonNegativeInt
    stopped: tuple[StoppedRow, ...]

    @model_validator(mode="after")
    def check_totals(self) -> "OutboxInspection":
        if self.rows_by_state.keys() != {s.value for s in RowState} | {UNRECOGNIZED}:
            raise ValueError("invalid row states")
        if self.stopped_by_reason.keys() != {r.value for r in StopReason} | {UNRECOGNIZED}:
            raise ValueError("invalid stop reasons")
        total = self.rows_by_state["stopped"]
        if sum(self.stopped_by_reason.values()) != total:
            raise ValueError("inconsistent stop reason counts")
        if len(self.stopped) > self.limit or self.truncated != (total > len(self.stopped)):
            raise ValueError("inconsistent report limit or truncation")
        if self.stopped_spool_count > total:
            raise ValueError("too many stopped spools")
        return self


def render_inspection(inspection: OutboxInspection) -> bytes:
    return canonical_json(
        {"report_schema": INSPECT_REPORT_SCHEMA, "status": "ok", **inspection.model_dump(mode="json")}
    )


def render_refusal(reason: InspectRefusal) -> bytes:
    return canonical_json(
        {"reason": reason.value, "report_schema": INSPECT_REPORT_SCHEMA, "status": "refused"}
    )


INSPECT_DEFAULT_LIMIT = 100
INSPECT_MAX_LIMIT = 1000
SUPPORTED_SCHEMA_VERSIONS = (1, OUTBOX_SCHEMA_VERSION)  # (1, 2)
READ_COLUMNS: dict[str, frozenset[str]] = {
    "tracking_outbox_runs": frozenset(
        {
            "analysis_key",
            "run_kind",
            "state",
            "stop_reason",
            "identity",
            "run_id",
            "attempts",
            "create_attempts",
            "duplicate_count",
            "last_error",
            "created_ms",
            "updated_ms",
        }
    ),
    "tracking_outbox_events": frozenset({"analysis_key", "seq", "kind", "state"}),
    "tracking_outbox_artifacts": frozenset({"analysis_key", "artifact_schema_version", "size_bytes"}),
}


def _stopped_rows(db: sqlite3.Connection, version: int, limit: int) -> tuple[StoppedRow, ...]:
    spool_columns = "0, NULL, NULL"
    join = ""
    if version == OUTBOX_SCHEMA_VERSION:
        spool_columns = "a.analysis_key IS NOT NULL, a.size_bytes, a.artifact_schema_version"
        join = "LEFT JOIN tracking_outbox_artifacts a ON a.analysis_key = r.analysis_key"
    sql = f"""
   SELECT r.analysis_key, r.run_kind, r.stop_reason, r.identity, r.run_id IS NOT NULL,
          r.attempts, r.create_attempts, r.duplicate_count, r.last_error, r.created_ms, r.updated_ms,
          (SELECT count(*) FROM tracking_outbox_events e
            WHERE e.analysis_key = r.analysis_key AND e.state = 'pending'),
          (SELECT e.state FROM tracking_outbox_events e
            WHERE e.analysis_key = r.analysis_key AND e.kind = 'terminal' ORDER BY e.seq LIMIT 1),
          {spool_columns}
   FROM tracking_outbox_runs r
   {join}
   WHERE r.state = 'stopped'
   ORDER BY r.updated_ms, r.analysis_key
   LIMIT ?
    """
    rows: list[StoppedRow] = []
    for (
        key,
        kind,
        reason,
        identity,
        has_run,
        attempts,
        creates,
        duplicates,
        error,
        created,
        updated,
        pending,
        terminal,
        has_spool,
        size,
        artifact_version,
    ) in db.execute(sql, (limit,)):
        if has_spool == 1:
            if not isinstance(artifact_version, str) or not re.fullmatch(
                r"[1-9][0-9]{0,7}", artifact_version
            ):
                artifact_version = INVALID_VERSION
            spool = SpoolSummary(present=True, size_bytes=size, artifact_schema_version=artifact_version)
        else:
            spool = SpoolSummary(present=False, size_bytes=None, artifact_schema_version=None)
        rows.append(
            StoppedRow(
                analysis_key=key,
                run_kind=known_value(kind, RunKind),
                stop_reason=known_value(reason, StopReason),
                identity=known_value(identity, RunIdentity),
                run_id_present=has_run == 1,
                attempts=attempts,
                create_attempts=creates,
                duplicate_count=duplicates,
                last_error=classify_last_error(error),
                created_ms=created,
                updated_ms=updated,
                pending_events=pending,
                terminal_event="absent" if terminal is None else known_value(terminal, EventState),
                spool=spool,
            )
        )
    return tuple(rows)


def read_outbox_inspection(db: sqlite3.Connection, *, limit: int) -> OutboxInspection:
    if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= INSPECT_MAX_LIMIT:
        raise ValueError("inspection limit must be within 1..1000")
    db.execute("BEGIN")
    try:
        version = db.execute("PRAGMA user_version").fetchone()[0]
        if version not in SUPPORTED_SCHEMA_VERSIONS:
            raise InspectRefused(InspectRefusal.UNSUPPORTED_SCHEMA)
        for table, required in READ_COLUMNS.items():
            if version == 1 and table == "tracking_outbox_artifacts":
                continue
            columns = {row[1] for row in db.execute(f"PRAGMA table_info({table})")}
            if not required <= columns:
                raise InspectRefused(InspectRefusal.UNSUPPORTED_SCHEMA)

        states = dict.fromkeys([s.value for s in RowState] + [UNRECOGNIZED], 0)
        for state, count in db.execute("SELECT state, count(*) FROM tracking_outbox_runs GROUP BY state"):
            states[known_value(state, RowState)] += count
        reasons = dict.fromkeys([r.value for r in StopReason] + [UNRECOGNIZED], 0)
        for reason, count in db.execute(
            "SELECT stop_reason, count(*) FROM tracking_outbox_runs "
            "WHERE state = 'stopped' GROUP BY stop_reason"
        ):
            reasons[known_value(reason, StopReason)] += count

        spool_count, spool_bytes = 0, 0
        if version == OUTBOX_SCHEMA_VERSION:
            spool_count, spool_bytes = db.execute(
                "SELECT count(a.analysis_key), coalesce(sum(a.size_bytes), 0) FROM tracking_outbox_runs r "
                "JOIN tracking_outbox_artifacts a ON a.analysis_key = r.analysis_key "
                "WHERE r.state = 'stopped'"
            ).fetchone()
            if not isinstance(spool_count, int) or not isinstance(spool_bytes, int):
                raise InspectRefused(InspectRefusal.INVALID_STORED_DATA)

        rows = _stopped_rows(db, version, limit)
        return OutboxInspection(
            schema_version=version,
            limit=limit,
            truncated=states["stopped"] > len(rows),
            rows_by_state=states,
            stopped_by_reason=reasons,
            stopped_spool_count=spool_count,
            stopped_spool_bytes=spool_bytes,
            stopped=rows,
        )
    except ValidationError:
        raise InspectRefused(InspectRefusal.INVALID_STORED_DATA) from None
    finally:
        if db.in_transaction:
            db.execute("ROLLBACK")


EXIT_CODES: dict[InspectRefusal | None, int] = {
    None: 0,
    InspectRefusal.INVALID_STORED_DATA: 4,
    InspectRefusal.UNSUPPORTED_SCHEMA: 5,
    InspectRefusal.OUTBOX_UNAVAILABLE: 6,
    InspectRefusal.USAGE: 64,
}


class _InspectParser(argparse.ArgumentParser):
    def error(self, message: str) -> NoReturn:
        raise InspectRefused(InspectRefusal.USAGE)


def _inspect(argv: Sequence[str] | None) -> OutboxInspection:
    parser = _InspectParser(add_help=False, allow_abbrev=False)
    parser.add_argument("--outbox", required=True, action="append")
    parser.add_argument("--limit", type=int, default=INSPECT_DEFAULT_LIMIT)
    args = parser.parse_args(argv)
    if len(args.outbox) != 1 or not 1 <= args.limit <= INSPECT_MAX_LIMIT:
        raise InspectRefused(InspectRefusal.USAGE)
    outbox: str = args.outbox[0]
    if not outbox or outbox.startswith(("sqlite:", "file:")) or "://" in outbox:
        raise InspectRefused(InspectRefusal.USAGE)

    try:
        db = open_outbox_read_only(Path(outbox))
    except OutboxUnavailableError:
        raise InspectRefused(InspectRefusal.OUTBOX_UNAVAILABLE) from None
    try:
        return read_outbox_inspection(db, limit=args.limit)
    except sqlite3.Error:
        raise InspectRefused(InspectRefusal.OUTBOX_UNAVAILABLE) from None
    finally:
        db.close()


def main(argv: Sequence[str] | None = None, *, stdout: TextIO | None = None) -> int:
    output = sys.stdout if stdout is None else stdout
    try:
        inspection = _inspect(argv)
    except InspectRefused as exc:
        output.write(render_refusal(exc.reason).decode("ascii"))
        return EXIT_CODES[exc.reason]
    output.write(render_inspection(inspection).decode("ascii"))
    return EXIT_CODES[None]


if __name__ == "__main__":
    raise SystemExit(main())
