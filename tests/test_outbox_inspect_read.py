import sqlite3
from contextlib import closing
from pathlib import Path
from time import monotonic

import pytest
from outbox_inspect_fixtures import (
    BACKFILL_KEY,
    INSPECT_MODULE_IMPORTS,
    LIVE_KEY,
    SECRET,
    UPLOAD_KEY,
    closed_outbox,
    expected_inspection,
    fingerprint,
    inject_on,
    inspect_module_imports,
    make_v1_outbox,
    seed_v1_rows,
    traced,
)

from setlister.tracking import outbox_inspect as inspect
from setlister.tracking.outbox_inspect import InspectRefusal, InspectRefused, open_outbox_read_only

pytestmark = pytest.mark.integration


def test_reads_stopped_rows_with_reason_and_spool(tmp_path: Path) -> None:
    with closing(open_outbox_read_only(closed_outbox(tmp_path))) as db:
        assert inspect.read_outbox_inspection(db, limit=100) == expected_inspection()
        assert db.in_transaction is False


def test_limit_truncates_but_totals_cover_all_rows(tmp_path: Path) -> None:
    with closing(open_outbox_read_only(closed_outbox(tmp_path))) as db:
        full = inspect.read_outbox_inspection(db, limit=100)
        assert inspect.read_outbox_inspection(db, limit=2) == full.model_copy(
            update={"limit": 2, "truncated": True, "stopped": full.stopped[:2]}
        )


@pytest.mark.parametrize("limit", [0, 1001, True, 2.0])
def test_invalid_limit_reads_nothing(tmp_path: Path, limit: int) -> None:
    with closing(open_outbox_read_only(closed_outbox(tmp_path))) as db:
        statements = traced(db)
        with pytest.raises(ValueError, match="inspection limit must be within 1[.][.]1000"):
            inspect.read_outbox_inspection(db, limit=limit)
        assert statements == []


def test_v1_outbox_has_no_spool_and_is_not_migrated(tmp_path: Path) -> None:
    path = tmp_path / "v1.db"
    engine = make_v1_outbox(path)
    try:
        seed_v1_rows(engine)
    finally:
        engine.dispose()
    before = fingerprint(path)[path.name][2]
    with closing(open_outbox_read_only(path)) as db:
        report = inspect.read_outbox_inspection(db, limit=100)
        assert report.schema_version == 1
        (row,) = report.stopped
        assert row.analysis_key == UPLOAD_KEY
        assert row.last_error == "unrecognized"
        assert row.spool.present is False
        assert report.stopped_spool_count == report.stopped_spool_bytes == 0
    assert fingerprint(path)[path.name][2] == before
    with closing(open_outbox_read_only(path)) as db:
        assert db.execute("PRAGMA user_version").fetchone() == (1,)
        assert not db.execute("PRAGMA table_info(tracking_outbox_artifacts)").fetchall()


@pytest.mark.parametrize(
    "sql",
    [
        None,
        "PRAGMA user_version=3",
        "DROP TABLE tracking_outbox_artifacts",
        "ALTER TABLE tracking_outbox_runs DROP COLUMN last_error",
    ],
)
def test_unsupported_schemas_are_refused(tmp_path: Path, sql: str | None) -> None:
    path = tmp_path / "empty.db" if sql is None else closed_outbox(tmp_path)
    with closing(sqlite3.connect(path)) as writer:
        if sql:
            writer.execute(sql)
    with closing(open_outbox_read_only(path)) as db:
        with pytest.raises(InspectRefused) as exc:
            inspect.read_outbox_inspection(db, limit=100)
        assert exc.value.reason == InspectRefusal.UNSUPPORTED_SCHEMA
        assert not db.in_transaction


