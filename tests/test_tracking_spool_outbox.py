from pathlib import Path

import pytest
from tracking_spool_fixtures import make_v1_outbox, seed_v1_rows, table_dump

from setlister.tracking.outbox import ensure_outbox_schema, make_outbox_engine

pytestmark = pytest.mark.integration


def test_outbox_schema_v2_adds_the_artifact_spool_table(tmp_path: Path) -> None:
    engine = make_outbox_engine(tmp_path / "outbox.db")
    try:
        ensure_outbox_schema(engine)
        ensure_outbox_schema(engine)
        with engine.connect() as conn:
            assert conn.exec_driver_sql("PRAGMA user_version").scalar_one() == 2
            tables = conn.exec_driver_sql("SELECT name FROM sqlite_master WHERE type='table'")
            assert set(tables.scalars()) == {
                "tracking_outbox_runs",
                "tracking_outbox_events",
                "tracking_outbox_artifacts",
            }
            columns = conn.exec_driver_sql("PRAGMA table_info(tracking_outbox_artifacts)")
            assert [(r[1], r[2], r[3], r[5]) for r in columns] == [
                ("analysis_key", "VARCHAR(32)", 1, 1),
                ("artifact_schema_version", "VARCHAR(8)", 1, 0),
                ("body", "TEXT", 1, 0),
                ("sha256", "VARCHAR(64)", 1, 0),
                ("size_bytes", "INTEGER", 1, 0),
                ("created_ms", "BIGINT", 1, 0),
            ]
            fk = conn.exec_driver_sql("PRAGMA foreign_key_list(tracking_outbox_artifacts)").one()
            assert fk[2:5] == ("tracking_outbox_runs", "analysis_key", "analysis_key")
    finally:
        engine.dispose()


def test_outbox_schema_migrates_v1_rows_unchanged(tmp_path: Path) -> None:
    engine = make_v1_outbox(tmp_path / "outbox.db")
    try:
        seed_v1_rows(engine)
        runs = table_dump(engine, "tracking_outbox_runs")
        events = table_dump(engine, "tracking_outbox_events")
        for _ in range(2):
            ensure_outbox_schema(engine)
            with engine.connect() as conn:
                assert conn.exec_driver_sql("PRAGMA user_version").scalar_one() == 2
            assert table_dump(engine, "tracking_outbox_runs") == runs
            assert table_dump(engine, "tracking_outbox_events") == events
            assert table_dump(engine, "tracking_outbox_artifacts") == []
    finally:
        engine.dispose()
