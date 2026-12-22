"""Integration tests for the tracking lifecycle."""

import logging
import shutil
import threading
import time
from datetime import UTC, datetime
from pathlib import Path
from unittest.mock import Mock

import httpx
import pytest
from pydantic import BaseModel
from sqlalchemy import Engine

from setlister.tracking import lifecycle
from setlister.tracking.keys import analysis_key
from setlister.tracking.lifecycle import TrackingLifecycleError, resolve_outbox_path
from setlister.tracking.outbox import Outcome, RowState, RunRecord, TrackingOutbox, make_outbox_engine
from setlister.tracking.rest import build_http_client
from setlister.tracking.sender import OutboxSender, PassResult

pytestmark = pytest.mark.integration

_OUTSIDE = "tracking outbox path must be outside the audio data root"


@pytest.mark.parametrize("environ", [{}, {"SETLISTER_TRACKING_OUTBOX_PATH": ""}])
def test_default_outbox_path_sits_beside_the_audio_root(tmp_path: Path, environ: dict[str, str]) -> None:
    root = tmp_path / "data" / "sources"
    root.parent.mkdir()
    expected = tmp_path / "data" / "tracking" / "outbox.db"
    explicit = tmp_path / "elsewhere" / "o.db"
    assert resolve_outbox_path({"SETLISTER_TRACKING_OUTBOX_PATH": str(explicit)}, data_root=root) == explicit
    assert not explicit.parent.exists()
    assert not expected.parent.exists()

    outbox = resolve_outbox_path(environ, data_root=root)
    assert outbox == expected
    assert outbox.is_absolute()
    assert outbox.parent.is_dir()
    assert resolve_outbox_path(environ, data_root=root) == outbox

    outbox.touch()
    source = root / "1"
    source.mkdir(parents=True)
    (source / "a.wav").touch()
    shutil.rmtree(source)
    assert outbox.is_file()


@pytest.mark.parametrize(
    ("location", "message"),
    [
        ("relative", "tracking outbox path must be absolute"),
        ("nested", _OUTSIDE),
        ("same", _OUTSIDE),
        ("normalized", _OUTSIDE),
        ("filesystem", _OUTSIDE),
        ("missing", "tracking outbox directory could not be created"),
    ],
)
def test_outbox_path_rejects_relative_or_audio_locations(tmp_path: Path, location: str, message: str) -> None:
    root = tmp_path / "data" / "sources"
    paths = {
        "relative": Path("outbox.db"),
        "nested": root / "x" / "o.db",
        "same": root,
        "normalized": root / ".." / "sources" / "o.db",
    }
    if location == "filesystem":
        root = Path(tmp_path.anchor)
    elif location == "missing":
        root = tmp_path / "missing" / "sources"
    environ = {"SETLISTER_TRACKING_OUTBOX_PATH": str(paths[location])} if location in paths else {}

    with pytest.raises(TrackingLifecycleError) as caught:
        resolve_outbox_path(environ, data_root=root)
    assert str(caught.value) == message
    assert str(tmp_path) not in str(caught.value)
    assert caught.value.__cause__ is None


