import ast
import os
import time
from contextlib import closing
from pathlib import Path

import pytest
from outbox_requeue_fixtures import (
    REQUEUE_MODULE_IMPORTS,
    RESOLVED_KEY,
    delete_mode_outbox,
    fingerprint,
    hold_exclusive,
    requeue_module_imports,
    requeue_outbox,
)

from setlister.tracking import outbox_requeue as rq
from setlister.tracking.outbox_requeue import RequeueRefusal, RequeueRefused

pytestmark = pytest.mark.integration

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
def test_usage_errors_touch_nothing(argv: list[str], tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(tmp_path)

    def fail(path: Path) -> None:
        pytest.fail(f"unexpected access: {path}")

    monkeypatch.setattr(rq, "check_outbox_path", fail)
    monkeypatch.setattr(rq, "open_outbox_read_write", fail)
    with pytest.raises(RequeueRefused) as exc:
        rq.parse_requeue_args(argv)
    assert exc.value.reason is RequeueRefusal.USAGE
    assert not list(tmp_path.iterdir())


def test_read_write_uri_escapes_the_path() -> None:
    assert (
        rq.outbox_read_write_uri(Path("/tmp/a b#c&d%e 한.db"))
        == "file:/tmp/a%20b%23c%26d%25e%20%ED%95%9C.db?mode=rw"
    )
    assert rq.outbox_read_write_uri(Path("C:/x y/o.db")) == "file:/C:/x%20y/o.db?mode=rw"


def test_unavailable_outboxes_are_not_created(tmp_path: Path) -> None:
    missing = tmp_path / "absent"
    bad = tmp_path / "bad"
    bad.write_bytes(b"not a database" * 10)
    before = fingerprint(bad)
    for path in (missing, tmp_path, bad, tmp_path / "nul\0"):
        with pytest.raises(RequeueRefused) as exc:
            rq.open_outbox_read_write(rq.check_outbox_path(path))
        assert exc.value.reason is RequeueRefusal.OUTBOX_UNAVAILABLE
    with pytest.raises(RequeueRefused) as exc:
        rq.open_outbox_read_write(missing)
    assert exc.value.reason is RequeueRefusal.OUTBOX_UNAVAILABLE
    assert fingerprint(bad) == before


@pytest.mark.parametrize("kind", ["hard", "symbolic", "simulated"])
def test_aliased_outboxes_are_refused(tmp_path: Path, kind: str, monkeypatch: pytest.MonkeyPatch) -> None:
    path = requeue_outbox(tmp_path)
    alias = tmp_path / "alias"
    if kind == "hard":
        os.link(path, alias)
    elif kind == "symbolic":
        try:
            os.symlink(path, alias)
        except OSError:
            pytest.skip("symlinks unavailable")
    else:
        monkeypatch.setattr(Path, "is_symlink", lambda self: True)
    before = fingerprint(path)
    with pytest.raises(RequeueRefused) as exc:
        rq.check_outbox_path(alias if kind == "symbolic" else path)
    assert exc.value.reason is RequeueRefusal.PATH_REFUSED
    assert fingerprint(path) == before


@pytest.mark.parametrize("delete_mode", [False, True])
def test_open_keeps_the_file_and_its_journal_mode(tmp_path: Path, delete_mode: bool) -> None:
    path = delete_mode_outbox(tmp_path) if delete_mode else requeue_outbox(tmp_path)
    args = rq.parse_requeue_args(["--outbox", str(path), *KEY, *CONFIRM])
    assert args.outbox == path and args.analysis_key == RESOLVED_KEY
    before = fingerprint(path)
    with closing(rq.open_outbox_read_write(rq.check_outbox_path(args.outbox))) as db:
        assert db.isolation_level is None
        assert db.execute("PRAGMA synchronous").fetchone() == (2,)
        assert db.execute("PRAGMA busy_timeout").fetchone() == (2000,)
        assert db.execute(
            "SELECT state,stop_reason,identity FROM tracking_outbox_runs WHERE analysis_key=?",
            (args.analysis_key,),
        ).fetchone() == ("stopped", "permanent", "resolved")
    assert fingerprint(path)[path.name][2] == before[path.name][2]
    assert path.read_bytes()[18:20] == (bytes([1, 1]) if delete_mode else bytes([2, 2]))


def test_locked_outbox_open_is_bounded(tmp_path: Path) -> None:
    path = delete_mode_outbox(tmp_path)
    before = fingerprint(path)
    with hold_exclusive(path, release_after=10.0):
        start = time.monotonic()
        with pytest.raises(RequeueRefused) as exc:
            rq.open_outbox_read_write(path)
        assert time.monotonic() - start < 2 * rq.REQUEUE_BUSY_TIMEOUT_SECONDS + 2.0
        assert exc.value.reason is RequeueRefusal.OUTBOX_UNAVAILABLE
    assert fingerprint(path) == before


def test_module_imports_and_dependency_direction() -> None:
    assert requeue_module_imports() == REQUEUE_MODULE_IMPORTS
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
