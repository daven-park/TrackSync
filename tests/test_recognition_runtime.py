import logging
from pathlib import Path
from threading import Barrier, Thread

import pytest

from setlister.recognition.candidates import RankedSong, RecognitionMode, RecognitionPolicy
from setlister.recognition.runtime import (
    PreparedRecognition,
    RecognitionRuntime,
    RuntimeConfig,
    RuntimeReport,
    RuntimeStatus,
)

pytestmark = pytest.mark.unit


class FakeRanker:
    def __init__(self, model_error: Exception | None) -> None:
        self.model_error = model_error

    @property
    def model(self) -> str:
        if self.model_error is not None:
            raise self.model_error
        return "fixture@1"

    def rank(self, audio: Path, start: float) -> list[RankedSong]:
        return []


class FakeBundle:
    def __init__(
        self,
        *,
        verify_error: Exception | None = None,
        load_error: Exception | None = None,
        model_error: Exception | None = None,
    ) -> None:
        self.verify_calls: list[Path] = []
        self.load_calls: list[Path] = []
        self.verify_error = verify_error
        self.load_error = load_error
        self.ranker = FakeRanker(model_error)

    def verify(self, bundle: Path) -> None:
        self.verify_calls.append(bundle)
        if self.verify_error is not None:
            raise self.verify_error

    def load(self, bundle: Path) -> FakeRanker:
        self.load_calls.append(bundle)
        if self.load_error is not None:
            raise self.load_error
        return self.ranker


@pytest.fixture
def suggest_config(tmp_path: Path) -> RuntimeConfig:
    return RuntimeConfig(
        mode=RecognitionMode.SUGGEST,
        bundle=tmp_path,
        checkpoint_rights_confirmed=True,
        catalog_rights_confirmed=True,
    )


def test_default_config_is_off_and_never_touches_bundle(caplog: pytest.LogCaptureFixture) -> None:
    fake = FakeBundle()
    runtime = RecognitionRuntime(RuntimeConfig(), verify=fake.verify, load=fake.load)

    assert runtime.status is RuntimeStatus.OFF
    prepared = runtime.prepare()
    assert prepared == (None, RecognitionPolicy())
    assert prepared.policy.mode is RecognitionMode.OFF
    assert prepared.policy.top_k == 3
    assert runtime.report() == RuntimeReport(
        status=RuntimeStatus.OFF, model=None, load_seconds=None, memory_bytes_after_load=None, failure=None
    )
    assert fake.verify_calls == fake.load_calls == []
    assert caplog.records == []


@pytest.mark.parametrize(
    ("checkpoint_rights", "catalog_rights", "bundle_kind", "status"),
    [
        (False, True, "directory", RuntimeStatus.RIGHTS_UNCONFIRMED),
        (True, False, "directory", RuntimeStatus.RIGHTS_UNCONFIRMED),
        (True, True, "none", RuntimeStatus.BUNDLE_MISSING),
        (True, True, "missing", RuntimeStatus.BUNDLE_MISSING),
        (True, True, "file", RuntimeStatus.BUNDLE_MISSING),
        (True, True, "inaccessible", RuntimeStatus.BUNDLE_MISSING),
    ],
)
def test_missing_rights_or_bundle_stays_off(
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
    monkeypatch: pytest.MonkeyPatch,
    checkpoint_rights: bool,
    catalog_rights: bool,
    bundle_kind: str,
    status: RuntimeStatus,
) -> None:
    def inaccessible(path: Path) -> bool:
        assert status is RuntimeStatus.BUNDLE_MISSING
        raise PermissionError(f"Cannot access {path}")

    bundle = tmp_path / "bundle"
    bundle.mkdir()
    bundle_file = tmp_path / "bundle.txt"
    bundle_file.touch()
    paths = {
        "directory": bundle,
        "none": None,
        "missing": tmp_path / "missing",
        "file": bundle_file,
        "inaccessible": bundle,
    }
    fake = FakeBundle()
    config = RuntimeConfig(
        mode=RecognitionMode.SUGGEST,
        bundle=paths[bundle_kind],
        checkpoint_rights_confirmed=checkpoint_rights,
        catalog_rights_confirmed=catalog_rights,
        top_k=5,
    )
    with monkeypatch.context() as scoped:
        if bundle_kind == "inaccessible" or status is RuntimeStatus.RIGHTS_UNCONFIRMED:
            scoped.setattr(Path, "is_dir", inaccessible)
        runtime = RecognitionRuntime(config, verify=fake.verify, load=fake.load)

    assert runtime.status is status
    assert runtime.prepare() == runtime.prepare() == (None, RecognitionPolicy(top_k=5))
    assert runtime.report() == RuntimeReport(
        status=status, model=None, load_seconds=None, memory_bytes_after_load=None, failure=None
    )
    assert fake.verify_calls == fake.load_calls == []
    assert caplog.messages == [f"Song recognition disabled: {status.value}"]
    assert caplog.records[0].levelno == logging.WARNING