def test_default_outbox_path_rejects_a_link_into_the_audio_root(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    data_root = tmp_path / "data" / "sources"
    data_root.mkdir(parents=True)
    default = tmp_path.resolve() / "data" / "tracking" / "outbox.db"
    original = Path.resolve
    called = False

    def fake(self: Path, strict: bool = False) -> Path:
        nonlocal called
        if self == default:
            called = True
            return original(data_root) / "captured" / "outbox.db"
        return original(self, strict=strict)

    monkeypatch.setattr(Path, "resolve", fake)
    with pytest.raises(TrackingLifecycleError) as caught:
        resolve_outbox_path({}, data_root=data_root)
    assert called
    assert str(caught.value) == _OUTSIDE
    assert str(tmp_path) not in str(caught.value)
    assert caught.value.__cause__ is None


_ENABLED = {"SETLISTER_TRACKING_URI": "http://mlflow:5000", "SETLISTER_TRACKING_SALT": "s" * 32}
_INTERVAL_ERROR = "tracking runtime intervals must be positive and finite"
_LIMIT_ERROR = "tracking drain limit must be a positive integer"


def _check_logs(caplog: pytest.LogCaptureFixture, tmp_path: Path, expected: list[tuple[int, str]]) -> None:
    assert [(r.levelno, r.getMessage()) for r in caplog.records if r.name == "setlister.tracking"] == expected
    for secret in (str(tmp_path), "mlflow:5000", "ftp://mlflow", "s" * 32, "short-secret"):
        assert secret not in caplog.text
    assert all(t.name != lifecycle.SENDER_THREAD_NAME for t in threading.enumerate())


@pytest.mark.parametrize(
    ("environ", "warning"),
    [
        ({}, None),
        ({"SETLISTER_TRACKING_URI": ""}, None),
        (
            _ENABLED | {"SETLISTER_TRACKING_URI": "ftp://mlflow"},
            "SETLISTER_TRACKING_URI must start with http:// or https://",
        ),
        (
            _ENABLED | {"SETLISTER_TRACKING_SALT": "short-secret"},
            "SETLISTER_TRACKING_SALT must be at least 32 UTF-8 bytes",
        ),
        (_ENABLED | {"SETLISTER_TRACKING_OUTBOX_PATH": "outbox.db"}, "tracking outbox path must be absolute"),
    ],
)
def test_disabled_or_invalid_tracking_creates_nothing(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    environ: dict[str, str],
    warning: str | None,
) -> None:
    root = tmp_path / "data" / "sources"
    root.mkdir(parents=True)
    forbidden = Mock(side_effect=pytest.fail)
    monkeypatch.setattr(lifecycle, "make_outbox_engine", forbidden)
    monkeypatch.setattr(lifecycle, "build_http_client", forbidden)
    assert lifecycle.open_tracking_runtime(environ, data_root=root) is None
    with pytest.raises(ValueError, match=f"^{_INTERVAL_ERROR}$"):
        lifecycle.open_tracking_runtime({}, data_root=root, interval_seconds=0)
    with pytest.raises(ValueError, match=f"^{_INTERVAL_ERROR}$"):
        lifecycle.open_tracking_runtime({}, data_root=root, join_seconds=float("nan"))
    for limit in (0, True):
        with pytest.raises(ValueError, match=f"^{_LIMIT_ERROR}$"):
            lifecycle.open_tracking_runtime({}, data_root=root, drain_limit=limit)
    forbidden.assert_not_called()
    assert not (root.parent / "tracking").exists()
    _check_logs(
        caplog, tmp_path, [] if warning is None else [(logging.WARNING, f"tracking disabled: {warning}")]
    )


class _RequestBody(BaseModel):
    filter: str = ""
    start_time: int = 0
    tags: list[dict[str, str]] = []
    key: str = ""
    value: str = ""


class LifecycleMlflow:
    def __init__(self, target: int = 1) -> None:
        self.counts: dict[str, int] = {}
        self.lock = threading.Lock()
        self.runs: dict[str, list[dict[str, str | int]]] = {}
        self.target = target
        self.finalized = 0
        self.completed = threading.Event()
        self.gate: threading.Event | None = None
        self.block_at = "runs/search"
        self.entered = threading.Event()

    def handler(self, request: httpx.Request) -> httpx.Response:
        path = request.url.path.split("/mlflow/")[1]
        with self.lock:
            self.counts[path] = self.counts.get(path, 0) + 1
            request_number = self.counts[path]
        if self.gate is not None and path == self.block_at:
            self.entered.set()
            assert self.gate.wait(10)
        if path == "experiments/get-by-name":
            experiment = {
                "experiment_id": "1",
                "name": request.url.params["experiment_name"],
                "lifecycle_stage": "active",
            }
            return httpx.Response(200, json={"experiment": experiment})
        body = _RequestBody.model_validate_json(request.content)
        with self.lock:
            if path == "runs/search":
                matches = self.runs.get(body.filter.split("'")[1], [])
                return httpx.Response(200, json={"runs": [{"info": info} for info in matches]})
            if path == "runs/create":
                key = next(t["value"] for t in body.tags if t["key"] == "tracksync.analysis_key")
                rid = f"r{request_number}"
                info: dict[str, str | int] = {
                    "run_id": rid,
                    "start_time": body.start_time,
                    "artifact_uri": f"mlflow-artifacts:/1/{rid}/artifacts",
                }
                self.runs.setdefault(key, []).append(info)
                return httpx.Response(200, json={"run": {"info": info}})
            if path == "runs/set-tag":
                assert (body.key, body.value) == ("tracksync.finalized", "true")
                self.finalized += 1
                if self.finalized == self.target:
                    self.completed.set()
            else:
                assert path in ("runs/log-batch", "runs/update")
            return httpx.Response(200, json={})


def _observe_resources(monkeypatch: pytest.MonkeyPatch, failure: str = "") -> list[str]:
    events: list[str] = []

    def make_engine(path: Path) -> Engine:
        events.append("engine")
        engine = make_outbox_engine(path)
        dispose = engine.dispose

        def release() -> None:
            events.append("dispose")
            dispose()
            if failure == "dispose":
                raise RuntimeError("short-secret")

        monkeypatch.setattr(engine, "dispose", release)
        return engine

    def build(timeout: float, transport: httpx.BaseTransport | None) -> httpx.Client:
        events.append("http")
        if failure == "http":
            raise RuntimeError("short-secret")
        http = build_http_client(timeout, transport)
        close = http.close

        def release() -> None:
            events.append("close")
            close()
            if failure == "close":
                raise RuntimeError("short-secret")

        monkeypatch.setattr(http, "close", release)
        return http

    monkeypatch.setattr(lifecycle, "make_outbox_engine", make_engine)
    monkeypatch.setattr(lifecycle, "build_http_client", build)
    return events


@pytest.mark.parametrize("failure", ["", "close", "dispose"])
def test_runtime_shares_one_engine_and_releases_it(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture, failure: str
) -> None:
    root = tmp_path / "data" / "sources"
    root.mkdir(parents=True)
    events = _observe_resources(monkeypatch, failure)
    fake = LifecycleMlflow()
    caplog.set_level(logging.INFO, logger="setlister.tracking")
    runtime = lifecycle.open_tracking_runtime(
        _ENABLED, data_root=root, transport=httpx.MockTransport(fake.handler)
    )
    assert runtime is not None
    try:
        assert events == ["engine", "http"]
        assert runtime.running is False
        with pytest.raises(ValueError, match=f"^{_INTERVAL_ERROR}$"):
            runtime.close(join_seconds=0)
        assert runtime.closed is False
        when = datetime(2026, 1, 1, tzinfo=UTC)
        assert lifecycle.wall_clock_ms() > 0
        assert (
            runtime.recorder.analysis_finished(
                1,
                when,
                started_at=when,
                tags={},
                outcome=Outcome.DONE,
                ended_at=when,
                record=RunRecord(params={}, tags={}, metrics=[]),
            )
            is True
        )
        reader = make_outbox_engine(root.parent / "tracking" / "outbox.db")
        try:
            row = TrackingOutbox(reader).snapshot(analysis_key(b"s" * 32, 1, when))
            assert row is not None and row.state == RowState.PENDING
        finally:
            reader.dispose()
    finally:
        assert runtime.close() is True
    assert runtime.closed is True
    assert events == ["engine", "http", "close", "dispose"]
    assert runtime.close() is True
    assert events == ["engine", "http", "close", "dispose"]
    assert fake.counts == {}
    expected = [(logging.INFO, "tracking enabled")]
    if failure:
        expected.append((logging.WARNING, "tracking cleanup failed: RuntimeError"))
    _check_logs(caplog, tmp_path, expected)


@pytest.mark.parametrize(
    ("failure", "error", "expected"),
    [
        ("schema", "DatabaseError", ["engine", "dispose"]),
        ("dispose", "DatabaseError", ["engine", "dispose"]),
        ("http", "RuntimeError", ["engine", "http", "dispose"]),
        ("sender", "RuntimeError", ["engine", "http", "close", "dispose"]),
        ("close", "RuntimeError", ["engine", "http", "close", "dispose"]),
        ("missing", "OutboxError", ["engine"]),
    ],
)
def test_partial_open_failure_releases_what_was_created(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    failure: str,
    error: str,
    expected: list[str],
) -> None:
    root = tmp_path / "data" / "sources"
    root.mkdir(parents=True)
    environ = _ENABLED.copy()
    if failure in ("schema", "dispose"):
        path = root.parent / "tracking" / "outbox.db"
        path.parent.mkdir()
        path.write_bytes(b"corrupt SQLite database" * 10)
    elif failure in ("sender", "close"):
        monkeypatch.setattr(lifecycle, "OutboxSender", Mock(side_effect=RuntimeError("short-secret")))
    elif failure == "missing":
        environ["SETLISTER_TRACKING_OUTBOX_PATH"] = str(tmp_path / "missing" / "db")
    events = _observe_resources(monkeypatch, failure)
    assert (
        lifecycle.open_tracking_runtime(
            environ, data_root=root, transport=httpx.MockTransport(LifecycleMlflow().handler)
        )
        is None
    )
    assert events == expected
    _check_logs(caplog, tmp_path, [(logging.WARNING, f"tracking disabled: {error}")])


_WHEN = datetime(2026, 1, 1, tzinfo=UTC)


def _open(
    tmp_path: Path, fake: LifecycleMlflow, interval: float = 0.05, limit: int = 20
) -> lifecycle.TrackingRuntime:
    root = tmp_path / "data" / "sources"
    root.mkdir(parents=True, exist_ok=True)
    runtime = lifecycle.open_tracking_runtime(
        _ENABLED,
        data_root=root,
        transport=httpx.MockTransport(fake.handler),
        interval_seconds=interval,
        drain_limit=limit,
    )
    assert runtime is not None
    return runtime


def _finish(runtime: lifecycle.TrackingRuntime, source_id: int) -> None:
    assert runtime.recorder.analysis_finished(
        source_id,
        _WHEN,
        started_at=_WHEN,
        tags={},
        outcome=Outcome.DONE,
        ended_at=_WHEN,
        record=RunRecord(params={}, tags={}, metrics=[]),
    )


def _states(tmp_path: Path, count: int) -> list[RowState]:
    reader = make_outbox_engine(tmp_path / "data" / "tracking" / "outbox.db")
    try:
        outbox = TrackingOutbox(reader)
        states: list[RowState] = []
        for source_id in range(1, count + 1):
            row = outbox.snapshot(analysis_key(b"s" * 32, source_id, _WHEN))
            assert row is not None
            states.append(row.state)
        return states
    finally:
        reader.dispose()


@pytest.mark.parametrize("count", [0, 25])
def test_sender_thread_drains_a_bounded_batch_per_cycle(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture, count: int
) -> None:
    fake = LifecycleMlflow(target=20)
    waiting = threading.Event()
    wait = threading.Event.wait

    def observe_wait(event: threading.Event, timeout: float | None = None) -> bool:
        if timeout == 60 and threading.current_thread().name == lifecycle.SENDER_THREAD_NAME:
            waiting.set()
        return wait(event, timeout)

    monkeypatch.setattr(threading.Event, "wait", observe_wait)
    original = OutboxSender.run_once
    results: list[PassResult] = []

    def observe(sender: OutboxSender) -> PassResult:
        result = original(sender)
        results.append(result)
        return result

    monkeypatch.setattr(OutboxSender, "run_once", observe)
    runtime = _open(tmp_path, fake, interval=60)
    try:
        for source_id in range(1, count + 1):
            _finish(runtime, source_id)
        runtime.start()
        runtime.start()
        assert runtime.running
        threads = [t for t in threading.enumerate() if t.name == lifecycle.SENDER_THREAD_NAME]
        assert len(threads) == 1 and threads[0].daemon
        if count:
            assert fake.completed.wait(10)
        # Closing on the tag alone could mask an unbounded cycle.
        assert waiting.wait(10)
    finally:
        start = time.monotonic()
        assert runtime.close() is True
        assert time.monotonic() - start < 1
    assert runtime.running is False
    if count:
        states = _states(tmp_path, count)
        assert states.count(RowState.FINALIZED) == fake.finalized == 20
        assert states.count(RowState.PENDING) == 5
    else:
        assert results == [PassResult.IDLE]
        assert fake.counts == {}
    _check_logs(caplog, tmp_path, [])


@pytest.mark.parametrize("limit", [1, 20])
def test_sender_thread_survives_a_failing_pass(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture, limit: int
) -> None:
    fake = LifecycleMlflow()
    original = OutboxSender.run_once
    calls = 0
    joining = threading.Event()
    join = threading.Thread.join

    def observe_join(thread: threading.Thread, timeout: float | None = None) -> None:
        joining.set()
        join(thread, timeout)

    def fail_once(sender: OutboxSender) -> PassResult:
        nonlocal calls
        calls += 1
        if calls == 1:
            raise RuntimeError("short-secret")
        result = original(sender)
        # Hold the successful pass until close signals stop, before the next pass.
        assert joining.wait(10)
        return result

    monkeypatch.setattr(threading.Thread, "join", observe_join)
    monkeypatch.setattr(OutboxSender, "run_once", fail_once)
    runtime = _open(tmp_path, fake, limit=limit)
    try:
        _finish(runtime, 1)
        runtime.start()
        assert fake.completed.wait(10)
    finally:
        assert runtime.close() is True
    assert fake.finalized == 1
    assert calls == 2
    _check_logs(caplog, tmp_path, [(logging.WARNING, "tracking sender pass failed: RuntimeError")])


def test_two_runtimes_on_one_outbox_create_one_run(tmp_path: Path, caplog: pytest.LogCaptureFixture) -> None:
    fake = LifecycleMlflow()
    first = _open(tmp_path, fake)
    try:
        second = _open(tmp_path, fake)
        try:
            _finish(first, 1)
            first.start()
            second.start()
            assert fake.completed.wait(10)
        finally:
            assert second.close() is True
    finally:
        assert first.close() is True
    assert fake.counts["runs/create"] == fake.finalized == 1
    assert _states(tmp_path, 1) == [RowState.FINALIZED]
    _check_logs(caplog, tmp_path, [])


def test_close_leaves_resources_to_an_unfinished_pass(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    events = _observe_resources(monkeypatch)
    fake = LifecycleMlflow()
    fake.gate = threading.Event()
    runtime = _open(tmp_path, fake)
    try:
        with pytest.raises(ValueError, match=_INTERVAL_ERROR):
            runtime.close(join_seconds=0)
        _finish(runtime, 1)
        runtime.start()
        assert fake.entered.wait(10)
        assert runtime.close(join_seconds=0.2) is False
        assert runtime.closed is False
        assert runtime.running is True
        assert events == ["engine", "http"]
        fake.gate.set()
        assert fake.completed.wait(10)
        assert runtime.close() is True
        assert fake.finalized == 1
        assert events == ["engine", "http", "close", "dispose"]
        assert runtime.close() is True
        assert events == ["engine", "http", "close", "dispose"]
    finally:
        fake.gate.set()
        runtime.close()
    _check_logs(caplog, tmp_path, [(logging.WARNING, "tracking sender still running at shutdown")])


def test_closed_runtime_refuses_to_restart(tmp_path: Path, caplog: pytest.LogCaptureFixture) -> None:
    runtime = _open(tmp_path, LifecycleMlflow())
    try:
        assert runtime.close() is True
        with pytest.raises(RuntimeError, match="^tracking runtime is closed$"):
            runtime.start()
        assert isinstance(runtime.recorder.analysis_started(1, _WHEN, started_at=_WHEN, tags={}), bool)
        finished = runtime.recorder.analysis_finished(
            1,
            _WHEN,
            started_at=_WHEN,
            tags={},
            outcome=Outcome.DONE,
            ended_at=_WHEN,
            record=RunRecord(params={}, tags={}, metrics=[]),
        )
        assert isinstance(finished, bool)
    finally:
        runtime.close()
    _check_logs(caplog, tmp_path, [])
