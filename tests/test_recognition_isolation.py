from __future__ import annotations

import json
import multiprocessing as mp
import os
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from contextlib import suppress
from multiprocessing.connection import Connection
from multiprocessing.process import BaseProcess
from pathlib import Path
from threading import Event, Thread
from types import SimpleNamespace
from typing import cast
from unittest.mock import Mock

import pytest
from pydantic import ValidationError

from setlister.catalog.models import Song
from setlister.recognition import isolation as iso
from setlister.recognition.candidates import RankedSong
from setlister.recognition.runtime import RecognitionTimeout

pytestmark = pytest.mark.unit
PATH = Path("sample")
SONGS = [RankedSong(song=Song(song_id="1", title="test", artist="a"), score=0.75)]
READY = b'{"kind":"ready","model":"fake"}'
REQUEST = b'{"kind":"rank","audio":"sample","start":2}'
STOP = b'{"kind":"stop"}'


def test_limits_defaults_and_bounds() -> None:
    limits = iso.IsolationLimits()
    assert limits.model_dump() == dict(
        load_timeout_seconds=120,
        inference_timeout_seconds=20,
        shutdown_grace_seconds=5,
        max_message_bytes=65536,
    )
    for field, upper in zip(type(limits).model_fields, (900, 300, 30, 1048576), strict=True):
        for bad in (0, -1, upper + 1):
            with pytest.raises(ValidationError):
                iso.IsolationLimits.model_validate({field: bad})
    with pytest.raises(ValidationError):
        iso.IsolationLimits.model_validate({"unknown": 1})
    with pytest.raises(ValidationError):
        limits.load_timeout_seconds = 1


class Fake:
    model = "fake"
    exitcode: int | None = None

    def __init__(self, mode: str = "ok") -> None:
        self.mode = mode
        self.release = Event()
        self.entered = Event()
        self.active = self.maximum = self.starts = self.closes = 0
        self.thread = Thread(target=self.run)
        self.conn: Connection
        self.original: Connection
        self.steps: list[str] = []
        self.waits: list[float | None] = []

    def load(self, bundle: Path) -> Fake:
        assert bundle == PATH
        if self.mode == "load":
            raise ValueError("C:/secret")
        if self.mode == "slow":
            self.entered.set()
            self.release.wait(2)
        return self

    def rank(self, audio: Path, start: float) -> list[RankedSong]:
        assert (audio, start) == (PATH, 2)
        if self.mode == "raise":
            self.mode = "ok"
            raise RuntimeError("secret")
        if self.mode == "block":
            self.entered.set()
            self.release.wait(2)
        if self.mode == "count":
            self.active += 1
            self.maximum = max(self.maximum, self.active)
            time.sleep(0.02)
            self.active -= 1
        return SONGS * (100 if self.mode == "large" else 1)

    def start(self, conn: Connection, load: iso.RankerLoader, bundle: Path, size: int) -> Fake:
        self.starts += 1
        self.original = conn
        if self.mode == "spawn":
            raise OSError("secret")
        if sys.platform == "win32":
            from multiprocessing.reduction import duplicate

            handle = duplicate(conn.fileno())
        else:
            handle = os.dup(conn.fileno())
        self.conn = type(conn)(handle)
        self.args = (self.conn, load, bundle, size)
        self.thread.start()
        return self

    def run(self) -> None:
        with self.conn, suppress(OSError):
            if self.mode == "dead":
                return
            if self.mode == "early":
                self.conn.send_bytes(b'{"kind":"ranked","songs":[]}')
                return
            replies = {
                "bad": b"!",
                "repeat": READY,
                "raw": b"x" * 1025,
                "leak": b'{"kind":"failed","error":"C:/secret"}',
            }
            if self.mode in (*replies, "die", "stop", "terminate", "stuck", "kill"):
                self.conn.send_bytes(READY)
                if self.conn.poll(1):
                    self.received = self.conn.recv_bytes(1024)
                    if self.mode in replies:
                        self.conn.send_bytes(replies[self.mode])
                return
            iso.child_main(*self.args, parent=lambda: None)

    def is_alive(self) -> bool:
        if self.mode in ("terminate", "kill", "stuck"):
            return self.mode not in self.steps
        return self.thread.is_alive()

    def join(self, timeout: float | None = None) -> None:
        self.waits.append(timeout)
        self.thread.join(timeout=timeout)

    def terminate(self) -> None:
        self.steps.append("terminate")
        if self.mode in ("slow", "block", "count", "ok"):
            self.conn.close()
        self.release.set()

    def kill(self) -> None:
        self.steps.append("kill")
        self.release.set()
        self.conn.close()

    def close(self) -> None:
        self.closes += 1


