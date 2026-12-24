import ast
import logging
import threading
from collections.abc import Iterator, Mapping
from datetime import UTC, datetime
from pathlib import Path
from time import monotonic

import httpx
import pytest
from fastapi.testclient import TestClient

from setlister.api import main
from setlister.db.database import make_engine
from setlister.ingest import pipeline
from setlister.ingest.orchestrator import CLASSIFIER_ENV
from setlister.tracking.lifecycle import SENDER_THREAD_NAME, TrackingRuntime, open_tracking_runtime
from setlister.tracking.outbox import Outcome, RunRecord

pytestmark = pytest.mark.integration

SRC = Path(__file__).resolve().parents[1] / "src"


class LifecycleMlflow:
    def __init__(self) -> None:
        self.entered = threading.Event()
        self.gate = threading.Event()

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.entered.set()
        self.gate.wait(10)
        return httpx.Response(503)


@pytest.fixture(autouse=True)
def no_sender_left() -> Iterator[None]:
    yield
    assert not any(t.name == SENDER_THREAD_NAME for t in threading.enumerate())


@pytest.fixture
def calls(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[list[str]]:
    order: list[str] = []
    root = tmp_path / "data" / "sources"
    root.mkdir(parents=True)
    monkeypatch.setenv(CLASSIFIER_ENV, "stub")
    monkeypatch.setattr(pipeline, "DATA_ROOT", root)
    engine = make_engine("sqlite:///:memory:")
    monkeypatch.setattr(main, "engine", engine)
    monkeypatch.setattr(main, "recover_on_startup", lambda: order.append("recover_on_startup"))
    monkeypatch.setattr(
        main, "recover_monitors_on_startup", lambda: order.append("recover_monitors_on_startup")
    )
    try:
        yield order
    finally:
        engine.dispose()


@pytest.fixture
def enabled(
    calls: list[str], monkeypatch: pytest.MonkeyPatch
) -> Iterator[tuple[LifecycleMlflow, list[TrackingRuntime]]]:
    fake = LifecycleMlflow()
    opened: list[TrackingRuntime] = []
    monkeypatch.setenv("SETLISTER_TRACKING_URI", "http://mlflow:5000")
    monkeypatch.setenv("SETLISTER_TRACKING_SALT", "s" * 32)

    def capture(environ: Mapping[str, str], *, data_root: Path, artifact_uploads: bool) -> TrackingRuntime:
        assert artifact_uploads is False
        calls.append("open")
        assert data_root == pipeline.DATA_ROOT
        runtime = open_tracking_runtime(
            environ, data_root=data_root, transport=httpx.MockTransport(fake), join_seconds=0.2
        )
        assert runtime is not None
        opened.append(runtime)
        start = runtime.start

        def record_start() -> None:
            calls.append("start")
            start()

        monkeypatch.setattr(runtime, "start", record_start)
        when = datetime(2026, 1, 1, tzinfo=UTC)
        assert runtime.recorder.analysis_finished(
            1,
            when,
            started_at=when,
            tags={},
            outcome=Outcome.DONE,
            ended_at=when,
            record=RunRecord(params={}, tags={}, metrics=[]),
        )
        return runtime

    monkeypatch.setattr(main, "open_tracking_runtime", capture, raising=False)
    try:
        yield fake, opened
    finally:
        fake.gate.set()
        for runtime in opened:
            assert runtime.close(join_seconds=10)


def test_app_starts_without_tracking_by_default(tmp_path: Path, calls: list[str]) -> None:
    with TestClient(main.app) as client:
        assert main.app.state.tracking is None
        assert client.get("/health").status_code == 200
    assert calls == ["recover_on_startup", "recover_monitors_on_startup"]
    assert not (tmp_path / "data" / "tracking").exists()


def test_unreachable_mlflow_does_not_block_startup_or_shutdown(
    calls: list[str],
    enabled: tuple[LifecycleMlflow, list[TrackingRuntime]],
    caplog: pytest.LogCaptureFixture,
    tmp_path: Path,
) -> None:
    fake, opened = enabled
    before = monotonic()
    with TestClient(main.app) as client:
        assert client.get("/health").status_code == 200
        assert monotonic() - before < 2
        assert calls == ["open", "recover_on_startup", "recover_monitors_on_startup", "start"]
        (runtime,) = opened
        assert main.app.state.tracking is runtime
        assert fake.entered.wait(10)
        shutdown = monotonic()
    assert monotonic() - shutdown < 2
    assert runtime.running and not runtime.closed
    assert (
        "setlister.tracking",
        logging.WARNING,
        "tracking sender still running at shutdown",
    ) in caplog.record_tuples
    fake.gate.set()
    assert runtime.close() is True
    for secret in (str(tmp_path), "mlflow:5000", "s" * 32):
        assert secret not in caplog.text


def test_failed_recovery_closes_the_unstarted_runtime(
    calls: list[str],
    enabled: tuple[LifecycleMlflow, list[TrackingRuntime]],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def fail() -> None:
        calls.append("recover_on_startup")
        raise RuntimeError("recovery failed")

    monkeypatch.setattr(main, "recover_on_startup", fail)
    with pytest.raises(RuntimeError, match="recovery failed"), TestClient(main.app):
        pytest.fail("startup succeeded")
    assert calls == ["open", "recover_on_startup"]
    _, opened = enabled
    (runtime,) = opened
    assert runtime.closed is True


def _imports(path: Path) -> Iterator[str]:
    package = path.relative_to(SRC).parts[:-1]
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            yield from (alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            base = package[: len(package) - node.level + 1] if node.level else ()
            module = ".".join((*base, node.module)) if node.module else ".".join(base)
            yield module
            yield from (f"{module}.{alias.name}" for alias in node.names)


def test_pipeline_and_db_stay_independent_of_tracking() -> None:
    root = SRC / "setlister"
    for name in _imports(root / "tracking" / "lifecycle.py"):
        assert name.split(".")[:2] not in (["setlister", "api"], ["setlister", "ingest"], ["setlister", "db"])
    for package in ("ingest", "db"):
        for path in (root / package).rglob("*.py"):
            for name in _imports(path):
                assert name.split(".")[:2] != ["setlister", "tracking"], (path, name)
