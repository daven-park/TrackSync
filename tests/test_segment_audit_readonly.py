from __future__ import annotations

import ast
import sqlite3
from collections.abc import Callable
from contextlib import closing
from hashlib import sha256
from pathlib import Path
from typing import Never

import pytest

from setlister.pipeline import segment_audit

pytestmark = pytest.mark.integration


def _write_database(path: Path, *, wal: bool = False) -> None:
    with closing(sqlite3.connect(path)) as connection:
        if wal:
            assert connection.execute("PRAGMA journal_mode=WAL").fetchone() == ("wal",)
        connection.executescript("""
            CREATE TABLE sources (id INTEGER, status TEXT, title TEXT);
            CREATE TABLE chunks (source_id INTEGER, chunk_index INTEGER, audio_path TEXT);
            CREATE TABLE users (email TEXT);
            INSERT INTO sources VALUES (1, 'done', 'private title');
            INSERT INTO chunks VALUES (1, 0, 'private audio path');
            INSERT INTO users VALUES ('private@example.invalid');
            """)
        connection.commit()


def _digest(path: Path) -> str:
    return sha256(path.read_bytes()).hexdigest()


def _file_names(root: Path) -> list[str]:
    return sorted(path.relative_to(root).as_posix() for path in root.rglob("*"))


