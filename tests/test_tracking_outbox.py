"""Exercise the tracking outbox against isolated SQLite files."""

import sqlite3
from contextlib import closing
from pathlib import Path

import pytest
from sqlalchemy.exc import OperationalError

from setlister.tracking.outbox import OutboxError, ensure_outbox_schema, make_outbox_engine

pytestmark = pytest.mark.integration


def test_outbox_engine_uses_durable_serialized_sqlite(tmp_path: Path) -> None:
    path = tmp_path / "outbox.db"
    engine = make_outbox_engine(path)
    assert not path.exists()
    other = make_outbox_engine(path, busy_timeout_seconds=0.1)
    try:
        ensure_outbox_schema(engine)
        ensure_outbox_schema(engine)
        with engine.begin() as conn:
            assert conn.exec_driver_sql("PRAGMA journal_mode").scalar_one() == "wal"
            assert conn.exec_driver_sql("PRAGMA synchronous").scalar_one() == 2
            assert conn.exec_driver_sql("PRAGMA foreign_keys").scalar_one() == 1
            assert conn.exec_driver_sql("PRAGMA user_version").scalar_one() == 1
            assert conn.exec_driver_sql("PRAGMA busy_timeout").scalar_one() == 2000
            tables = conn.exec_driver_sql("SELECT name FROM sqlite_master WHERE type='table'")
            assert set(tables.scalars()) == {"tracking_outbox_runs", "tracking_outbox_events"}

        with engine.begin(), pytest.raises(OperationalError, match="database is locked"), other.begin():
            pytest.fail("second writer acquired the lock")
        with other.begin() as conn:
            assert conn.exec_driver_sql("PRAGMA busy_timeout").scalar_one() == 100
    finally:
        other.dispose()
        engine.dispose()


_PATH_ERROR = "tracking outbox path must be an absolute file path"
_TIMEOUT_ERROR = "tracking outbox busy timeout must be within (0, 30] seconds"


@pytest.mark.parametrize(
    ("location", "timeout", "message"),
    [
        ("relative", 2, _PATH_ERROR),
        ("memory", 2, _PATH_ERROR),
        ("absolute_memory", 2, _PATH_ERROR),
        ("missing", 2, "tracking outbox directory does not exist"),
        ("file", 0, _TIMEOUT_ERROR),
        ("file", 31, _TIMEOUT_ERROR),
        ("file", float("nan"), _TIMEOUT_ERROR),
        ("file", float("inf"), _TIMEOUT_ERROR),
        ("version", 2, "unsupported tracking outbox schema version"),
    ],
)
def test_outbox_engine_rejects_unsafe_locations_and_versions(
    tmp_path: Path, location: str, timeout: float, message: str
) -> None:
    path = tmp_path / "outbox.db"
    if location == "version":
        with closing(sqlite3.connect(path)) as db:
            db.execute("PRAGMA user_version=7")
        engine = make_outbox_engine(path)
        try:
            with pytest.raises(OutboxError) as caught:
                ensure_outbox_schema(engine)
        finally:
            engine.dispose()
        with closing(sqlite3.connect(path)) as db:
            assert db.execute("PRAGMA user_version").fetchone() == (7,)
            assert db.execute("SELECT name FROM sqlite_master").fetchall() == []
    else:
        paths = {
            "relative": Path("outbox.db"),
            "memory": Path(":memory:"),
            "absolute_memory": tmp_path / ":memory:",
            "missing": tmp_path / "missing" / "outbox.db",
            "file": path,
        }
        with pytest.raises(OutboxError) as caught:
            make_outbox_engine(paths[location], busy_timeout_seconds=timeout)
        assert not (tmp_path / "missing").exists()
        assert not path.exists()
    assert str(caught.value) == message
    assert str(tmp_path) not in str(caught.value)