@pytest.fixture
def worker(request: pytest.FixtureRequest) -> tuple[Fake, iso.IsolatedSongRanker]:
    fake = Fake(getattr(request, "param", "ok"))
    limits = iso.IsolationLimits(
        load_timeout_seconds=0.1 if fake.mode == "slow" else 0.5,
        inference_timeout_seconds=0.1 if fake.mode == "block" else 0.5,
        shutdown_grace_seconds=0.1,
        max_message_bytes=1024,
    )
    ranker = iso.IsolatedSongRanker(fake.load, limits, start_child=fake.start)

    def finish() -> None:
        fake.release.set()
        ranker.close()
        if fake.thread.ident is not None:
            fake.thread.join(timeout=1)
            assert not fake.thread.is_alive() and fake.conn.closed
        if fake.starts:
            assert fake.original.closed

    request.addfinalizer(finish)
    return fake, ranker


type Worker = tuple[Fake, iso.IsolatedSongRanker]


def test_spawn_child_uses_spawn_context(monkeypatch: pytest.MonkeyPatch) -> None:
    ctx = Mock()
    monkeypatch.setattr(mp, "get_context", ctx)
    conn = Mock()
    load = Fake().load
    process = iso.spawn_child(conn, load, PATH, 1024)
    ctx.assert_called_once_with("spawn")
    ctx.return_value.Process.assert_called_once_with(
        target=iso.child_main, args=(conn, load, PATH, 1024), name="song-recognition-worker", daemon=True
    )

    ctx.return_value.Process.return_value.start.assert_called_once_with()
    assert process is ctx.return_value.Process.return_value


@pytest.mark.parametrize("platform", ["linux", "win32"])
def test_start_returns_ready_ranker_and_round_trips(
    worker: Worker, monkeypatch: pytest.MonkeyPatch, platform: str
) -> None:
    # Keep the real OS pipe and handle duplication while exercising both type paths.
    monkeypatch.setattr(iso, "sys", SimpleNamespace(platform=platform))
    fake, r = worker
    with pytest.raises(iso.IsolatedRankerError):
        _ = r.model
    with pytest.raises(iso.IsolatedRankerError, match="closed"):
        r.rank(PATH, 2)
    assert r.start(PATH) is r and fake.original.closed and r.alive
    assert r.model == "fake" and r.rank(PATH, 2) == SONGS


@pytest.mark.parametrize(
    "worker,error",
    [
        ("load", "ValueError"),
        ("slow", ""),
        ("spawn", "OSError"),
        ("dead", "child_lost"),
        ("early", "invalid_message"),
    ],
    indirect=["worker"],
)
def test_start_failures_clean_up(worker: Worker, error: str, caplog: pytest.LogCaptureFixture) -> None:
    fake, r = worker
    with pytest.raises(iso.IsolatedRankerError if error else RecognitionTimeout) as ex:
        r.start(PATH)
    assert str(ex.value) == error
    assert not r.alive and not fake.is_alive() and fake.closes <= 1 and fake.original.closed
    assert len(caplog.records) == 1 and "secret" not in caplog.text
    with pytest.raises(iso.IsolatedRankerError, match="already_started"):
        r.start(PATH)
    assert fake.starts == 1


@pytest.mark.parametrize(
    "worker,error",
    [
        ("raise", "RuntimeError"),
        ("block", ""),
        ("die", "child_lost"),
        ("raw", "child_lost"),
        ("repeat", "invalid_message"),
        ("bad", "invalid_message"),
        ("leak", "invalid_message"),
        ("large", "reply_too_large"),
    ],
    indirect=["worker"],
)
def test_rank_failures(worker: Worker, error: str, caplog: pytest.LogCaptureFixture) -> None:
    fake, r = worker
    r.start(PATH)
    with pytest.raises(iso.IsolatedRankerError if error else RecognitionTimeout) as ex:
        r.rank(PATH, 2)
    assert str(ex.value) == error and "secret" not in caplog.text
    if fake.mode in ("ok", "large"):
        assert r.alive
        fake.mode = "ok"
        assert r.rank(PATH, 2) == SONGS
        r.close()
    assert not r.alive
    with pytest.raises(iso.IsolatedRankerError, match="closed"):
        r.rank(PATH, 2)


def test_one_request_in_flight(worker: Worker) -> None:
    fake, r = worker
    fake.mode = "count"
    r.start(PATH)
    with ThreadPoolExecutor(4) as pool:
        results = [pool.submit(r.rank, PATH, 2) for _ in range(4)]
        assert all(f.result(timeout=1) == SONGS for f in results)
    assert fake.maximum == 1
    assert r._call_lock.acquire(timeout=0)
    try:
        with pytest.raises(RecognitionTimeout):
            r.rank(PATH, 2)
    finally:
        r._release()
    assert r._conn.closed


@pytest.mark.parametrize(
    "worker,steps",
    [
        ("stop", []),
        ("terminate", ["terminate"]),
        ("kill", ["terminate", "kill"]),
        ("stuck", ["terminate", "kill"]),
    ],
    indirect=["worker"],
)
def test_close_escalates_with_bounded_waits(
    worker: Worker, steps: list[str], caplog: pytest.LogCaptureFixture
) -> None:
    fake, r = worker
    iso.IsolatedSongRanker(fake.load, start_child=fake.start).close()
    assert not fake.starts
    r.start(PATH)
    with ThreadPoolExecutor(8) as pool:
        calls = [pool.submit(r.close) for _ in range(8)]
        for call in calls:
            call.result(timeout=1)
    assert json.loads(fake.received) == {"kind": "stop"}
    assert fake.steps == steps and fake.waits == [0.1] * (len(steps) + 1)
    assert fake.closes == int(fake.mode != "stuck")
    assert caplog.text.count("did not exit") == int(fake.mode == "stuck")


