"""Integration tests for the tracking lifecycle."""

import logging
import shutil
import threading
from datetime import UTC, datetime
from pathlib import Path
from unittest.mock import Mock

import httpx
import pytest
from sqlalchemy import Engine

from setlister.tracking import lifecycle
from setlister.tracking.keys import analysis_key
from setlister.tracking.lifecycle import TrackingLifecycleError, resolve_outbox_path
from setlister.tracking.outbox import Outcome, RowState, RunRecord, TrackingOutbox, make_outbox_engine
from setlister.tracking.rest import build_http_client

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


class LifecycleMlflow:
    def __init__(self) -> None:
        self.counts: dict[str, int] = {}
        self.lock = threading.Lock()

    def handler(self, request: httpx.Request) -> httpx.Response:
        with self.lock:
            path = request.url.path
            self.counts[path] = self.counts.get(path, 0) + 1
        pytest.fail("opening the runtime must not contact MLflow")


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
