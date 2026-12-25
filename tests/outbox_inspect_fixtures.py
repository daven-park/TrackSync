import ast
import json
import sqlite3
from collections.abc import Callable
from pathlib import Path

from backfill_fixtures import PATH_TOKEN, SECRET, SPECIAL_NAME, block_network, fingerprint
from tracking_artifact_fixtures import (
    BACKFILL_KEY,
    LIVE_KEY,
    UPLOAD_KEY,
    backfill_artifacts,
    live_full_artifacts,
)
from tracking_spool_fixtures import make_v1_outbox, opening_and_terminal, outbox_at, seed_v1_rows

from setlister.tracking.outbox import EventState, RunIdentity, RunKind, StopReason
from setlister.tracking.outbox_inspect import OutboxInspection, SpoolSummary, StoppedRow
from setlister.tracking.rest import FailureKind, MlflowRun
from setlister.tracking.spool import encode_artifact_facts

__all__ = [
    "BACKFILL_KEY",
    "CLAIM_OWNER",
    "FINALIZED_KEY",
    "INSPECT_MODULE_IMPORTS",
    "LIVE_KEY",
    "ODD_KEY",
    "PATH_TOKEN",
    "PENDING_KEY",
    "SECRET",
    "SPECIAL_NAME",
    "UPLOAD_KEY",
    "backfill_artifacts",
    "block_network",
    "closed_outbox",
    "expected_inspection",
    "fingerprint",
    "inject_on",
    "inspect_module_imports",
    "live_full_artifacts",
    "make_v1_outbox",
    "opening_and_terminal",
    "outbox_at",
    "seed_inspection_outbox",
    "seed_v1_rows",
    "traced",
]

PENDING_KEY = "c" * 32
FINALIZED_KEY = "d" * 32
ODD_KEY = "e" * 32
CLAIM_OWNER = "9" * 32


def seed_inspection_outbox(path: Path) -> None:
    engine, outbox = outbox_at(path)
    try:
        live = live_full_artifacts()
        opening, terminal = opening_and_terminal(live)
        spool = encode_artifact_facts(live, opening=opening, terminal=terminal)
        assert len(spool.body.encode()) == 4857
        outbox.add_terminal(opening, terminal, now_ms=1000, artifact_spool=spool)
        claim = outbox.claim_next(CLAIM_OWNER, now_ms=1001)
        assert claim and claim.analysis_key == LIVE_KEY
        run = MlflowRun(run_id="f" * 32, start_time=1, artifact_uri=f"mlflow-artifacts:/1/{SECRET}/artifacts")
        resolved = outbox.set_run_id(claim, run, duplicate_count=0, now_ms=1002)
        outbox.record_failure(
            resolved, FailureKind.PERMANENT, "MLflow log_batch failed: permanent (HTTP 403)", now_ms=4000
        )

        outbox.register(opening_and_terminal(live, UPLOAD_KEY)[0], now_ms=2000)
        with engine.begin() as conn:
            conn.exec_driver_sql(
                "UPDATE tracking_outbox_runs SET attempts=47 WHERE analysis_key=?", (UPLOAD_KEY,)
            )
        claim = outbox.claim_next(CLAIM_OWNER, now_ms=2001)
        assert claim and claim.analysis_key == UPLOAD_KEY
        outbox.record_failure(claim, FailureKind.TRANSIENT, "unexpected RuntimeError", now_ms=3000)

        backfill = backfill_artifacts()
        opening, terminal = opening_and_terminal(backfill)
        spool = encode_artifact_facts(backfill, opening=opening, terminal=terminal)
        assert len(spool.body.encode()) == 3434
        outbox.add_terminal(opening, terminal, now_ms=2500, artifact_spool=spool)
        claim = outbox.claim_next(CLAIM_OWNER, now_ms=2501)
        assert claim and claim.analysis_key == BACKFILL_KEY
        outbox.stop(claim, StopReason.ARTIFACTS_CORRUPT, "artifacts_corrupt", now_ms=5000)

        for key, now in [(ODD_KEY, 2600), (PENDING_KEY, 2700), (FINALIZED_KEY, 2800)]:
            outbox.register(opening_and_terminal(live, key)[0], now_ms=now)
        with engine.begin() as conn:
            conn.exec_driver_sql(
                "UPDATE tracking_outbox_runs SET state='stopped', stop_reason='future_reason', "
                "run_kind='future', identity='odd', last_error=?, updated_ms=5000 WHERE analysis_key=?",
                (f"C:\\Users\\{SECRET}\\{PATH_TOKEN}.db", ODD_KEY),
            )
            conn.exec_driver_sql(
                "UPDATE tracking_outbox_runs SET state='finalized' WHERE analysis_key=?", (FINALIZED_KEY,)
            )
            conn.exec_driver_sql(
                "UPDATE tracking_outbox_runs SET opening_tags=?, run_name=?, lease_owner=?",
                (json.dumps({"tracksync.note_free": SECRET}), f"analysis-{SECRET}", SECRET),
            )
    finally:
        engine.dispose()