def test_open_readonly_reads_allowed_columns(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(tmp_path)
    active = tmp_path / "data" / "setlister.db"
    active.parent.mkdir()
    _write_database(active)
    monkeypatch.setenv("SETLISTER_DATABASE_URL", f"sqlite:///{active.as_posix()}")
    path = tmp_path / "audit # copy.db"
    with closing(sqlite3.connect(path)) as db:
        db.executescript("""
            CREATE TABLE sources (id INTEGER, status TEXT, created_at TEXT DEFAULT CURRENT_TIMESTAMP);
            INSERT INTO sources VALUES (1, 'done', '2026-01-02 03:04:05');
            CREATE TABLE chunks (source_id INTEGER, chunk_index INTEGER);
            INSERT INTO chunks VALUES (1, 0);
            """)

    assert (
        segment_audit._authorize(sqlite3.SQLITE_FUNCTION, None, "CURRENT_TIMESTAMP", None, None)
        == sqlite3.SQLITE_OK
    )
    for name in ("current_timestamp", "CURRENT_DATE", "datetime"):
        assert (
            segment_audit._authorize(sqlite3.SQLITE_FUNCTION, None, name, None, None) == sqlite3.SQLITE_DENY
        )
    with closing(segment_audit.open_readonly(path)) as connection:
        assert connection.execute("SELECT id, status, created_at FROM sources").fetchall() == [
            (1, "done", "2026-01-02 03:04:05")
        ]
        assert connection.execute("SELECT id, status FROM sources").fetchall() == [(1, "done")]
        assert connection.execute("SELECT source_id, chunk_index FROM chunks").fetchall() == [(1, 0)]
        assert connection.execute("SELECT 1 FROM sources").fetchall() == [(1,)]
        assert connection.execute(
            "SELECT json_valid('[]'), json_type('[]'), json_array_length('[]')"
        ).fetchone() == (
            1,
            "array",
            0,
        )
        for table in ("sqlite_master", "sqlite_schema"):
            assert connection.execute(
                f"SELECT type, name FROM {table} WHERE name = 'sources'"
            ).fetchall() == [("table", "sources")]


@pytest.mark.parametrize(
    "sql",
    [
        "INSERT INTO sources VALUES (2, 'done', 'title')",
        "UPDATE sources SET status = 'failed'",
        "DELETE FROM sources",
        "CREATE TABLE new_table (id INTEGER)",
        "CREATE TEMP TABLE new_table (id INTEGER)",
        "DROP TABLE sources",
        "ATTACH DATABASE 'attached.db' AS attached",
        "VACUUM INTO 'vacuum.db'",
        "PRAGMA query_only = OFF",
        "SELECT load_extension('x')",
    ],
)
def test_open_readonly_refuses_every_write(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, sql: str) -> None:
    monkeypatch.chdir(tmp_path)
    path = tmp_path / "audit.db"
    _write_database(path)
    digest = _digest(path)

    with closing(segment_audit.open_readonly(path)) as connection:
        with pytest.raises(sqlite3.DatabaseError):
            connection.execute(sql)
        assert _digest(path) == digest
        assert _file_names(tmp_path) == ["audit.db"]

    assert _digest(path) == digest
    assert _file_names(tmp_path) == ["audit.db"]


@pytest.mark.parametrize(
    "sql",
    [
        "SELECT audio_path FROM chunks",
        "SELECT title FROM sources",
        "SELECT * FROM sources",
        "SELECT * FROM chunks",
        "SELECT email FROM users",
    ],
)
def test_open_readonly_refuses_private_columns(tmp_path: Path, sql: str) -> None:
    path = tmp_path / "audit.db"
    _write_database(path)

    with closing(segment_audit.open_readonly(path)) as connection, pytest.raises(sqlite3.DatabaseError):
        connection.execute(sql)


@pytest.mark.parametrize(
    ("case", "reason"),
    [
        ("missing", "not a regular file"),
        ("directory", "not a regular file"),
        ("-wal", "sidecar file present"),
        ("-shm", "sidecar file present"),
        ("-journal", "sidecar file present"),
        ("configured", "configured database"),
        ("default", "default database"),
        ("empty", "not a SQLite database header"),
        ("short", "not a SQLite database header"),
        ("signature", "not a SQLite database header"),
        ("wal", "WAL-mode database; make a rollback-journal backup"),
        ("write-version-wal", "WAL-mode database; make a rollback-journal backup"),
        ("read-version-wal", "WAL-mode database; make a rollback-journal backup"),
        ("unsupported-version", "unsupported file format version"),
        ("unreadable", "unreadable"),
    ],
)
def test_open_readonly_rejects_unsafe_inputs(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, case: str, reason: str
) -> None:
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("SETLISTER_DATABASE_URL", raising=False)
    path = tmp_path / "audit.db"

    if case == "directory":
        path.mkdir()
    elif case == "configured":
        active = tmp_path / "configured.db"
        _write_database(active, wal=True)
        path.hardlink_to(active)
        monkeypatch.setenv("SETLISTER_DATABASE_URL", f"sqlite:///{active.as_posix()}?timeout=1")
    elif case == "default":
        path = tmp_path / "data" / "setlister.db"
        path.parent.mkdir()
        _write_database(path, wal=True)
    elif case == "empty":
        path.touch()
    elif case == "short":
        path.write_bytes(b"SQLite format 3\x00".ljust(99, b"\x00"))
    elif case == "wal":
        _write_database(path, wal=True)
        assert _file_names(tmp_path) == ["audit.db"]
        assert path.read_bytes()[18:20] == bytes((2, 2))
    elif case != "missing":
        _write_database(path)
        if case.startswith("-"):
            Path(f"{path}{case}").touch()
        elif case == "signature":
            path.write_bytes(b"X" + path.read_bytes()[1:])
        elif case != "unreadable":
            versions = {
                "write-version-wal": (2, 1),
                "read-version-wal": (1, 2),
                "unsupported-version": (3, 3),
            }
            contents = path.read_bytes()
            path.write_bytes(contents[:18] + bytes(versions[case]) + contents[20:])

    if case in {"configured", "default"}:
        assert path.read_bytes()[18:20] == bytes((2, 2))
    files_before = _file_names(tmp_path)
    digest_before = _digest(path) if path.is_file() else None

    def unexpected_connect(*args: str | Path, **kwargs: bool) -> Never:
        pytest.fail("Rejected input reached sqlite3.connect")

    def unexpected_open(file: Path, mode: str) -> Never:
        pytest.fail(f"Rejected input reached Path.open({file}, {mode})")

    def unreadable_open(file: Path, mode: str) -> Never:
        assert file == path.resolve()
        assert mode == "rb"
        raise OSError(f"Unable to open {file}")

    with monkeypatch.context() as patch:
        patch.setattr(sqlite3, "connect", unexpected_connect)
        if case in {"configured", "default"}:
            patch.setattr(Path, "open", unexpected_open)
        if case == "unreadable":
            patch.setattr(Path, "open", unreadable_open)
        with pytest.raises(segment_audit.AuditInputError) as error:
            segment_audit.open_readonly(path)

    assert str(error.value) == f"{path.name}: {reason}"
    assert str(tmp_path) not in str(error.value)
    assert error.value.__cause__ is None
    assert error.value.__suppress_context__
    assert _file_names(tmp_path) == files_before
    if digest_before is not None:
        assert _digest(path) == digest_before


def test_open_readonly_accepts_rollback_backup_of_wal_source(tmp_path: Path) -> None:
    source_path = tmp_path / "source" / "audit.db"
    copy_path = tmp_path / "copy" / "audit.db"
    source_path.parent.mkdir()
    copy_path.parent.mkdir()
    _write_database(source_path, wal=True)
    assert source_path.read_bytes()[18:20] == bytes((2, 2))
    assert _file_names(source_path.parent) == ["audit.db"]
    source_digest = _digest(source_path)

    with closing(sqlite3.connect(source_path)) as source, closing(sqlite3.connect(copy_path)) as copy:
        source.backup(copy)
        assert copy.execute("PRAGMA journal_mode=DELETE").fetchone() == ("delete",)

    assert _digest(source_path) == source_digest
    assert _file_names(source_path.parent) == ["audit.db"]
    assert copy_path.read_bytes()[18:20] == bytes((1, 1))
    assert _file_names(copy_path.parent) == ["audit.db"]
    copy_digest = _digest(copy_path)

    with closing(segment_audit.open_readonly(copy_path)) as connection:
        assert connection.execute("SELECT id, status FROM sources").fetchall() == [(1, "done")]
        assert _digest(copy_path) == copy_digest
        assert _file_names(copy_path.parent) == ["audit.db"]

    assert _digest(copy_path) == copy_digest
    assert _file_names(copy_path.parent) == ["audit.db"]


@pytest.mark.parametrize("fail_at", ["execute", "set_authorizer"])
def test_open_readonly_closes_connection_on_setup_error(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, fail_at: str
) -> None:
    path = tmp_path / "audit.db"
    _write_database(path)
    setup_error = sqlite3.OperationalError("setup failed")
    calls: list[str] = []

    class SetupConnection:
        def execute(self, sql: str) -> None:
            assert sql == "PRAGMA query_only = ON"
            calls.append("execute")
            if fail_at == "execute":
                raise setup_error

        def set_authorizer(
            self, callback: Callable[[int, str | None, str | None, str | None, str | None], int]
        ) -> Never:
            assert callable(callback)
            calls.append("set_authorizer")
            raise setup_error

        def close(self) -> None:
            calls.append("close")

    def connect(database: str, *, uri: bool) -> SetupConnection:
        assert database == path.resolve().as_uri() + "?mode=ro"
        assert uri
        return SetupConnection()

    monkeypatch.setattr(sqlite3, "connect", connect)
    with pytest.raises(sqlite3.OperationalError) as error:
        segment_audit.open_readonly(path)

    assert error.value is setup_error
    assert calls == (["execute", "close"] if fail_at == "execute" else ["execute", "set_authorizer", "close"])


def test_segment_audit_imports_no_media_or_network_modules() -> None:
    forbidden = (
        "setlister.ingest",
        "setlister.api",
        "setlister.db.database",
        "subprocess",
        "socket",
        "urllib",
        "httpx",
        "shutil",
        "numpy",
    )
    tree = ast.parse(Path(segment_audit.__file__).read_text(encoding="utf-8"))
    imports = [
        alias.name if isinstance(node, ast.Import) else f"{node.module}.{alias.name}"
        for node in ast.walk(tree)
        if isinstance(node, ast.Import | ast.ImportFrom)
        for alias in node.names
    ]
    for name in imports:
        assert not any(name == module or name.startswith(f"{module}.") for module in forbidden)
