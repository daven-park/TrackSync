import inspect
import logging
from collections.abc import Iterator
from pathlib import Path
from threading import Barrier, Event, Lock, Thread, current_thread
from threading import enumerate as enumerate_threads
from types import SimpleNamespace
from unittest.mock import Mock, patch

import pytest
from sqlalchemy.orm import Session
from test_recognition_isolation import PATH, Fake

from setlister.catalog.models import Song
from setlister.db.database import Base, make_engine
from setlister.db.models import (
    ChunkRecord,
    ChunkStatus,
    SourceRecord,
    SourceStatus,
    TrackMethod,
    TrackRecord,
    UserRecord,
)
from setlister.recognition import runtime as runtime_module
from setlister.recognition.candidates import (
    RankedSong,
    RecognitionMode,
    RecognitionPolicy,
    SkipReason,
    recognize_candidates,
)
from setlister.recognition.isolation import IsolatedSongRanker, IsolationLimits
from setlister.recognition.runtime import (
    PreparedRecognition,
    RecognitionRuntime,
    RecognitionTimeout,
    RuntimeConfig,
    RuntimeReport,
    RuntimeStatus,
    TimedRanker,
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
    assert isinstance(prepared.ranker, TimedRanker)
    assert runtime.prepare().ranker is prepared.ranker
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
    assert isinstance(results[0].ranker, TimedRanker)
    assert all(result is results[0] for result in results)
    assert results[0].policy == RecognitionPolicy(mode=RecognitionMode.SUGGEST)
    assert fake.verify_calls == fake.load_calls == [suggest_config.bundle]

    failing = FakeBundle(load_error=ImportError("Unavailable model"))
    failed_runtime = RecognitionRuntime(suggest_config, verify=failing.verify, load=failing.load)
    assert failed_runtime.prepare() == failed_runtime.prepare() == (None, RecognitionPolicy())
    assert failing.verify_calls == failing.load_calls == [suggest_config.bundle]


def _join_threads(threads: list[Thread], *, timeout: float = 1.0) -> None:
    for thread in threads:
        thread.join(timeout=timeout)
    assert all(not thread.is_alive() for thread in threads)


class BlockingRanker(FakeRanker):
    def __init__(self) -> None:
        super().__init__(None)
        self.entered = Event()
        self.release = Event()
        self.threads: list[Thread] = []

    def rank(self, audio: Path, start: float) -> list[RankedSong]:
        self.threads.append(current_thread())
        self.entered.set()
        assert self.release.wait(timeout=5)
        raise RuntimeError(f"private inference failure for {audio}")


@pytest.fixture
def blocked_ranker() -> Iterator[BlockingRanker]:
    ranker = BlockingRanker()
    try:
        yield ranker
    finally:
        ranker.release.set()
        _join_threads(ranker.threads)


def test_timed_ranker_passes_results_and_errors_through() -> None:
    results = [RankedSong(song=Song(song_id="synthetic", title="Fixture", artist="Fixture"), score=0.9)]
    error = RuntimeError("synthetic inference error")
    threads: list[Thread] = []

    class ResultRanker(FakeRanker):
        def rank(self, audio: Path, start: float) -> list[RankedSong]:
            threads.append(current_thread())
            assert audio == Path("chunk.wav")
            if start == 0:
                return results
            raise error

    ranker = TimedRanker(ResultRanker(None), 5, lambda: pytest.fail("unexpected timeout"))
    try:
        assert ranker.rank(Path("chunk.wav"), 0) is results
        with pytest.raises(RuntimeError) as raised:
            ranker.rank(Path("chunk.wav"), 1)
        assert raised.value is error
    finally:
        _join_threads(threads)

    assert ranker.model == "fixture@1"
    assert not ranker.tripped
    assert not ranker.inference_running


def test_calls_run_one_at_a_time() -> None:
    barrier = Barrier(4, timeout=1)
    measurement = Lock()
    active = 0
    observed: list[int] = []
    results: list[list[RankedSong]] = []
    workers: list[Thread] = []
    pause = Event()

    class CountingRanker(FakeRanker):
        def rank(self, audio: Path, start: float) -> list[RankedSong]:
            nonlocal active
            workers.append(current_thread())
            with measurement:
                active += 1
                observed.append(active)
            try:
                pause.wait(timeout=0.02)
                return []
            finally:
                with measurement:
                    active -= 1

    ranker = TimedRanker(CountingRanker(None), 5, lambda: pytest.fail("unexpected timeout"))

    def call_rank() -> None:
        barrier.wait()
        results.append(ranker.rank(Path("chunk.wav"), 0))

    callers = [Thread(target=call_rank, daemon=True) for _ in range(4)]
    for caller in callers:
        caller.start()
    try:
        _join_threads(callers, timeout=6)
        assert observed == [1, 1, 1, 1]
        assert results == [[], [], [], []]
    finally:
        pause.set()
        _join_threads(callers, timeout=6)
        _join_threads(workers)


@pytest.mark.parametrize("use_runtime", [False, True])
def test_timeout_trips_once_across_concurrent_callers(
    blocked_ranker: BlockingRanker,
    caplog: pytest.LogCaptureFixture,
    suggest_config: RuntimeConfig,
    use_runtime: bool,
) -> None:
    barrier = Barrier(4, timeout=1)
    notices: list[str] = []
    config = suggest_config.model_copy(update={"window_timeout_seconds": 0.05})
    runtime = RecognitionRuntime(config, verify=FakeBundle().verify, load=lambda _: blocked_ranker)
    if use_runtime:
        ranker = runtime.prepare().ranker
        assert isinstance(ranker, TimedRanker)
    else:
        ranker = TimedRanker(blocked_ranker, 0.05, lambda: notices.append("timeout"))
    errors: list[RecognitionTimeout] = []
    audio = Path("private-audio.wav")

    def call_rank() -> None:
        barrier.wait()
        try:
            ranker.rank(audio, 0)
        except RecognitionTimeout as error:
            errors.append(error)

    callers = [Thread(target=call_rank, daemon=True) for _ in range(4)]
    for caller in callers:
        caller.start()
    try:
        assert blocked_ranker.entered.wait(timeout=1)
        _join_threads(callers)
        assert len(errors) == 4
        assert len(blocked_ranker.threads) == 1
        assert ranker.tripped
    finally:
        blocked_ranker.release.set()
        _join_threads(callers)
        _join_threads(blocked_ranker.threads)

    if use_runtime:
        assert runtime.status is RuntimeStatus.TIMED_OUT
        assert caplog.messages == ["Song recognition disabled: timed_out"]
        assert caplog.records[0].exc_info is None
        for private in (str(audio), str(config.bundle), "private inference failure"):
            assert private not in caplog.text
            assert private not in runtime.report().model_dump_json()
    else:
        assert notices == ["timeout"]


def test_tripped_ranker_starts_no_new_inference(
    suggest_config: RuntimeConfig, blocked_ranker: BlockingRanker
) -> None:
    config = suggest_config.model_copy(update={"window_timeout_seconds": 0.05, "top_k": 4})
    runtime = RecognitionRuntime(config, verify=FakeBundle().verify, load=lambda _: blocked_ranker)
    ranker, policy = runtime.prepare()
    assert isinstance(ranker, TimedRanker)
    assert policy.mode is RecognitionMode.SUGGEST
    assert not ranker.inference_running
    ready_report = runtime.report()
    audio = Path("chunk.wav")

    with pytest.raises(RecognitionTimeout):
        ranker.rank(audio, 0)
    assert blocked_ranker.entered.is_set()
    with pytest.raises(RecognitionTimeout):
        ranker.rank(audio, 1)
    assert ranker.tripped
    assert ranker.inference_running
    assert len(blocked_ranker.threads) == 1
    assert runtime.prepare() == (None, RecognitionPolicy(top_k=4))

    blocked_ranker.release.set()
    _join_threads(blocked_ranker.threads)
    assert not ranker.inference_running
    assert ranker.tripped
    with pytest.raises(RecognitionTimeout):
        ranker.rank(audio, 2)
    assert len(blocked_ranker.threads) == 1
    assert runtime.report() == ready_report.model_copy(update={"status": RuntimeStatus.TIMED_OUT})


def test_inference_thread_is_daemon_without_executor(blocked_ranker: BlockingRanker) -> None:
    ranker = TimedRanker(blocked_ranker, 0.05, lambda: None)
    with pytest.raises(RecognitionTimeout):
        ranker.rank(Path("chunk.wav"), 0)

    assert blocked_ranker.entered.is_set()
    (thread,) = blocked_ranker.threads
    assert thread in enumerate_threads()
    assert thread.name == "song-recognition"
    assert thread.daemon
    assert "ThreadPoolExecutor" not in inspect.getsource(runtime_module)


def test_timeout_counts_as_failed_in_recognize_candidates(
    tmp_path: Path, blocked_ranker: BlockingRanker
) -> None:
    audio = tmp_path / "chunk.wav"
    audio.touch()
    ranker = TimedRanker(blocked_ranker, 0.05, lambda: None)
    with pytest.raises(RecognitionTimeout):
        ranker.rank(audio, 10.0)

    engine = make_engine("sqlite:///:memory:")
    try:
        Base.metadata.create_all(engine)
        with Session(engine) as session:
            user = UserRecord(google_sub="local", email="local@example.test")
            session.add(user)
            session.flush()
            source = SourceRecord(user_id=user.id, status=SourceStatus.SEGMENTING)
            session.add(source)
            session.flush()
            track = TrackRecord(
                source_id=source.id, start_time=10, method=TrackMethod.SEGMENT, confidence=0.42
            )
            session.add(track)
            session.flush()
            chunk = ChunkRecord(
                source_id=source.id,
                chunk_index=0,
                status=ChunkStatus.DONE,
                audio_path=str(audio),
                start_time=0,
                end_time=30,
            )
            policy = RecognitionPolicy(mode=RecognitionMode.SUGGEST)
            stats = recognize_candidates(session, ranker, policy, [chunk], [track])
            assert stats.skipped == {SkipReason.NO_WINDOW: 0, SkipReason.EMPTY: 0, SkipReason.FAILED: 1}
            assert stats.ranked == stats.suggestions_saved == 0
            assert track.title is None and track.artist is None
    finally:
        engine.dispose()

    assert len(blocked_ranker.threads) == 1


@pytest.mark.parametrize("slot_elapsed", [3.0, 5.0])
def test_slot_wait_uses_the_same_deadline_as_inference(
    blocked_ranker: BlockingRanker, monkeypatch: pytest.MonkeyPatch, slot_elapsed: float
) -> None:
    caller = current_thread()
    ticks = iter([0.0, 0.0, slot_elapsed, slot_elapsed])
    monkeypatch.setattr(
        runtime_module,
        "time",
        SimpleNamespace(monotonic=lambda: next(ticks) if current_thread() is caller else 3.0),
    )
    waits: list[float | None] = []

    class ObservedEvent(Event):
        def wait(self, timeout: float | None = None) -> bool:
            waits.append(timeout)
            blocked_ranker.release.set()
            return super().wait(timeout)

    monkeypatch.setattr(runtime_module, "Event", ObservedEvent)
    ranker = TimedRanker(blocked_ranker, 5, lambda: None)

    if slot_elapsed < 5:
        with pytest.raises(RuntimeError, match="private inference failure"):
            ranker.rank(Path("chunk.wav"), 0)
        assert waits == [2.0]
        assert not ranker.tripped
    else:
        with pytest.raises(RecognitionTimeout):
            ranker.rank(Path("chunk.wav"), 0)
        assert waits == []
        assert blocked_ranker.threads == []
        assert ranker.tripped


def test_completion_after_deadline_trips_even_if_event_is_set(monkeypatch: pytest.MonkeyPatch) -> None:
    finished = Event()
    monkeypatch.setattr(
        runtime_module, "time", SimpleNamespace(monotonic=lambda: 6.0 if finished.is_set() else 0.0)
    )

    class LateRanker(FakeRanker):
        def rank(self, audio: Path, start: float) -> list[RankedSong]:
            finished.set()
            return []

    class CompletedThread(Thread):
        def start(self) -> None:
            super().start()
            _join_threads([self])

    monkeypatch.setattr(runtime_module, "Thread", CompletedThread)
    ranker = TimedRanker(LateRanker(None), 5, lambda: None)

    with pytest.raises(RecognitionTimeout):
        ranker.rank(Path("chunk.wav"), 0)
    assert ranker.tripped
    assert not ranker.inference_running


def test_slot_acquired_by_waiter_after_trip_starts_no_inference(
    blocked_ranker: BlockingRanker, monkeypatch: pytest.MonkeyPatch
) -> None:
    slot = Lock()
    acquired = Event()
    resume = Event()
    ranker = TimedRanker(blocked_ranker, 0.05, lambda: None)
    errors: list[RecognitionTimeout] = []

    def wait_for_slot() -> None:
        try:
            ranker.rank(Path("chunk.wav"), 0)
        except RecognitionTimeout as error:
            errors.append(error)

    waiter = Thread(target=wait_for_slot, daemon=True)

    class PausedSlot:
        def acquire(self, *, timeout: float) -> bool:
            locked = slot.acquire(timeout=timeout)
            if locked and current_thread() is waiter:
                acquired.set()
                assert resume.wait(timeout=1)
            return locked

        def release(self) -> None:
            slot.release()

    monkeypatch.setattr(ranker, "_slot", PausedSlot())
    waiter.start()
    try:
        assert acquired.wait(timeout=1)
        with pytest.raises(RecognitionTimeout):
            ranker.rank(Path("chunk.wav"), 0)
        assert ranker.tripped
    finally:
        resume.set()
        _join_threads([waiter])

    assert len(errors) == 1
    assert blocked_ranker.threads == []
    assert not slot.locked()


def test_thread_start_failure_releases_slot(monkeypatch: pytest.MonkeyPatch) -> None:
    threads: list[Thread] = []

    class RecordingRanker(FakeRanker):
        def rank(self, audio: Path, start: float) -> list[RankedSong]:
            threads.append(current_thread())
            return []

    class UnavailableThread(Thread):
        def start(self) -> None:
            raise RuntimeError("synthetic thread start failure")

    ranker = TimedRanker(RecordingRanker(None), 5, lambda: pytest.fail("unexpected timeout"))
    with monkeypatch.context() as scoped:
        scoped.setattr(runtime_module, "Thread", UnavailableThread)
        with pytest.raises(RuntimeError, match="synthetic thread start failure"):
            ranker.rank(Path("chunk.wav"), 0)
    assert not ranker.inference_running

    try:
        assert ranker.rank(Path("chunk.wav"), 0) == []
    finally:
        _join_threads(threads)
    assert not ranker.tripped


@pytest.mark.parametrize("gate", ["default", "rights", "missing", "invalid"])
def test_isolated_start_only_after_gates(suggest_config: RuntimeConfig, gate: str) -> None:
    config = suggest_config
    if gate == "default":
        config = RuntimeConfig()
    elif gate == "rights":
        config = config.model_copy(update={"catalog_rights_confirmed": False})
    elif gate == "missing":
        config = config.model_copy(update={"bundle": None})
    bundle = FakeBundle(verify_error=ValueError() if gate == "invalid" else None)
    start = Mock(side_effect=AssertionError)
    isolated = IsolatedSongRanker(bundle.load, start_child=start)
    try:
        runtime = RecognitionRuntime(
            config, verify=bundle.verify, load=isolated.start, release=isolated.close
        )
        assert runtime.prepare() == (None, RecognitionPolicy())
        start.assert_not_called()
        assert len(bundle.verify_calls) == int(gate == "invalid")
    finally:
        isolated.close()


def test_inner_timeout_trips_and_releases_once(
    suggest_config: RuntimeConfig, caplog: pytest.LogCaptureFixture
) -> None:
    bundle = FakeBundle()
    release = Mock()
    runtime = RecognitionRuntime(suggest_config, verify=bundle.verify, load=bundle.load, release=release)
    with patch.object(runtime, "_disable_after_timeout", wraps=runtime._disable_after_timeout) as trip:
        ranker = runtime.prepare().ranker
        assert ranker is not None
        with patch.object(bundle.ranker, "rank", side_effect=[RuntimeError, RecognitionTimeout]) as rank:
            with pytest.raises(RuntimeError):
                ranker.rank(PATH, 2)
            assert runtime.status is RuntimeStatus.READY
            release.assert_not_called()
            for _ in range(2):
                with pytest.raises(RecognitionTimeout):
                    ranker.rank(PATH, 2)
            assert rank.call_count == 2
        trip.assert_called_once_with()
    assert runtime.report().status is RuntimeStatus.TIMED_OUT
    assert caplog.messages == ["Song recognition disabled: timed_out"]
    runtime.close()
    release.assert_called_once_with()


def test_caller_timeout_releases_isolated_child(suggest_config: RuntimeConfig) -> None:
    fake = Fake("block")
    limits = IsolationLimits(
        load_timeout_seconds=0.5, inference_timeout_seconds=5, shutdown_grace_seconds=0.1
    )
    isolated = IsolatedSongRanker(lambda _: fake, limits, start_child=fake.start)
    config = suggest_config.model_copy(update={"window_timeout_seconds": 0.05})
    try:
        runtime = RecognitionRuntime(
            config, verify=FakeBundle().verify, load=isolated.start, release=isolated.close
        )
        ranker = runtime.prepare().ranker
        assert isinstance(ranker, TimedRanker)
        with pytest.raises(RecognitionTimeout):
            ranker.rank(PATH, 2)
        assert fake.entered.is_set()
        assert runtime.status is RuntimeStatus.TIMED_OUT
        assert "terminate" in fake.steps
        assert fake.closes == 1 and not isolated.alive
    finally:
        fake.release.set()
        isolated.close()
        if fake.thread.ident is not None:
            _join_threads([fake.thread])
        _join_threads([t for t in enumerate_threads() if t.name == "song-recognition"])


@pytest.mark.parametrize("with_release", [True, False])
def test_close_releases_once_and_turns_off(suggest_config: RuntimeConfig, with_release: bool) -> None:
    bundle = FakeBundle()
    release = Mock() if with_release else None
    runtime = RecognitionRuntime(suggest_config, verify=bundle.verify, load=bundle.load, release=release)
    assert runtime.prepare().ranker is not None
    report = runtime.report()
    threads = [Thread(target=runtime.close) for _ in range(4)]
    for thread in threads:
        thread.start()
    _join_threads(threads)
    runtime.close()
    assert runtime.prepare() == (None, RecognitionPolicy())
    assert runtime.report() == report
    if release is not None:
        release.assert_called_once_with()


def test_release_failure_is_logged_by_class_name(
    suggest_config: RuntimeConfig, caplog: pytest.LogCaptureFixture
) -> None:
    bundle = FakeBundle()
    release = Mock(side_effect=OSError("C:/secret"))
    runtime = RecognitionRuntime(suggest_config, verify=bundle.verify, load=bundle.load, release=release)
    runtime.close()
    runtime.close()
    assert runtime.prepare() == (None, RecognitionPolicy())
    assert not bundle.load_calls
    assert runtime.status is RuntimeStatus.PENDING
    release.assert_called_once_with()
    assert caplog.messages == ["Song recognition release failed: OSError"]
    assert "secret" not in caplog.text
