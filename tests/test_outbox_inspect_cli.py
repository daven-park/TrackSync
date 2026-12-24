import ast
import json
import sqlite3
import sys
from contextlib import closing
from io import StringIO
from pathlib import Path

import pytest
from outbox_inspect_fixtures import (
    INSPECT_MODULE_IMPORTS,
    LIVE_KEY,
    PATH_TOKEN,
    SECRET,
    block_network,
    closed_outbox,
    fingerprint,
    inspect_module_imports,
)

from setlister.tracking import outbox_inspect as inspect

pytestmark = pytest.mark.integration


def _run(capsys: pytest.CaptureFixture[str], args: list[str], code: int) -> str:
    assert inspect.main(args) == code
    captured = capsys.readouterr()
    assert captured.err == ""
    json.loads(captured.out)
    return captured.out


def test_cli_prints_the_report_and_changes_nothing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    block_network(monkeypatch)
    folder = tmp_path / PATH_TOKEN
    folder.mkdir()
    path = closed_outbox(folder)
    other = closed_outbox(tmp_path, "other.db")
    with closing(sqlite3.connect(other)) as db, db:
        db.execute("PRAGMA user_version=3")
    monkeypatch.setenv("SETLISTER_TRACKING_OUTBOX_PATH", str(other))
    monkeypatch.setenv("SETLISTER_TRACKING_SALT", SECRET)
    work = tmp_path / "empty"
    work.mkdir()
    monkeypatch.chdir(work)
    before = fingerprint(path)[path.name]
    output = _run(capsys, ["--outbox", str(path)], 0)
    assert fingerprint(path)[path.name] == before
    assert not list(work.iterdir())
    assert SECRET not in output and PATH_TOKEN not in output
    with closing(inspect.open_outbox_read_only(path)) as reader:
        assert output.encode("ascii") == inspect.render_inspection(
            inspect.read_outbox_inspection(reader, limit=100)
        )


def test_cli_output_is_deterministic(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    args = ["--outbox", str(closed_outbox(tmp_path))]
    output = StringIO()
    assert inspect.main(args, stdout=output) == 0
    assert capsys.readouterr() == ("", "")
    assert output.getvalue() == _run(capsys, args, 0)


def test_cli_limit_truncates(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    report = json.loads(_run(capsys, ["--outbox", str(closed_outbox(tmp_path)), "--limit", "1"], 0))
    assert len(report["stopped"]) == 1
    assert report["truncated"] is True


@pytest.mark.parametrize(
    ("case", "code", "reason"),
    [
        ("missing", 6, "outbox_unavailable"),
        ("directory", 6, "outbox_unavailable"),
        ("invalid", 6, "outbox_unavailable"),
        ("version", 5, "unsupported_schema"),
        ("key", 4, "invalid_stored_data"),
        ("overflow", 6, "outbox_unavailable"),
    ],
)
def test_refusals_map_to_exit_codes(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], case: str, code: int, reason: str
) -> None:
    path = tmp_path / "test.db"
    if case == "directory":
        path.mkdir()
    elif case == "invalid":
        path.write_text(SECRET, encoding="utf-8")
    elif case != "missing":
        path = closed_outbox(tmp_path)
        with closing(sqlite3.connect(path)) as db, db:
            if case == "version":
                db.execute("PRAGMA user_version=3")
            elif case == "key":
                db.execute(
                    "UPDATE tracking_outbox_runs SET analysis_key=? WHERE analysis_key=?", (SECRET, LIVE_KEY)
                )
            else:
                db.execute("UPDATE tracking_outbox_artifacts SET size_bytes=?", (2**63 - 1,))
    output = _run(capsys, ["--outbox", str(path)], code)
    assert output.encode("ascii") == inspect.render_refusal(inspect.InspectRefusal(reason))
    if case == "missing":
        assert not path.exists()


def test_sqlite_errors_while_reading_are_unavailable(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    connections: list[sqlite3.Connection] = []

    def fail(db: sqlite3.Connection, *, limit: int) -> None:
        connections.append(db)
        raise sqlite3.OperationalError(SECRET)

    monkeypatch.setattr(inspect, "read_outbox_inspection", fail)
    output = _run(capsys, ["--outbox", str(closed_outbox(tmp_path))], 6)
    assert output.encode("ascii") == inspect.render_refusal(inspect.InspectRefusal.OUTBOX_UNAVAILABLE)
    with pytest.raises(sqlite3.ProgrammingError, match="closed"):
        connections[0].execute("SELECT 1")


@pytest.mark.parametrize(
    "args",
    [
        [],
        ["--outbox"],
        ["--outbox", ""],
        ["--outbox", "sqlite:///x.db"],
        ["--outbox", "file:x.db"],
        ["--outbox", "http://x/y"],
        ["--out", PATH_TOKEN],
        *[["--outbox", PATH_TOKEN, "--limit", value] for value in ("0", "1001", "x")],
        ["--outbox", PATH_TOKEN, "--requeue", LIVE_KEY],
        *[["--outbox", PATH_TOKEN, flag] for flag in ("--delete", "--finalize", "--help")],
    ],
)
def test_usage_errors_exit_64_without_opening(
    args: list[str], monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    def fail(path: Path) -> None:
        pytest.fail("unexpected open")

    monkeypatch.setattr(inspect, "open_outbox_read_only", fail)
    assert _run(capsys, args, 64).encode("ascii") == inspect.render_refusal(inspect.InspectRefusal.USAGE)


def test_defaults_use_process_argv_and_stdout(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(sys, "argv", ["inspect", "--outbox", str(closed_outbox(tmp_path))])
    assert inspect.main() == 0
    captured = capsys.readouterr()
    assert captured.err == ""
    assert json.loads(captured.out)["status"] == "ok"


def test_cli_module_imports_and_dependency_direction() -> None:
    assert inspect_module_imports() == INSPECT_MODULE_IMPORTS
    assert len(INSPECT_MODULE_IMPORTS) == 27
    root = Path(__file__).parents[1]
    assert "outbox_inspect" not in (root / "pyproject.toml").read_text(encoding="utf-8")
    package = root / "src/setlister"
    module = package / "tracking/outbox_inspect.py"
    source = module.read_text(encoding="utf-8")
    assert "immutable" not in source and "nolock" not in source
    tree = ast.parse(source)
    names = {node.id for node in ast.walk(tree) if isinstance(node, ast.Name)}
    names.update(node.attr for node in ast.walk(tree) if isinstance(node, ast.Attribute))
    assert names.isdisjoint(
        {
            "make_outbox_engine",
            "ensure_outbox_schema",
            "TrackingOutbox",
            "resolve_outbox_path",
            "OUTBOX_METADATA",
        }
    )
    register = package / "pipeline/backfill_register.py"
    planned: list[tuple[str, tuple[str, ...]]] = [
        ("setlister.tracking.outbox_inspect", ("OutboxUnavailableError", "open_outbox_read_only")),
    ]
    seen: list[tuple[str, tuple[str, ...]]] = []
    for file in package.rglob("*.py"):
        if file == module:
            continue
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