@pytest.mark.parametrize(
    ("column", "value"),
    [
        ("analysis_key", SECRET),
        ("attempts", "abc"),
        ("attempts", -1),
        ("created_ms", 1.5),
        ("size_bytes", "abc"),
    ],
)
def test_invalid_stored_values_are_refused(tmp_path: Path, column: str, value: str | int | float) -> None:
    path = closed_outbox(tmp_path)
    table = "tracking_outbox_artifacts" if column == "size_bytes" else "tracking_outbox_runs"
    with closing(sqlite3.connect(path)) as writer, writer:
        writer.execute(f"UPDATE {table} SET {column}=? WHERE analysis_key=?", (value, LIVE_KEY))
    with closing(open_outbox_read_only(path)) as db:
        with pytest.raises(InspectRefused) as exc:
            inspect.read_outbox_inspection(db, limit=100)
        assert exc.value.reason == InspectRefusal.INVALID_STORED_DATA
        assert str(exc.value) == "invalid_stored_data"
        assert not db.in_transaction


def test_stored_spool_columns_are_reported_as_stored(tmp_path: Path) -> None:
    path = closed_outbox(tmp_path)
    with closing(sqlite3.connect(path)) as writer, writer:
        writer.execute(
            "UPDATE tracking_outbox_artifacts SET artifact_schema_version='v2', size_bytes=1 "
            "WHERE analysis_key=?",
            (LIVE_KEY,),
        )
    with closing(open_outbox_read_only(path)) as db:
        report = inspect.read_outbox_inspection(db, limit=100)
        assert report.stopped[1].spool.artifact_schema_version == "invalid"
        assert report.stopped[1].spool.size_bytes == 1
        assert report.stopped_spool_bytes == 3435


_MOVE = "UPDATE tracking_outbox_runs SET state='pending' WHERE analysis_key=?"


def test_one_transaction_reads_one_snapshot(tmp_path: Path) -> None:
    path = closed_outbox(tmp_path)
    with closing(open_outbox_read_only(path)) as db, closing(sqlite3.connect(path)) as writer:

        def move() -> None:
            with writer:
                writer.execute(_MOVE, (BACKFILL_KEY,))

        inject_on(db, "SELECT r.analysis_key", move)
        assert inspect.read_outbox_inspection(db, limit=100) == expected_inspection()
        after = inspect.read_outbox_inspection(db, limit=100)
        assert after.rows_by_state["stopped"] == len(after.stopped) == 3


def test_open_writer_does_not_block_the_read(tmp_path: Path) -> None:
    path = closed_outbox(tmp_path)
    with closing(sqlite3.connect(path)) as writer:
        writer.execute("BEGIN IMMEDIATE")
        writer.execute(_MOVE, (BACKFILL_KEY,))
        start = monotonic()
        with closing(open_outbox_read_only(path)) as db:
            report = inspect.read_outbox_inspection(db, limit=100)
        assert monotonic() - start < 2
        assert report == expected_inspection()


def test_read_selects_only_contract_columns(tmp_path: Path) -> None:
    with closing(open_outbox_read_only(closed_outbox(tmp_path))) as db:
        statements = traced(db)
        inspect.read_outbox_inspection(db, limit=100)
        assert statements[0] == "BEGIN"
        assert statements[-1] == "ROLLBACK"
        for sql in statements:
            assert sql.lstrip().startswith(
                ("BEGIN", "ROLLBACK", "PRAGMA user_version", "PRAGMA table_info(", "SELECT")
            )
            for forbidden in (
                "opening_tags",
                "run_name",
                "artifact_uri",
                "lease_owner",
                "body",
                "sha256",
                "event_id",
                "run_id",
            ):
                assert forbidden not in sql.lower().replace("run_id is not null", "")


def test_read_module_imports() -> None:
    assert inspect_module_imports() == INSPECT_MODULE_IMPORTS


def test_schema_refusal_survives_an_already_rolled_back_transaction(tmp_path: Path) -> None:
    path = tmp_path / "empty.db"
    path.touch()
    with closing(open_outbox_read_only(path)) as db:
        inject_on(db, "PRAGMA user_version", db.rollback)
        with pytest.raises(InspectRefused) as exc:
            inspect.read_outbox_inspection(db, limit=100)
        assert exc.value.reason == InspectRefusal.UNSUPPORTED_SCHEMA