@pytest.mark.parametrize(
    ("verify_error", "load_error", "model_error", "status", "failure"),
    [
        (
            ValueError("SHA-256 mismatch for C:/secret/path"),
            None,
            None,
            RuntimeStatus.BUNDLE_INVALID,
            "ValueError",
        ),
        (None, ImportError("No module named nnAudio"), None, RuntimeStatus.LOAD_FAILED, "ImportError"),
        (None, None, RuntimeError("C:/secret/path"), RuntimeStatus.LOAD_FAILED, "RuntimeError"),
    ],
)
def test_verify_or_load_failure_disables_only_suggestions(
    suggest_config: RuntimeConfig,
    caplog: pytest.LogCaptureFixture,
    verify_error: Exception | None,
    load_error: Exception | None,
    model_error: Exception | None,
    status: RuntimeStatus,
    failure: str,
) -> None:
    fake = FakeBundle(verify_error=verify_error, load_error=load_error, model_error=model_error)
    clock = iter([1.0, 4.5]).__next__
    runtime = RecognitionRuntime(suggest_config, verify=fake.verify, load=fake.load, clock=clock)

    assert runtime.prepare() == runtime.prepare() == (None, RecognitionPolicy())
    assert runtime.status is status
    report = runtime.report()
    assert report == RuntimeReport(
        status=status, model=None, load_seconds=3.5, memory_bytes_after_load=None, failure=failure
    )
    assert fake.verify_calls == [suggest_config.bundle]
    assert fake.load_calls == ([] if verify_error is not None else [suggest_config.bundle])
    assert caplog.messages == [f"Song recognition disabled: {status.value}"]
    assert caplog.records[0].levelno == logging.WARNING
    for private in ("secret", "nnAudio", "C:/secret/path", str(suggest_config.bundle)):
        assert private not in caplog.text
        assert private not in report.model_dump_json()


@pytest.mark.parametrize(
    ("first_tick", "last_tick", "memory_reading", "load_seconds", "measured_bytes"),
    [
        (1.0, 4.5, 4096, 3.5, 4096),
        (1.0, 4.5, None, 3.5, None),
        (RuntimeError("clock unavailable"), 4.5, OSError("memory unavailable"), None, None),
        (1.0, RuntimeError("clock unavailable"), 4096, None, 4096),
    ],
)
def test_ready_runtime_returns_suggest_policy_and_report(
    suggest_config: RuntimeConfig,
    caplog: pytest.LogCaptureFixture,
    first_tick: float | RuntimeError,
    last_tick: float | RuntimeError,
    memory_reading: int | OSError | None,
    load_seconds: float | None,
    measured_bytes: int | None,
) -> None:
    fake = FakeBundle()
    ticks = iter([first_tick, last_tick])

    def clock() -> float:
        tick = next(ticks)
        if isinstance(tick, RuntimeError):
            raise tick
        return tick

    def measure() -> int | None:
        if isinstance(memory_reading, OSError):
            raise memory_reading
        return memory_reading

    config = suggest_config.model_copy(update={"top_k": 4})
    memory_bytes = measure if memory_reading is not None else None
    runtime = RecognitionRuntime(
        config, verify=fake.verify, load=fake.load, clock=clock, memory_bytes=memory_bytes
    )

    assert runtime.status is RuntimeStatus.PENDING
    assert runtime.report() == RuntimeReport(
        status=RuntimeStatus.PENDING,
        model=None,
        load_seconds=None,
        memory_bytes_after_load=None,
        failure=None,
    )
    prepared = runtime.prepare()
    assert runtime.status is RuntimeStatus.READY
    assert prepared.ranker is fake.ranker
    assert prepared.ranker.model == "fixture@1"
    assert prepared.policy.mode is RecognitionMode.SUGGEST
    assert prepared.policy.top_k == 4
    assert runtime.report() == RuntimeReport(
        status=RuntimeStatus.READY,
        model="fixture@1",
        load_seconds=load_seconds,
        memory_bytes_after_load=measured_bytes,
        failure=None,
    )
    assert fake.verify_calls == fake.load_calls == [config.bundle]
    assert caplog.records == []


def test_prepare_runs_once_across_threads_and_caches_failure(suggest_config: RuntimeConfig) -> None:
    fake = FakeBundle()
    clock = iter([1.0, 4.5]).__next__
    runtime = RecognitionRuntime(suggest_config, verify=fake.verify, load=fake.load, clock=clock)
    barrier = Barrier(8, timeout=5)
    results: list[PreparedRecognition] = []

    def prepare() -> None:
        barrier.wait()
        results.append(runtime.prepare())

    threads = [Thread(target=prepare, daemon=True) for _ in range(8)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=5)
        assert not thread.is_alive()

    assert len(results) == 8
    assert all(result == (fake.ranker, RecognitionPolicy(mode=RecognitionMode.SUGGEST)) for result in results)
    assert fake.verify_calls == fake.load_calls == [suggest_config.bundle]

    failing = FakeBundle(load_error=ImportError("Unavailable model"))
    failed_runtime = RecognitionRuntime(suggest_config, verify=failing.verify, load=failing.load)
    assert failed_runtime.prepare() == failed_runtime.prepare() == (None, RecognitionPolicy())
    assert failing.verify_calls == failing.load_calls == [suggest_config.bundle]
