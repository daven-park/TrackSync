import json
from enum import StrEnum

import pytest
from outbox_inspect_fixtures import (
    INSPECT_MODULE_IMPORTS,
    PATH_TOKEN,
    SECRET,
    expected_inspection,
    inspect_module_imports,
)
from pydantic import ValidationError

from setlister.tracking.artifacts import canonical_json
from setlister.tracking.outbox import EventState, RowState, RunIdentity, RunKind, StopReason
from setlister.tracking.outbox_inspect import (
    LAST_ERROR_PATTERN,
    InspectRefusal,
    InspectRefused,
    OutboxInspection,
    classify_last_error,
    known_value,
    render_inspection,
    render_refusal,
)

pytestmark = pytest.mark.unit


@pytest.mark.parametrize(
    "value",
    [
        "MLflow log_batch failed: permanent (HTTP 403)",
        "MLflow create_run failed: unknown_outcome",
        "MLflow search_runs failed: transient (HTTP 503) TEMPORARILY_UNAVAILABLE",
        "unexpected RuntimeError",
        "run creation unconfirmed",
        "BatchLimitError",
        "error_redacted",
        *[r.value for r in StopReason],
    ],
)
def test_known_error_formats_pass_through(value: str) -> None:
    assert classify_last_error(value) == value


@pytest.mark.parametrize(
    "value",
    [
        r"C:\Users\SECRET\x.db",
        rf"C:\Users\{SECRET}\{PATH_TOKEN}.db",
        f"/home/{SECRET}/x",
        SECRET,
        "x",
        "MLflow log_batch failed: permanent (HTTP 403)\n",
        "MLflow drop_table failed: permanent",
        "unexpected Runtime Error",
        "a" * 201,
        3,
        b"x",
    ],
)
def test_other_errors_are_unrecognized(value: object) -> None:
    assert classify_last_error(value) == "unrecognized"
    assert classify_last_error(None) is None


def test_error_allowlist_matches_the_writers() -> None:
    from setlister.tracking.rest import FailureKind, Operation
    from setlister.tracking.sender import UNCONFIRMED_ERROR

    pattern = LAST_ERROR_PATTERN.pattern
    operations, failures = pattern.removeprefix("MLflow (?:").split(") failed: (?:")
    assert set(operations.split("|")) == {o.value for o in Operation}
    assert set(failures.split(")")[0].split("|")) == {k.value for k in FailureKind}
    assert set(pattern.split("|error_redacted|")[1].split("|")) == {r.value for r in StopReason}
    assert UNCONFIRMED_ERROR == "run creation unconfirmed"


@pytest.mark.parametrize("allowed", [RowState, RunIdentity, RunKind, StopReason, EventState])
def test_unknown_enum_values_are_unrecognized(allowed: type[StrEnum]) -> None:
    for member in allowed:
        assert known_value(member.value, allowed) is member
    for value in (None, 3, "Permanent", " permanent", "permanent ", "future_reason"):
        assert known_value(value, allowed) == "unrecognized"


@pytest.mark.parametrize(
    ("target", "change"),
    [
        *(("row", {"analysis_key": key}) for key in ("A" * 32, "0" * 31, "0" * 32 + "\n", SECRET)),
        *(("row", {"attempts": n}) for n in (-1, "3", 3.0, True)),
        ("row", {"last_error": r"C:\x"}),
        ("row", {"run_kind": "live"}),
        ("spool", {"size_bytes": None}),
        ("spool", {"artifact_schema_version": None}),
        ("spool", {"present": False, "size_bytes": 1, "artifact_schema_version": None}),
        ("spool", {"present": False, "size_bytes": None}),
        ("spool", {"artifact_schema_version": "01"}),
        ("report", {"rows_by_state": {"stopped": 4, "pending": 1, "finalized": 1}}),
        ("report", {"stopped_by_reason": dict.fromkeys([*StopReason, "unrecognized", "extra"], 0)}),
        ("report", {"stopped_by_reason": dict.fromkeys([*StopReason, "unrecognized"], 0)}),
        ("report", {"truncated": True}),
        ("report", {"limit": 3}),
        ("report", {"stopped_spool_count": 5}),
    ],
)
def test_models_refuse_unprintable_values(target: str, change: dict[str, object]) -> None:
    report = expected_inspection()
    row = report.stopped[1]
    model = {"report": report, "row": row, "spool": row.spool}[target]
    with pytest.raises(ValidationError):
        type(model).model_validate(model.model_dump() | change)


def test_report_has_exactly_the_contract_keys() -> None:
    report = expected_inspection()
    raw = render_inspection(report)
    data = json.loads(raw)
    assert raw == render_inspection(report) == canonical_json(data)
    assert raw.isascii() and raw.endswith(b"\n")
    assert data == {"report_schema": "1", "status": "ok", **report.model_dump(mode="json")}
    assert set(data) == {
        "report_schema",
        "status",
        "schema_version",
        "limit",
        "truncated",
        "rows_by_state",
        "stopped_by_reason",
        "stopped_spool_count",
        "stopped_spool_bytes",
        "stopped",
    }
    for row in data["stopped"]:
        assert set(row) == {
            "analysis_key",
            "run_kind",
            "stop_reason",
            "identity",
            "run_id_present",
            "attempts",
            "create_attempts",
            "duplicate_count",
            "last_error",
            "created_ms",
            "updated_ms",
            "pending_events",
            "terminal_event",
            "spool",
        }
        assert set(row["spool"]) == {"present", "size_bytes", "artifact_schema_version"}


def test_report_carries_no_private_text() -> None:
    raw = render_inspection(expected_inspection()).decode("ascii")
    for private in (
        SECRET,
        PATH_TOKEN,
        "mlflow",
        "opening_tags",
        "artifact_uri",
        "sha256",
        "lease_owner",
        "run_name",
        '"run_id"',
        "f" * 32,
        "salt",
    ):
        assert private not in raw


def test_empty_report() -> None:
    report = OutboxInspection(
        schema_version=1,
        limit=100,
        truncated=False,
        rows_by_state=dict.fromkeys([s.value for s in RowState] + ["unrecognized"], 0),
        stopped_by_reason=dict.fromkeys([r.value for r in StopReason] + ["unrecognized"], 0),
        stopped_spool_count=0,
        stopped_spool_bytes=0,
        stopped=(),
    )
    assert report.stopped == ()
    data = json.loads(render_inspection(report))
    assert data["stopped"] == [] and data["truncated"] is False
    assert data["rows_by_state"] == report.rows_by_state
    assert data["stopped_by_reason"] == report.stopped_by_reason
    assert data["stopped_spool_count"] == data["stopped_spool_bytes"] == 0


@pytest.mark.parametrize("reason", list(InspectRefusal))
def test_refusal_report_is_the_reason_only(reason: InspectRefusal) -> None:
    error = InspectRefused(reason)
    assert error.reason is reason and str(error) == reason.value
    raw = render_refusal(reason)
    assert json.loads(raw) == {"reason": reason.value, "report_schema": "1", "status": "refused"}
    assert canonical_json(json.loads(raw)) == raw


def test_report_module_imports() -> None:
    assert inspect_module_imports() == INSPECT_MODULE_IMPORTS