def test_close_during_inference_returns_promptly(worker: Worker) -> None:
    fake, _ = worker
    fake.mode = "block"
    r = iso.IsolatedSongRanker(
        fake.load,
        iso.IsolationLimits(inference_timeout_seconds=5, shutdown_grace_seconds=0.1),
        start_child=fake.start,
    ).start(PATH)
    with ThreadPoolExecutor(1) as pool:
        pending = pool.submit(r.rank, PATH, 2)
        try:
            assert fake.entered.wait(0.5)
        finally:
            r.close()
        with pytest.raises(iso.IsolatedRankerError, match="child_lost"):
            pending.result(timeout=1)
    assert fake.steps == ["terminate"] and fake.waits == [0.1] and r._conn.closed


@pytest.mark.parametrize("end", [STOP, None, b"x" * 1025, b"bad", b"load", b"send"])
def test_child_main_protocol(end: bytes | None, monkeypatch: pytest.MonkeyPatch) -> None:
    a, b = mp.Pipe()
    watch = Mock()
    monkeypatch.setattr(iso, "watch_parent", watch)
    parent = cast(BaseProcess, SimpleNamespace(sentinel=12))
    fake = Fake("load" if end == b"load" else "ok")
    if end == b"send":
        monkeypatch.setattr(b, "send_bytes", Mock(side_effect=OSError))
    thread = Thread(target=iso.child_main, args=(b, fake.load, PATH, 1024), kwargs={"parent": lambda: parent})
    thread.start()
    try:
        if end == b"load":
            assert a.poll(0.5) and json.loads(a.recv_bytes(1024)) == {"kind": "failed", "error": "ValueError"}
        elif end != b"send":
            assert a.poll(0.5) and json.loads(a.recv_bytes(1024)) == json.loads(READY)
            for _ in range(2):
                a.send_bytes(REQUEST)
                assert a.poll(0.5) and json.loads(a.recv_bytes(1024)) == {
                    "kind": "ranked",
                    "songs": [SONGS[0].model_dump()],
                }
            if end:
                a.send_bytes(end)
                thread.join(timeout=1)
                assert not thread.is_alive()
    finally:
        a.close()
        thread.join(timeout=1)
    assert b.closed and not thread.is_alive()
    watch.assert_called_once_with(12, os._exit)


def test_watch_parent_exits_when_parent_ends() -> None:
    a, b = mp.Pipe()
    exit_process = Mock()
    with a:
        thread = iso.watch_parent(cast(Connection, a), exit_process)
        b.close()
        thread.join(timeout=1)
        assert not thread.is_alive() and thread.daemon and thread.name == "song-recognition-parent-watch"
        exit_process.assert_called_once_with(70)


@pytest.mark.parametrize("worker", ["slow"], indirect=True)
def test_close_before_or_during_start(worker: Worker) -> None:
    fake, r = worker
    r.close()
    with pytest.raises(iso.IsolatedRankerError, match="closed"):
        r.start(PATH)

    def cancel(conn: Connection, load: iso.RankerLoader, bundle: Path, size: int) -> Fake:
        child = fake.start(conn, load, bundle, size)
        # Cancel during load, before the thread can block in recv_bytes on POSIX.
        assert fake.entered.wait(1)
        pending.close()
        return child

    pending = iso.IsolatedSongRanker(fake.load, start_child=cancel)
    with pytest.raises(iso.IsolatedRankerError, match="closed"):
        pending.start(PATH)
    assert fake.steps == ["terminate"]
    assert pending._conn.closed and fake.closes == 1


def test_closed_while_acquiring(worker: Worker, monkeypatch: pytest.MonkeyPatch) -> None:
    _, r = worker
    r.start(PATH)
    lock = r._call_lock

    def acquire(timeout: float) -> bool:
        acquired = lock.acquire(timeout=timeout)
        if timeout:
            r.close()
        return acquired

    monkeypatch.setattr(r, "_call_lock", SimpleNamespace(acquire=acquire, release=lock.release))
    with pytest.raises(iso.IsolatedRankerError, match="closed"):
        r.rank(PATH, 2)
    assert r._conn.closed


@pytest.mark.parametrize("fault", ["size", "send_bytes", "poll"])
def test_request_failure(worker: Worker, monkeypatch: pytest.MonkeyPatch, fault: str) -> None:
    _, r = worker
    r.start(PATH)
    if fault != "size":
        monkeypatch.setattr(r._conn, fault, Mock(side_effect=OSError("secret")))
    with pytest.raises(iso.IsolatedRankerError, match="invalid_message" if fault == "size" else "child_lost"):
        r.rank(Path("x" * 1024) if fault == "size" else PATH, 2)
    assert r._conn.closed and not r.alive
