import re
import sqlite3
from enum import StrEnum
from pathlib import Path
from typing import Annotated, Literal
from urllib.parse import quote

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, StrictBool, StrictInt, model_validator

from setlister.tracking.artifacts import canonical_json
from setlister.tracking.outbox import EventState, RowState, RunIdentity, RunKind, StopReason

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