def closed_outbox(tmp_path: Path, name: str = SPECIAL_NAME) -> Path:
    path = tmp_path / name
    seed_inspection_outbox(path)
    assert not (tmp_path / f"{name}-wal").exists()
    assert not (tmp_path / f"{name}-shm").exists()
    return path


INSPECT_MODULE_IMPORTS: frozenset[str] = frozenset(
    {
        "argparse",
        "sys",
        "collections.abc.Sequence",
        "typing.NoReturn",
        "typing.TextIO",
        "re",
        "sqlite3",
        "pathlib.Path",
        "urllib.parse.quote",
        "enum.StrEnum",
        "typing.Annotated",
        "typing.Literal",
        "pydantic.AfterValidator",
        "pydantic.BaseModel",
        "pydantic.ConfigDict",
        "pydantic.Field",
        "pydantic.StrictBool",
        "pydantic.StrictInt",
        "pydantic.model_validator",
        "pydantic.ValidationError",
        "setlister.tracking.outbox.OUTBOX_SCHEMA_VERSION",
        "setlister.tracking.artifacts.canonical_json",
        "setlister.tracking.outbox.EventState",
        "setlister.tracking.outbox.RowState",
        "setlister.tracking.outbox.RunIdentity",
        "setlister.tracking.outbox.RunKind",
        "setlister.tracking.outbox.StopReason",
    }
)


def inspect_module_imports() -> frozenset[str]:
    path = Path(__file__).parents[1] / "src/setlister/tracking/outbox_inspect.py"
    imports: set[str] = set()
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            imports.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            imports.update(f"{node.module}.{alias.name}" for alias in node.names)
    return frozenset(imports)


def expected_inspection() -> OutboxInspection:
    absent = SpoolSummary(present=False, size_bytes=None, artifact_schema_version=None)
    return OutboxInspection(
        schema_version=2,
        limit=100,
        truncated=False,
        rows_by_state={"pending": 1, "stopped": 4, "finalized": 1, "unrecognized": 0},
        stopped_by_reason={
            "permanent": 1,
            "attempts_exhausted": 1,
            "artifacts_corrupt": 1,
            "unrecognized": 1,
            "payload_invalid": 0,
            "create_unconfirmed_limit": 0,
            "artifacts_absent": 0,
            "artifacts_unsupported_version": 0,
        },
        stopped_spool_count=2,
        stopped_spool_bytes=8291,
        stopped=(
            StoppedRow(
                analysis_key=UPLOAD_KEY,
                run_kind=RunKind.LIVE,
                stop_reason=StopReason.ATTEMPTS_EXHAUSTED,
                identity=RunIdentity.UNRESOLVED,
                run_id_present=False,
                attempts=48,
                create_attempts=0,
                duplicate_count=0,
                last_error="unexpected RuntimeError",
                created_ms=2000,
                updated_ms=3000,
                pending_events=0,
                terminal_event="absent",
                spool=absent,
            ),
            StoppedRow(
                analysis_key=LIVE_KEY,
                run_kind=RunKind.LIVE,
                stop_reason=StopReason.PERMANENT,
                identity=RunIdentity.RESOLVED,
                run_id_present=True,
                attempts=1,
                create_attempts=0,
                duplicate_count=0,
                last_error="MLflow log_batch failed: permanent (HTTP 403)",
                created_ms=1000,
                updated_ms=4000,
                pending_events=1,
                terminal_event=EventState.PENDING,
                spool=SpoolSummary(present=True, size_bytes=4857, artifact_schema_version="1"),
            ),
            StoppedRow(
                analysis_key=BACKFILL_KEY,
                run_kind=RunKind.BACKFILL,
                stop_reason=StopReason.ARTIFACTS_CORRUPT,
                identity=RunIdentity.UNRESOLVED,
                run_id_present=False,
                attempts=0,
                create_attempts=0,
                duplicate_count=0,
                last_error="artifacts_corrupt",
                created_ms=2500,
                updated_ms=5000,
                pending_events=1,
                terminal_event=EventState.PENDING,
                spool=SpoolSummary(present=True, size_bytes=3434, artifact_schema_version="1"),
            ),
            StoppedRow(
                analysis_key=ODD_KEY,
                run_kind="unrecognized",
                stop_reason="unrecognized",
                identity="unrecognized",
                run_id_present=False,
                attempts=0,
                create_attempts=0,
                duplicate_count=0,
                last_error="unrecognized",
                created_ms=2600,
                updated_ms=5000,
                pending_events=0,
                terminal_event="absent",
                spool=absent,
            ),
        ),
    )


def inject_on(db: sqlite3.Connection, prefix: str, action: Callable[[], None]) -> None:
    fired = False

    def trace(sql: str) -> None:
        nonlocal fired
        if not fired and sql.lstrip().startswith(prefix):
            fired = True
            action()

    db.set_trace_callback(trace)


def traced(db: sqlite3.Connection) -> list[str]:
    statements: list[str] = []
    db.set_trace_callback(statements.append)
    return statements
