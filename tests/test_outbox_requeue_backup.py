import os
import shutil
import sqlite3
import time
from collections.abc import Callable, Iterator
from contextlib import closing, contextmanager
from functools import partial
from pathlib import Path

import pytest
from outbox_requeue_fixtures import (
    RESOLVED_KEY,
    SECRET,
    delete_mode_outbox,
    fingerprint,
    hold_exclusive,
    requeue_outbox,
)

from setlister.tracking.outbox_requeue import (
    RequeueRefusal,
    RequeueRefused,
    RowGuard,
    TableCounts,
    backup_name,
    read_requeue_guard,
    stop_on_busy,
    write_verified_backup,
)

pytestmark = pytest.mark.integration

FINAL = "tracking-outbox-requeue-" + "a" * 32 + "-9000.sqlite3"
PARTIAL = FINAL + ".partial"


def snapshot(path: Path) -> tuple[RowGuard, TableCounts]:
    with closing(sqlite3.connect(path)) as db:
        return read_requeue_guard(db, RESOLVED_KEY)


@contextmanager
def wal_commit(path: Path) -> Iterator[None]:
    with closing(sqlite3.connect(path)) as writer:
        writer.execute("PRAGMA wal_autocheckpoint=0")
        writer.execute(
            "UPDATE tracking_outbox_runs SET updated_ms=8000 WHERE analysis_key=?", (RESOLVED_KEY,)
        )
        writer.commit()
        assert Path(f"{path}-wal").stat().st_size > 0
        writer.execute("BEGIN IMMEDIATE")
        yield


def test_backup_includes_wal_commits_and_is_one_file(tmp_path: Path) -> None:
    path = requeue_outbox(tmp_path)
    with wal_commit(path):
        expected = snapshot(path)
        assert expected[0].updated_ms == 8000
        assert write_verified_backup(path, *expected, now_ms=9000) == FINAL
        assert list(tmp_path.glob(FINAL + "*")) == [tmp_path / FINAL]
        with closing(sqlite3.connect(tmp_path / FINAL)) as db:
            assert db.execute("PRAGMA integrity_check").fetchall() == [("ok",)]
            assert db.execute("PRAGMA journal_mode").fetchone() == ("delete",)
            assert read_requeue_guard(db, RESOLVED_KEY) == expected


def test_file_copy_counterexample_misses_wal(tmp_path: Path) -> None:
    path = requeue_outbox(tmp_path)
    old = snapshot(path)
    with wal_commit(path):
        assert snapshot(path) != old
        assert snapshot(shutil.copyfile(path, tmp_path / "copy.db")) == old


@pytest.mark.parametrize("name", [FINAL, PARTIAL])
@pytest.mark.parametrize("suffix", ["", "-journal", "-wal", "-shm"])
def test_existing_names_are_never_overwritten(tmp_path: Path, name: str, suffix: str) -> None:
    path = delete_mode_outbox(tmp_path)
    expected = snapshot(path)
    stale = tmp_path / (name + suffix)
    stale.write_bytes(b"stale")
    before = fingerprint(path)
    with pytest.raises(RequeueRefused) as error:
        write_verified_backup(path, *expected, now_ms=9000)
    assert error.value.reason is RequeueRefusal.BACKUP_FAILED
    assert error.value.backup_name is None
    assert stale.read_bytes() == b"stale"
    assert fingerprint(path) == before


@contextmanager
def failed_backup(path: Path) -> Iterator[None]:
    before = fingerprint(path)[path.name]
    with pytest.raises(RequeueRefused) as error:
        yield
    assert error.value.reason is RequeueRefusal.BACKUP_FAILED
    assert error.value.backup_name == PARTIAL
    assert (path.parent / PARTIAL).exists()
    assert not (path.parent / FINAL).exists()
    assert fingerprint(path)[path.name] == before


