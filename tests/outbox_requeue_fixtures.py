import ast
import sqlite3
import threading
from collections.abc import Callable, Iterator
from contextlib import closing, contextmanager
from pathlib import Path

import pytest
from backfill_fixtures import PATH_TOKEN, SECRET, SPECIAL_NAME, block_network, fingerprint
from outbox_inspect_fixtures import (
    BACKFILL_KEY,
    CLAIM_OWNER,
    FINALIZED_KEY,
    LIVE_KEY,
    ODD_KEY,
    PENDING_KEY,
    UPLOAD_KEY,
    live_full_artifacts,
    opening_and_terminal,
    outbox_at,
    seed_inspection_outbox,
)

from setlister.tracking import outbox_requeue as rq
from setlister.tracking.rest import FailureKind, MlflowRun

__all__ = [
    "BACKFILL_KEY",
    "CLAIM_OWNER",
    "FINALIZED_KEY",
    "LIVE_KEY",
    "ODD_KEY",
    "PATH_TOKEN",
    "PENDING_KEY",
    "REQUEUE_MODULE_IMPORTS",
    "RESOLVED_KEY",
    "SECRET",
    "SPECIAL_NAME",
    "UPLOAD_KEY",
    "after_backup",
    "dump_tables",
    "hold_shared_read",
    "hold_write_lock",
    "twin_requeue",
    "block_network",
    "delete_mode_outbox",
    "fingerprint",
    "hold_exclusive",
    "requeue_module_imports",
    "requeue_outbox",
    "seed_inspection_outbox",
]

RESOLVED_KEY = "a" * 32
REQUEUE_MODULE_IMPORTS = frozenset(
    {
        "sys",
        "time",
        "collections.abc.Callable",
        "typing.TextIO",
        "setlister.tracking.artifacts.canonical_json",
        "argparse",
        "re",
        "sqlite3",
        "collections.abc.Sequence",
        "enum.StrEnum",
        "pathlib.Path",
        "typing.Annotated",
        "typing.NoReturn",
        "urllib.parse.quote",
        "pydantic.AfterValidator",
        "pydantic.BaseModel",
        "pydantic.ConfigDict",
        "pydantic.Field",
        "pydantic.StrictInt",
        "pydantic.ValidationError",
        "setlister.tracking.outbox.OUTBOX_SCHEMA_VERSION",
        "setlister.tracking.outbox.RowState",
        "setlister.tracking.outbox.RunIdentity",
        "setlister.tracking.outbox.StopReason",
    }
)


def requeue_outbox(tmp_path: Path, name: str = SPECIAL_NAME) -> Path:
    path = tmp_path / name
    seed_inspection_outbox(path)
    engine, outbox = outbox_at(path)
    try:
        opening, _ = opening_and_terminal(live_full_artifacts(), RESOLVED_KEY)
        outbox.register(opening, now_ms=2100)
        claim = outbox.claim_next(CLAIM_OWNER, now_ms=2101)
        assert claim and claim.analysis_key == RESOLVED_KEY
        run = MlflowRun(run_id="b" * 32, start_time=1, artifact_uri="mlflow-artifacts:/1/resolved/artifacts")
        resolved = outbox.set_run_id(claim, run, duplicate_count=0, now_ms=2102)
        outbox.record_failure(resolved, FailureKind.PERMANENT, "permanent", now_ms=2103)
    finally:
        engine.dispose()
    assert not Path(f"{path}-wal").exists()
    assert not Path(f"{path}-shm").exists()
    return path


def delete_mode_outbox(tmp_path: Path) -> Path:
    path = requeue_outbox(tmp_path)
    with closing(sqlite3.connect(path)) as db:
        assert db.execute("PRAGMA journal_mode=DELETE").fetchone() == ("delete",)
    assert path.read_bytes()[18:20] == bytes([1, 1])
    return path


@contextmanager
def hold_exclusive(path: Path, *, release_after: float) -> Iterator[None]:
    with closing(sqlite3.connect(path, check_same_thread=False)) as db:
        db.execute("BEGIN EXCLUSIVE")
        timer = threading.Timer(release_after, db.rollback)
        timer.start()
        try:
            yield
        finally:
            timer.cancel()
            timer.join()
            db.rollback()


def requeue_module_imports() -> frozenset[str]:
    path = Path(__file__).parents[1] / "src/setlister/tracking/outbox_requeue.py"
    imports: set[str] = set()
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            imports.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            imports.update(f"{node.module}.{alias.name}" for alias in node.names)
    return frozenset(imports)


def twin_requeue(path: Path, key: str, now_ms: int) -> None:
    engine, outbox = outbox_at(path)
    try:
        assert outbox.requeue(key, now_ms=now_ms)
    finally:
        engine.dispose()


def dump_tables(path: Path) -> list[list[tuple[str | int | float | bytes | None, ...]]]:
    with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as db:
        return [
            db.execute(f"SELECT * FROM tracking_outbox_{table} ORDER BY rowid").fetchall()
            for table in ("runs", "events", "artifacts")
        ]


@contextmanager
def hold_write_lock(path: Path) -> Iterator[None]:
    with closing(sqlite3.connect(path)) as db:
        db.execute("BEGIN IMMEDIATE")
        yield


@contextmanager
def hold_shared_read(path: Path) -> Iterator[None]:
    with closing(sqlite3.connect(path)) as db:
        db.execute("BEGIN")
        db.execute("SELECT count(*) FROM tracking_outbox_runs").fetchone()
        yield


def after_backup(monkeypatch: pytest.MonkeyPatch, action: Callable[[], None]) -> None:
    original = rq.write_verified_backup

    def wrapped(source: Path, guard: rq.RowGuard, counts: rq.TableCounts, *, now_ms: int) -> str:
        name = original(source, guard, counts, now_ms=now_ms)
        action()
        return name

    monkeypatch.setattr(rq, "write_verified_backup", wrapped)
