import ast
import json
import sys
from contextlib import closing
from io import StringIO
from pathlib import Path

import pytest
from outbox_requeue_fixtures import (
    PATH_TOKEN,
    REQUEUE_MODULE_IMPORTS,
    RESOLVED_KEY,
    SECRET,
    block_network,
    fingerprint,
    requeue_module_imports,
    requeue_outbox,
)

from setlister.tracking import outbox_requeue as rq
from setlister.tracking.outbox_requeue import RequeueRefusal, RequeueRefused

pytestmark = pytest.mark.integration


@pytest.fixture(autouse=True)
def _offline(monkeypatch: pytest.MonkeyPatch) -> None:
    block_network(monkeypatch)


def _args(path: Path) -> list[str]:
    return ["--outbox", str(path), "--key", RESOLVED_KEY, "--confirm"]


def _run(path: Path, code: int, capsys: pytest.CaptureFixture[str]) -> str:
    output = StringIO()
    assert rq.main(_args(path), stdout=output, clock_ms=lambda: 9000) == code
    assert capsys.readouterr() == ("", "")
    text = output.getvalue()
    for private in (str(path.parent), path.name, SECRET, PATH_TOKEN):
        assert private not in text
    return text


def test_cli_requeues_and_reports_without_paths(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    path = requeue_outbox(tmp_path)
    with closing(rq.open_outbox_read_write(path)) as db:
        guard, _ = rq.read_requeue_guard(db, RESOLVED_KEY)
    name = rq.backup_name(RESOLVED_KEY, 9000)
    text = _run(path, 0, capsys)
    assert text.encode("ascii") == rq.render_requeued(guard, now_ms=9000, backup=name)
    assert json.loads(text) == {
        "report_schema": "1",
        "status": "requeued",
        "analysis_key": RESOLVED_KEY,
        "previous": guard.model_dump(mode="json", exclude={"analysis_key"}),
        "requeued_at_ms": 9000,
        "backup_name": name,
    }
    assert (tmp_path / name).is_file()
    twin = tmp_path / "twin"
    twin.mkdir()
    assert _run(requeue_outbox(twin), 0, capsys) == text


def test_second_run_is_refused_without_a_new_backup(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    path = requeue_outbox(tmp_path)
    _run(path, 0, capsys)
    backup = tmp_path / rq.backup_name(RESOLVED_KEY, 9000)
    before = fingerprint(backup)[backup.name]
    assert json.loads(_run(path, 10, capsys)) == {
        "report_schema": "1",
        "status": "refused",
        "reason": "not_stopped",
        "mutated": False,
        "backup_name": None,
    }
    assert list(tmp_path.glob("tracking-outbox-requeue-*")) == [backup]
    assert fingerprint(backup)[backup.name] == before


@pytest.mark.parametrize(
    ("reason", "code"),
    [
        ("invalid_stored_data", 4),
        ("unsupported_schema", 5),
        ("outbox_unavailable", 6),
        ("outbox_busy", 7),
        ("path_refused", 8),
        ("not_found", 9),
        ("not_stopped", 10),
        ("reason_not_allowed", 11),
        ("identity_unconfirmed", 12),
        ("spool_present", 13),
        ("backup_failed", 14),
        ("stale_state", 15),
        ("usage", 64),
    ],
)
def test_refusals_map_to_exit_codes(
    reason: str,
    code: int,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    name = rq.backup_name(RESOLVED_KEY, 9000) if code in (7, 15) else None

    def refuse(outbox: Path, analysis_key: str, *, now_ms: int) -> None:
        raise RequeueRefused(RequeueRefusal(reason), backup_name=name)

    monkeypatch.setattr(rq, "requeue_one", refuse)
    assert json.loads(_run(tmp_path / PATH_TOKEN, code, capsys)) == {
        "report_schema": "1",
        "status": "refused",
        "reason": reason,
        "mutated": False,
        "backup_name": name,
    }


def test_cli_ignores_the_tracking_environment(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    path = requeue_outbox(tmp_path)
    other_dir = tmp_path / "other"
    other_dir.mkdir()
    other = requeue_outbox(other_dir)
    before = fingerprint(other)
    work = tmp_path / "work"
    work.mkdir()
    monkeypatch.chdir(work)
    monkeypatch.setenv("SETLISTER_TRACKING_OUTBOX_PATH", str(other))
    monkeypatch.setenv("SETLISTER_TRACKING_SALT", SECRET)
    assert json.loads(_run(path, 0, capsys))["status"] == "requeued"
    assert fingerprint(other) == before
    assert not list(work.iterdir())


def test_defaults_use_process_argv_stdout_and_clock(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(sys, "argv", ["requeue", *_args(requeue_outbox(tmp_path))])
    assert rq.main() == 0
    captured = capsys.readouterr()
    assert captured.err == ""
    report = json.loads(captured.out)
    assert report["status"] == "requeued"
    assert type(report["requeued_at_ms"]) is int


OUTBOX = ["--outbox", "Box.db"]
KEY = ["--key", RESOLVED_KEY]
CONFIRM = ["--confirm"]
VALID = OUTBOX + KEY + CONFIRM


@pytest.mark.parametrize(
    "argv",
    [
        [],
        OUTBOX + KEY,
        KEY + CONFIRM,
        OUTBOX + CONFIRM,
        VALID + CONFIRM,
        VALID + OUTBOX,
        VALID + ["--outbox", "box.db"],
        VALID + ["--outbox", "other.db"],
        VALID + KEY,
        *[OUTBOX + ["--key", key] + CONFIRM for key in ("A" * 32, "0" * 31, "0" * 32 + "\n")],
        *[["--outbox", name] + KEY + CONFIRM for name in ("", "sqlite:///x", "file:x", "http://x/y")],
        ["--help"],
        ["--out", "Box.db"] + KEY + CONFIRM,
        VALID + ["--delete"],
        VALID + ["--finalize"],
        VALID + ["--all"],
    ],
)
def test_cli_usage_errors_touch_nothing(
    capsys: pytest.CaptureFixture[str], argv: list[str], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.chdir(tmp_path)

    def fail(path: Path) -> None:
        pytest.fail(f"unexpected access: {path}")

    monkeypatch.setattr(rq, "check_outbox_path", fail)
    monkeypatch.setattr(rq, "open_outbox_read_write", fail)

    def fail_clock() -> int:
        pytest.fail("clock called before validation")

    assert rq.main(argv, clock_ms=fail_clock) == 64
    captured = capsys.readouterr()
    assert captured.err == ""
    assert json.loads(captured.out)["reason"] == "usage"
    assert not list(tmp_path.iterdir())


def test_cli_module_imports_and_dependency_direction() -> None:
    assert requeue_module_imports() == REQUEUE_MODULE_IMPORTS
    assert len(REQUEUE_MODULE_IMPORTS) == 24
    root = Path(__file__).parents[1]
    source = (root / "src/setlister/tracking/outbox_requeue.py").read_text(encoding="utf-8")
    tree = ast.parse(source)
    names = {node.id for node in ast.walk(tree) if isinstance(node, ast.Name)}
    names.update(node.attr for node in ast.walk(tree) if isinstance(node, ast.Attribute))
    forbidden = {
        "make_outbox_engine",
        "ensure_outbox_schema",
        "TrackingOutbox",
        "resolve_outbox_path",
        "OUTBOX_METADATA",
        "threading",
        "subprocess",
        "immutable",
        "nolock",
        "journal_mode=WAL",
        "VACUUM",
        "DELETE FROM",
    }
    assert names.isdisjoint(forbidden)
    assert all(name not in source for name in forbidden)
    blocked = {"outbox_inspect", "outbox_requeue"}
    register = root / "src/setlister/pipeline/backfill_register.py"
    planned: list[tuple[str, tuple[str, ...]]] = [
        ("setlister.tracking.outbox_inspect", ("OutboxUnavailableError", "open_outbox_read_only")),
        ("setlister.tracking.outbox_requeue", ("BACKFILL_OUTBOX_FILENAME", "RequeueRefused", "requeue_one")),
    ]
    seen: list[tuple[str, tuple[str, ...]]] = []
    for file in (root / "src").rglob("*.py"):
        for node in ast.walk(ast.parse(file.read_text(encoding="utf-8"))):
            if isinstance(node, ast.ImportFrom) and file == register and node.level == 0:
                entry = (node.module or "", tuple(sorted(alias.name for alias in node.names)))
                if entry in planned and all(alias.asname is None for alias in node.names):
                    seen.append(entry)
                    continue
            if isinstance(node, ast.ImportFrom):
                assert blocked.isdisjoint((node.module or "").split(".")), file
            if isinstance(node, (ast.Import, ast.ImportFrom)):
                assert all(blocked.isdisjoint(alias.name.split(".")) for alias in node.names), file
    assert sorted(seen) == planned
    assert "outbox_requeue" not in (root / "pyproject.toml").read_text(encoding="utf-8")
