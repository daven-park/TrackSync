import sqlite3
from contextlib import closing
from pathlib import Path

import pytest
from backfill_fixtures import file_db, fingerprint
from sqlalchemy import text
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from setlister.pipeline import backfill
from setlister.pipeline.backfill import DatabaseUnavailableError, open_read_only, read_only_uri

pytestmark = pytest.mark.integration


def test_read_only_uri_escapes_the_path() -> None:
    source = Path(backfill.__file__).read_text(encoding="utf-8")
    for forbidden in ("immutable", "nolock", "mode=rw"):
        assert forbidden not in source
    assert read_only_uri(Path("/srv/a #b&c %25 한글.db")) == (
        "file:/srv/a%20%23b%26c%20%2525%20%ED%95%9C%EA%B8%80.db?mode=ro"
    )
    assert read_only_uri(Path("C:/x/a.db")) == "file:/C:/x/a.db?mode=ro"


def test_special_path_reads_without_writing(tmp_path: Path) -> None:
    path = file_db(tmp_path)
    before = fingerprint(path)
    engine = open_read_only(path)
    try:
        with engine.connect() as conn:
            assert conn.exec_driver_sql("SELECT count(*) FROM sources").scalar_one() == 2
            assert conn.exec_driver_sql("PRAGMA query_only").scalar_one() == 1
            with pytest.raises(OperationalError, match="readonly"):
                conn.exec_driver_sql("INSERT INTO sources DEFAULT VALUES")
        # Check the mode change outside BEGIN so transaction rules cannot mask readonly.
        with (
            closing(engine.raw_connection()) as raw,
            pytest.raises(sqlite3.OperationalError, match="readonly"),
        ):
            raw.cursor().execute("PRAGMA journal_mode=WAL")
    finally:
        engine.dispose()
    assert fingerprint(path) == before


def test_unescaped_uri_counterexample_creates_a_file(tmp_path: Path) -> None:
    path = file_db(tmp_path)
    before = fingerprint(path)
    with closing(sqlite3.connect("file:" + path.as_posix() + "?mode=ro", uri=True)) as conn:
        assert conn.execute("SELECT name FROM sqlite_master WHERE name='sources'").fetchall() == []
    assert len(fingerprint(path).keys() - before.keys()) == 1


def test_wal_reader_sees_only_committed_rows_and_changes_no_bytes(tmp_path: Path) -> None:
    path = file_db(tmp_path, wal=True)
    with closing(sqlite3.connect(path)) as writer:
        writer.execute("PRAGMA wal_autocheckpoint=0")
        writer.execute("CREATE TABLE probe (id INTEGER)")
        writer.execute("INSERT INTO probe VALUES (1), (2)")
        writer.commit()
        writer.execute("INSERT INTO probe VALUES (3)")
        before = fingerprint(path)
        engine = open_read_only(path)
        try:
            with engine.connect() as conn:
                assert conn.exec_driver_sql("SELECT id FROM probe ORDER BY id").scalars().all() == [1, 2]
        finally:
            engine.dispose()
        after = fingerprint(path)
        for name in (path.name, path.name + "-wal"):
            assert before[name][2] == after[name][2]
        shm = path.name + "-shm"
        assert before[shm][:2] == after[shm][:2]


@pytest.mark.parametrize("wal", [True, False], ids=["wal", "delete"])
def test_one_session_reads_one_snapshot(tmp_path: Path, wal: bool) -> None:
    path = file_db(tmp_path, wal=wal)
    count = text("SELECT count(*) FROM sources")
    with closing(sqlite3.connect(path, timeout=0.1)) as writer:
        engine = open_read_only(path)
        try:
            with Session(engine) as session:
                assert session.scalar(count) == 2
                writer.execute("DELETE FROM sources WHERE id=2")
                if wal:
                    writer.commit()
                else:
                    with pytest.raises(sqlite3.OperationalError, match="database is locked"):
                        writer.commit()
                    writer.rollback()
                assert session.scalar(count) == 2
            with Session(engine) as fresh:
                assert fresh.scalar(count) == (1 if wal else 2)
        finally:
            engine.dispose()


def test_unavailable_databases_are_not_created(tmp_path: Path) -> None:
    missing = tmp_path / "missing.db"
    invalid = tmp_path / "invalid.db"
    invalid.write_bytes(b"invalid database")
    for path in (missing, tmp_path, invalid, tmp_path / "a\x00b"):
        with pytest.raises(DatabaseUnavailableError) as exc:
            open_read_only(path)
        assert str(exc.value) == "database is unavailable"
        assert not missing.exists()