def test_backup_errors_keep_the_outbox(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    path = delete_mode_outbox(tmp_path)
    expected = snapshot(path)

    class BrokenSource(sqlite3.Connection):
        def backup(self, target: sqlite3.Connection, *, progress: Callable[[int, int, int], None]) -> None:
            assert progress is stop_on_busy
            raise sqlite3.OperationalError("backup failed")

    monkeypatch.setattr(sqlite3, "connect", partial(sqlite3.connect, factory=BrokenSource))
    with failed_backup(path):
        write_verified_backup(path, *expected, now_ms=9000)


@pytest.mark.parametrize("fault", ["truncate", "counts", "integrity", "mode", "switch", "schema"])
def test_incomplete_backups_fail_verification(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, fault: str
) -> None:
    path = delete_mode_outbox(tmp_path)
    guard, counts = snapshot(path)
    if fault == "counts":
        counts = counts.model_copy(update={"runs": counts.runs + 1})

    class FaultyConnection(sqlite3.Connection):
        def execute(self, sql: str, parameters: tuple[str, ...] = ()) -> sqlite3.Cursor:
            if (fault, sql) in {
                ("switch", "PRAGMA journal_mode=DELETE"),
                ("mode", "PRAGMA journal_mode"),
                ("integrity", "PRAGMA integrity_check"),
                ("schema", "PRAGMA user_version"),
            }:
                return super().execute("SELECT 0")
            return super().execute(sql, parameters)

    connect = sqlite3.connect

    def inject(database: str, *, uri: bool, timeout: float = 5.0) -> sqlite3.Connection:
        if fault == "truncate" and database.endswith(".partial?mode=ro"):
            file = tmp_path / PARTIAL
            data = file.read_bytes()
            assert data
            file.write_bytes(data[: len(data) // 2])
        return connect(database, uri=uri, timeout=timeout, factory=FaultyConnection)

    monkeypatch.setattr(sqlite3, "connect", inject)
    with failed_backup(path):
        write_verified_backup(path, guard, counts, now_ms=9000)


def test_link_failure_leaves_no_final_name(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    path = delete_mode_outbox(tmp_path)

    def fail_link(final: Path, target: Path) -> None:
        raise OSError("hard links unavailable")

    monkeypatch.setattr(Path, "hardlink_to", fail_link)
    with failed_backup(path):
        write_verified_backup(path, *snapshot(path), now_ms=9000)


def test_backup_name_carries_no_path() -> None:
    name = backup_name(RESOLVED_KEY, 9000)
    assert name == FINAL == Path(name).name
    assert SECRET not in name


@pytest.mark.parametrize("suffix", ["-wal", "-journal"])
def test_stale_sidecars_are_removed_by_sqlite_counterexample(tmp_path: Path, suffix: str) -> None:
    path = requeue_outbox(tmp_path)
    target = tmp_path / PARTIAL
    target.touch()
    stale = tmp_path / (PARTIAL + suffix)
    stale.write_bytes(b"stale")
    with (
        closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as src,
        closing(sqlite3.connect(target)) as dst,
    ):
        src.backup(dst, progress=stop_on_busy)
        dst.execute("PRAGMA journal_mode=DELETE")
    assert not stale.exists()


def test_locked_source_fails_closed_in_bounded_time(tmp_path: Path) -> None:
    path = delete_mode_outbox(tmp_path)
    expected = snapshot(path)
    with failed_backup(path), hold_exclusive(path, release_after=10.0):
        start = time.monotonic()
        try:
            write_verified_backup(path, *expected, now_ms=9000)
        finally:
            assert time.monotonic() - start < 6.0


def test_stop_on_busy_statuses() -> None:
    for status in (sqlite3.SQLITE_BUSY, sqlite3.SQLITE_LOCKED):
        with pytest.raises(sqlite3.OperationalError, match="backup source is busy"):
            stop_on_busy(status, 1, 2)
    assert stop_on_busy(sqlite3.SQLITE_DONE, 0, 2) is None
    assert stop_on_busy(sqlite3.SQLITE_OK, 1, 2) is None


@pytest.mark.skipif(os.name == "nt", reason="POSIX permissions")
def test_backup_is_owner_only_on_posix(tmp_path: Path) -> None:
    path = requeue_outbox(tmp_path)
    name = write_verified_backup(path, *snapshot(path), now_ms=9000)
    assert (tmp_path / name).stat().st_mode & 0o077 == 0


def test_partial_created_after_preflight_is_preserved(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = delete_mode_outbox(tmp_path)
    expected = snapshot(path)
    touch = Path.touch

    def race(target: Path, mode: int, exist_ok: bool) -> None:
        assert mode == 0o600 and not exist_ok
        target.write_bytes(b"stale")
        touch(target, mode=mode, exist_ok=exist_ok)

    monkeypatch.setattr(Path, "touch", race)
    with pytest.raises(RequeueRefused) as error:
        write_verified_backup(path, *expected, now_ms=9000)
    assert error.value.reason is RequeueRefusal.BACKUP_FAILED
    assert error.value.backup_name is None
    assert (tmp_path / PARTIAL).read_bytes() == b"stale"
    assert not (tmp_path / FINAL).exists()
