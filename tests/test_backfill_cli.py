import ast
import json
import sqlite3
import sys
from collections.abc import Iterator
from contextlib import closing
from datetime import datetime
from importlib.util import resolve_name
from io import StringIO
from pathlib import Path
from unittest.mock import Mock

import pytest
from backfill_fixtures import (
    CREATED,
    PATH_TOKEN,
    REGISTERED_MS,
    SALT,
    SECRET,
    T0,
    TRACKING_ENV,
    RaisingEnviron,
    block_network,
    file_db,
    fingerprint,
)
from sqlalchemy.orm import Session

pytestmark = pytest.mark.integration


@pytest.fixture(autouse=True)
def offline(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> Iterator[None]:
    block_network(monkeypatch)
    cwd = tmp_path / "cwd"
    cwd.mkdir()
    (tmp_path / "db").mkdir()
    monkeypatch.chdir(cwd)
    yield
    assert capsys.readouterr() == ("", "")
    assert not (cwd / "data").exists()


def args(path: Path, sid: int = 1) -> list[str]:
    return ["--source-id", str(sid), "--database", str(path), "--dry-run"]


def assert_refused(buf: StringIO, reason: str) -> None:
    assert json.loads(buf.getvalue()) == {"reason": reason, "report_schema": "1", "status": "refused"}


def test_dry_run_prints_the_plan_and_changes_nothing(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from setlister.pipeline import backfill
    from setlister.pipeline.analysis_snapshot import AnalysisSnapshot, read_analysis_snapshot
    from setlister.pipeline.backfill_plan import backfill_plan, render_dry_run
    from setlister.tracking.keys import analysis_key

    path = file_db(tmp_path / "db")
    before = fingerprint(path)
    buf = StringIO()
    clock = Mock(return_value=REGISTERED_MS)
    closed = Mock()

    def read(session: Session, source_id: int) -> AnalysisSnapshot | None:
        close = session.close

        def record_close() -> None:
            close()
            assert not session.in_transaction()
            closed()

        monkeypatch.setattr(session, "close", record_close)
        snapshot = read_analysis_snapshot(session, source_id)
        assert not (session.new or session.dirty or session.deleted)
        return snapshot

    def check_key(salt: bytes, source_id: int, created_at: datetime) -> str:
        closed.assert_called_once_with()
        return analysis_key(salt, source_id, created_at)

    monkeypatch.setattr(backfill, "read_analysis_snapshot", read)
    monkeypatch.setattr(backfill, "analysis_key", check_key)
    assert backfill.main(args(path), environ=TRACKING_ENV, now_ms=clock, stdout=buf) == 0
    clock.assert_called_once_with()
    assert fingerprint(path) == before
    engine = backfill.open_read_only(path)
    try:
        with Session(engine) as session:
            snapshot = read_analysis_snapshot(session, 1)
            assert snapshot is not None
    finally:
        engine.dispose()
    key = analysis_key(SALT.encode(), 1, CREATED)
    plan = backfill_plan(snapshot, analysis_key=key, registered_ms=REGISTERED_MS)
    output = buf.getvalue()
    assert output.encode("ascii") == render_dry_run(plan)
    run = json.loads(output)["run"]
    assert run["analysis_key"] == key
    assert run["tags"]["tracksync.git_sha"] == "unknown"
    assert all(token not in output for token in (SECRET, SALT, PATH_TOKEN, "source_id"))


@pytest.mark.parametrize(
    ("case", "code", "reason"),
    [
        ("s2", 3, "classifier_undetermined"),
        ("recording", 2, "not_terminal"),
        ("absent", 2, "not_terminal"),
        ("pre_merge", 4, "unmerged_segments"),
        ("invalid", 5, "invalid_stored_data"),
        ("missing", 6, "database_unavailable"),
        ("corrupt", 6, "database_unavailable"),
        ("empty", 6, "database_unavailable"),
        ("disabled", 7, "tracking_disabled"),
        ("short", 7, "tracking_config_invalid"),
        ("early", 8, "clock_before_terminal"),
    ],
)
def test_refusals_map_to_exit_codes(tmp_path: Path, case: str, code: int, reason: str) -> None:
    from setlister.pipeline.backfill import main

    path = tmp_path / "db" / "missing.db"
    if case == "corrupt":
        path.write_bytes(b"invalid" * 100)
    elif case == "empty":
        path.touch()
    elif case != "missing":
        path = file_db(tmp_path / "db")
    updates = {
        "recording": "UPDATE sources SET status='recording' WHERE id=1",
        "pre_merge": "UPDATE segments SET chunk_index=0 WHERE source_id=1",
        "invalid": """UPDATE source_loudness SET "values"='[true, 3]' WHERE source_id=1""",
    }
    if case in updates:
        with closing(sqlite3.connect(path)) as db, db:
            db.execute(updates[case])
    env = TRACKING_ENV.copy() if case != "disabled" else {}
    if case == "short":
        env["SETLISTER_TRACKING_SALT"] = "x" * 31
    sid = {"s2": 2, "absent": 9999}.get(case, 1)
    now = T0 + 269999 if case == "early" else REGISTERED_MS
    before = fingerprint(path)
    buf = StringIO()
    assert main(args(path, sid), environ=env, now_ms=lambda: now, stdout=buf) == code
    assert_refused(buf, reason)
    assert fingerprint(path) == before


def test_without_dry_run_nothing_is_read(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from setlister.pipeline import backfill

    path = tmp_path / "db" / "missing.db"
    blocked = Mock(side_effect=AssertionError("unexpected DB or clock access"))
    monkeypatch.setattr(backfill, "open_read_only", blocked)
    buf = StringIO()
    assert backfill.main(args(path)[:-1], environ=RaisingEnviron(), now_ms=blocked, stdout=buf) == 10
    assert_refused(buf, "registration_not_enabled")
    assert not path.exists()


@pytest.mark.parametrize(
    "argv",
    [
        ["--source-id", "0", "--database", "a.db"],
        ["--source-id", "x", "--database", "a.db"],
        ["--database", "a.db"],
        ["--source-id", "1"],
        *[
            ["--source-id", "1", "--database", uri]
            for uri in ("sqlite:///a.db", "file:a.db", "https://example")
        ],
        ["--help"],
        ["--bogus"],
        ["--source", "1", "--database", "a.db"],
    ],
)
def test_usage_errors_exit_64_without_stderr(argv: list[str]) -> None:
    from setlister.pipeline.backfill import main

    buf = StringIO()
    assert main(argv, environ=RaisingEnviron(), stdout=buf) == 64
    assert_refused(buf, "usage")


@pytest.mark.parametrize("sid", [9223372036854775808, 9223372036854775807])
def test_source_id_beyond_sqlite_integer_is_usage(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, sid: int
) -> None:
    from setlister.pipeline import backfill
    from setlister.pipeline.backfill_plan import BackfillRefusal, render_refusal

    buf = StringIO()
    if sid == 9223372036854775808:
        path = tmp_path / "db" / "missing.db"
        blocked = Mock(side_effect=AssertionError("unexpected DB or clock access"))
        monkeypatch.setattr(backfill, "open_read_only", blocked)
        assert backfill.main(args(path, sid), environ=RaisingEnviron(), now_ms=blocked, stdout=buf) == 64
        assert buf.getvalue() == render_refusal(BackfillRefusal.USAGE).decode("ascii")
        assert not path.exists()
    else:
        path = file_db(tmp_path / "db")
        assert (
            backfill.main(args(path, sid), environ=TRACKING_ENV, now_ms=lambda: REGISTERED_MS, stdout=buf)
            == 2
        )
        assert_refused(buf, "not_terminal")


def test_defaults_read_the_process_environment(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    from setlister.pipeline import backfill

    monkeypatch.setattr(sys, "argv", ["backfill", *args(file_db(tmp_path / "db"))])
    for name, value in TRACKING_ENV.items():
        monkeypatch.setenv(name, value)
    monkeypatch.delenv("SETLISTER_TRACKING_EXPERIMENT", raising=False)
    monkeypatch.delenv("SETLISTER_TRACKING_TIMEOUT_SECONDS", raising=False)
    monkeypatch.setattr(backfill.time, "time_ns", lambda: REGISTERED_MS * 1_000_000)
    assert backfill.main() == 0
    out, err = capsys.readouterr()
    assert err == ""
    assert json.loads(out)["status"] == "ready"


def test_cli_module_imports_and_dependency_direction() -> None:
    from setlister.pipeline import backfill

    path = Path(backfill.__file__)
    root = path.parents[1]

    def imports(source: Path) -> set[str]:
        package = ".".join(source.parent.relative_to(root.parent).parts)
        names: set[str] = set()
        for node in ast.walk(ast.parse(source.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Import):
                names.update(alias.name for alias in node.names)
            elif isinstance(node, ast.ImportFrom):
                module = resolve_name("." * node.level + (node.module or ""), package)
                names.update(f"{module}.{alias.name}" for alias in node.names)
        return names

    assert imports(path) == {
        "argparse",
        "os",
        "sqlite3",
        "sys",
        "time",
        "collections.abc.Callable",
        "collections.abc.Mapping",
        "collections.abc.Sequence",
        "pathlib.Path",
        "typing.NoReturn",
        "typing.TextIO",
        "urllib.parse.quote",
        "httpx",
        "setlister.tracking.rest.MlflowRestClient",
        "setlister.tracking.rest.build_http_client",
        "setlister.pipeline.backfill_register.RegisterStatus",
        "setlister.pipeline.backfill_register.register_backfill",
        "setlister.pipeline.backfill_register.render_registration",
        "pydantic.ValidationError",
        "sqlalchemy.Engine",
        "sqlalchemy.create_engine",
        "sqlalchemy.event",
        "sqlalchemy.engine.Connection",
        "sqlalchemy.exc.SQLAlchemyError",
        "sqlalchemy.orm.sessionmaker",
        "sqlalchemy.pool.NullPool",
        "setlister.pipeline.analysis_snapshot.read_analysis_snapshot",
        "setlister.pipeline.backfill_plan.BackfillRefusal",
        "setlister.pipeline.backfill_plan.BackfillRefused",
        "setlister.pipeline.backfill_plan.backfill_plan",
        "setlister.pipeline.backfill_plan.render_dry_run",
        "setlister.pipeline.backfill_plan.render_refusal",
        "setlister.tracking.config.TrackingConfigError",
        "setlister.tracking.config.load_tracking_config",
        "setlister.tracking.keys.analysis_key",
    }
    for directory in ("api", "ingest", "db", "tracking", "segmentation", "recognition"):
        for source in (root / directory).rglob("*.py"):
            assert not any(name.startswith("setlister.pipeline.backfill") for name in imports(source)), source
