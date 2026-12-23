import ast
import inspect
import shutil
import sqlite3
import textwrap
import time
from contextlib import ExitStack, closing
from pathlib import Path

import pytest
from outbox_requeue_fixtures import (
    ODD_KEY,
    RESOLVED_KEY,
    UPLOAD_KEY,
    after_backup,
    delete_mode_outbox,
    dump_tables,
    hold_shared_read,
    hold_write_lock,
    requeue_outbox,
    twin_requeue,
)

from setlister.tracking import outbox_requeue as rq
from setlister.tracking.outbox import RowState, TrackingOutbox

pytestmark = pytest.mark.integration


@pytest.mark.parametrize("key", [RESOLVED_KEY, UPLOAD_KEY])
def test_requeue_matches_the_tracking_outbox_twin(tmp_path: Path, key: str) -> None:
    path = requeue_outbox(tmp_path)
    twin = shutil.copyfile(path, tmp_path / "twin.db")
    twin_requeue(twin, key, 9000)
    guard, name = rq.requeue_one(path, key, now_ms=9000)
    assert guard.analysis_key == key
    assert name == rq.backup_name(key, 9000)
    assert dump_tables(path) == dump_tables(twin)


def test_backup_keeps_the_stopped_row(tmp_path: Path) -> None:
    path = requeue_outbox(tmp_path)
    before = dump_tables(path)
    _, name = rq.requeue_one(path, RESOLVED_KEY, now_ms=9000)
    assert dump_tables(tmp_path / name) == before
    assert dump_tables(path)[1:] == before[1:]


@pytest.mark.parametrize("change", ["reason", "restop", "pending", "ignore", "abort", "rollback"])
def test_changes_after_backup_are_stale(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, change: str) -> None:
    path = requeue_outbox(tmp_path)
    expected = dump_tables(path)

    def mutate() -> None:
        nonlocal expected
        if change in ("restop", "pending"):
            twin_requeue(path, RESOLVED_KEY, 8000)
        with closing(sqlite3.connect(path, isolation_level=None)) as db:
            if change == "reason":
                db.execute(
                    "UPDATE tracking_outbox_runs SET stop_reason='create_unconfirmed_limit', "
                    "identity='create_unconfirmed' WHERE analysis_key=?",
                    (RESOLVED_KEY,),
                )
            elif change == "restop":
                db.execute(
                    "UPDATE tracking_outbox_runs SET state='stopped', stop_reason='permanent', "
                    "attempts=1, updated_ms=8001 WHERE analysis_key=?",
                    (RESOLVED_KEY,),
                )
            elif change in ("ignore", "abort", "rollback"):
                effect = "IGNORE" if change == "ignore" else f"{change.upper()}, 'failed'"
                db.execute(
                    f"CREATE TRIGGER prevent BEFORE UPDATE ON tracking_outbox_runs "
                    f"BEGIN SELECT RAISE({effect}); END"
                )
        expected = dump_tables(path)

    after_backup(monkeypatch, mutate)
    with pytest.raises(rq.RequeueRefused) as caught:
        rq.requeue_one(path, RESOLVED_KEY, now_ms=9000)
    assert caught.value.reason == (
        rq.RequeueRefusal.OUTBOX_UNAVAILABLE
        if change in ("abort", "rollback")
        else rq.RequeueRefusal.STALE_STATE
    )
    assert caught.value.backup_name == rq.backup_name(RESOLVED_KEY, 9000)
    assert dump_tables(path) == expected


def test_other_rows_may_change(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    path = requeue_outbox(tmp_path)

    def remove_other() -> None:
        with closing(sqlite3.connect(path, isolation_level=None)) as db:
            assert (
                db.execute("DELETE FROM tracking_outbox_runs WHERE analysis_key=?", (ODD_KEY,)).rowcount == 1
            )

    after_backup(monkeypatch, remove_other)
    _, name = rq.requeue_one(path, RESOLVED_KEY, now_ms=9000)
    assert len(dump_tables(path)[0]) == len(dump_tables(tmp_path / name)[0]) - 1


@pytest.mark.parametrize("commit", [False, True])
def test_busy_writer_and_blocked_commit_change_nothing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, commit: bool
) -> None:
    path = delete_mode_outbox(tmp_path) if commit else requeue_outbox(tmp_path)
    before = dump_tables(path)
    lock = hold_shared_read if commit else hold_write_lock
    with ExitStack() as stack:

        def acquire() -> None:
            stack.enter_context(lock(path))

        after_backup(monkeypatch, acquire)
        start = time.monotonic()
        with pytest.raises(rq.RequeueRefused) as caught:
            rq.requeue_one(path, RESOLVED_KEY, now_ms=9000)
        assert time.monotonic() - start < rq.REQUEUE_BUSY_TIMEOUT_SECONDS + 1
    assert caught.value.reason == rq.RequeueRefusal.OUTBOX_BUSY
    name = rq.backup_name(RESOLVED_KEY, 9000)
    assert caught.value.backup_name == name
    assert dump_tables(tmp_path / name) == dump_tables(path) == before


def test_set_clause_matches_the_outbox_requeue() -> None:
    tree = ast.parse(textwrap.dedent(inspect.getsource(TrackingOutbox.requeue)))
    (values,) = (
        node
        for node in ast.walk(tree)
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "values"
    )
    (sql,) = (
        node.value
        for node in ast.walk(ast.parse(inspect.getsource(rq.apply_requeue)))
        if isinstance(node, ast.Constant)
        and isinstance(node.value, str)
        and "UPDATE tracking_outbox_runs" in node.value
    )
    assignments = sql.split("SET ")[1].split("WHERE ")[0].split(",")
    actual = {key.strip(): value.strip() for key, value in (pair.split("=") for pair in assignments)}
    translations = {
        "RowState.PENDING": f"'{RowState.PENDING.value}'",
        "None": "NULL",
        "0": "0",
        "now_ms": ":now",
    }
    assert actual == {kw.arg: translations[ast.unparse(kw.value)] for kw in values.keywords}


def test_commit_outcome_and_close_in_finally(tmp_path: Path) -> None:
    path = requeue_outbox(tmp_path)
    rq.requeue_one(path, RESOLVED_KEY, now_ms=9000)
    with closing(sqlite3.connect(path)) as db:
        assert db.execute(
            "SELECT state, updated_ms FROM tracking_outbox_runs WHERE analysis_key=?", (RESOLVED_KEY,)
        ).fetchone() == ("pending", 9000)
    tree = ast.parse(inspect.getsource(rq.requeue_one))
    assert any(
        any(handler.type and ast.unparse(handler.type) == "sqlite3.Error" for handler in node.handlers)
        and any(ast.unparse(stmt) == "db.close()" for stmt in node.finalbody)
        for node in ast.walk(tree)
        if isinstance(node, ast.Try)
    )
