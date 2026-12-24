import ast
import shutil
import sqlite3
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

import pytest
from outbox_inspect_fixtures import (
    INSPECT_MODULE_IMPORTS,
    LIVE_KEY,
    closed_outbox,
    fingerprint,
    make_v1_outbox,
)
from sqlalchemy.exc import OperationalError

from setlister.tracking.outbox import TrackingOutbox, ensure_outbox_schema, make_outbox_engine
from setlister.tracking.outbox_inspect import (
    OutboxUnavailableError,
    open_outbox_read_only,
    outbox_read_only_uri,
)

pytestmark = pytest.mark.integration

STOPPED = "SELECT count(*) FROM tracking_outbox_runs WHERE state='stopped'"


def test_read_only_uri_escapes_the_path() -> None:
    assert (
        outbox_read_only_uri(Path("/tmp/a b#c&d%e 한.db"))
        == "file:/tmp/a%20b%23c%26d%25e%20%ED%95%9C.db?mode=ro"
    )
    assert outbox_read_only_uri(Path("C:/x y/o.db")) == "file:/C:/x%20y/o.db?mode=ro"


def test_closed_wal_outbox_reads_without_changing_the_main_file(tmp_path: Path) -> None:
    path = closed_outbox(tmp_path)
    before = fingerprint(path)
    with closing(open_outbox_read_only(path)) as db:
        assert db.isolation_level is None
        assert db.execute("PRAGMA query_only").fetchone() == (1,)
        assert db.execute("PRAGMA busy_timeout").fetchone() == (2000,)
        assert db.execute(STOPPED).fetchone() == (4,)
        for sql in (
            "INSERT INTO tracking_outbox_runs DEFAULT VALUES",
            "UPDATE tracking_outbox_runs SET attempts=0",
            "PRAGMA journal_mode=DELETE",
        ):
            with pytest.raises(sqlite3.OperationalError):
                db.execute(sql)
    after = fingerprint(path)
    assert after[path.name] == before[path.name]
    assert after.keys() - before.keys() == {path.name + "-shm", path.name + "-wal"}
    assert after[path.name + "-shm"][0] == 32768
    assert after[path.name + "-wal"][0] == 0


def test_unavailable_outboxes_are_not_created(tmp_path: Path) -> None:
    invalid = tmp_path / "invalid.db"
    invalid.write_bytes(b"not a sqlite database")
    before = fingerprint(invalid)
    for path in (tmp_path / "missing.db", tmp_path, invalid):
        with pytest.raises(OutboxUnavailableError) as exc:
            open_outbox_read_only(path)
        assert str(exc.value) == "tracking outbox is unavailable"
        assert str(path) not in str(exc.value)
        assert fingerprint(invalid) == before
    with (
        patch.object(sqlite3, "connect", side_effect=sqlite3.OperationalError(str(invalid))),
        pytest.raises(OutboxUnavailableError, match="^tracking outbox is unavailable$"),
    ):
        open_outbox_read_only(invalid)


def test_unescaped_uri_counterexample_creates_a_file(tmp_path: Path) -> None:
    path = closed_outbox(tmp_path)
    before = fingerprint(path)
    with (
        closing(sqlite3.connect(f"file:{path.as_posix()}?mode=ro", uri=True)) as db,
        pytest.raises(sqlite3.OperationalError, match="no such table"),
    ):
        db.execute(STOPPED)
    (created,) = fingerprint(path).keys() - before.keys()
    assert (tmp_path / created).samefile(tmp_path / path.name.split("#")[0])


def test_product_engine_counterexamples_write(tmp_path: Path) -> None:
    new = tmp_path / "new.db"
    engine = make_outbox_engine(new)
    try:
        with engine.connect():
            assert new.is_file()
    finally:
        engine.dispose()

    path = closed_outbox(tmp_path)
    copy = tmp_path / "copy.db"
    shutil.copyfile(path, copy)
    with closing(sqlite3.connect(copy)) as db:
        assert db.execute("PRAGMA journal_mode=DELETE").fetchone() == ("delete",)
    digest = fingerprint(copy)[copy.name][2]
    engine = make_outbox_engine(copy)
    try:
        assert TrackingOutbox(engine).snapshot(LIVE_KEY) is not None
    finally:
        engine.dispose()
    assert fingerprint(copy)[copy.name][2] != digest

    engine = make_v1_outbox(tmp_path / "v1.db")
    try:
        ensure_outbox_schema(engine)
        with engine.connect() as conn:
            assert conn.exec_driver_sql("PRAGMA user_version").scalar_one() == 2
            assert conn.exec_driver_sql("PRAGMA table_info(tracking_outbox_artifacts)").all()
    finally:
        engine.dispose()

    with closing(sqlite3.connect(path)) as writer:
        writer.execute("BEGIN IMMEDIATE")
        engine = make_outbox_engine(path, busy_timeout_seconds=0.2)
        try:
            with pytest.raises(OperationalError, match="database is locked"):
                TrackingOutbox(engine).snapshot(LIVE_KEY)
            with closing(open_outbox_read_only(path)) as reader:
                assert reader.execute(STOPPED).fetchone() == (4,)
        finally:
            engine.dispose()


def test_open_module_imports_and_dependency_direction() -> None:
    root = Path(__file__).parents[1] / "src/setlister"
    module = root / "tracking/outbox_inspect.py"
    source = module.read_text(encoding="utf-8")
    tree = ast.parse(source)
    imports = {alias.name for node in ast.walk(tree) if isinstance(node, ast.Import) for alias in node.names}
    imports.update(
        f"{node.module}.{alias.name}"
        for node in ast.walk(tree)
        if isinstance(node, ast.ImportFrom)
        for alias in node.names
    )
    assert imports == INSPECT_MODULE_IMPORTS
    names = {node.id for node in ast.walk(tree) if isinstance(node, ast.Name)}
    names.update(node.attr for node in ast.walk(tree) if isinstance(node, ast.Attribute))
    assert names.isdisjoint(
        {
            "make_outbox_engine",
            "ensure_outbox_schema",
            "TrackingOutbox",
            "resolve_outbox_path",
            "OUTBOX_METADATA",
            "immutable",
            "nolock",
        }
    )
    assert "immutable" not in source and "nolock" not in source
    register = root / "pipeline/backfill_register.py"
    planned: list[tuple[str, tuple[str, ...]]] = [
        ("setlister.tracking.outbox_inspect", ("OutboxUnavailableError", "open_outbox_read_only")),
    ]
    seen: list[tuple[str, tuple[str, ...]]] = []
    for file in root.rglob("*.py"):
        if file != module:
            for node in ast.walk(ast.parse(file.read_text(encoding="utf-8"))):
                if isinstance(node, ast.ImportFrom) and file == register and node.level == 0:
                    entry = (node.module or "", tuple(sorted(alias.name for alias in node.names)))
                    if entry in planned and all(alias.asname is None for alias in node.names):
                        seen.append(entry)
                        continue
                if isinstance(node, ast.ImportFrom):
                    assert "outbox_inspect" not in (node.module or "").split("."), file
                if isinstance(node, (ast.Import, ast.ImportFrom)):
                    assert all("outbox_inspect" not in alias.name.split(".") for alias in node.names), file
    assert sorted(seen) == planned
