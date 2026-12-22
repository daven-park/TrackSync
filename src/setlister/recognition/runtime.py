from __future__ import annotations

import logging
import time
from collections.abc import Callable
from enum import StrEnum
from pathlib import Path
from threading import Event, Lock, Thread
from typing import NamedTuple, Never

from pydantic import BaseModel, ConfigDict, Field

from setlister.recognition.candidates import RankedSong, RecognitionMode, RecognitionPolicy, SongRanker

logger = logging.getLogger(__name__)


class RuntimeStatus(StrEnum):
    OFF = "off"
    RIGHTS_UNCONFIRMED = "rights_unconfirmed"
    BUNDLE_MISSING = "bundle_missing"
    PENDING = "pending"
    BUNDLE_INVALID = "bundle_invalid"
    LOAD_FAILED = "load_failed"
    READY = "ready"
    TIMED_OUT = "timed_out"


class RuntimeConfig(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    mode: RecognitionMode = RecognitionMode.OFF
    bundle: Path | None = None
    checkpoint_rights_confirmed: bool = False
    catalog_rights_confirmed: bool = False
    top_k: int = Field(default=3, ge=1, le=5)
    window_timeout_seconds: float = Field(default=30.0, gt=0, le=300)


class RuntimeReport(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    status: RuntimeStatus
    model: str | None
    load_seconds: float | None
    memory_bytes_after_load: int | None
    failure: str | None


class PreparedRecognition(NamedTuple):
    ranker: SongRanker | None
    policy: RecognitionPolicy


class RecognitionTimeout(Exception):
    pass


class TimedRanker:
    def __init__(self, ranker: SongRanker, wait_seconds: float, on_timeout: Callable[[], None]) -> None:
        self._ranker = ranker
        self._wait_seconds = wait_seconds
        self._on_timeout = on_timeout
        self._slot = Lock()
        self._trip_lock = Lock()
        self._tripped = False
        self._inference_thread: Thread | None = None

    @property
    def model(self) -> str:
        return self._ranker.model

    @property
    def tripped(self) -> bool:
        return self._tripped

    @property
    def inference_running(self) -> bool:
        thread = self._inference_thread
        return thread is not None and thread.is_alive()

    def rank(self, audio: Path, start: float) -> list[RankedSong]:
        if self.tripped:
            self._raise_timeout()
        deadline = time.monotonic() + self._wait_seconds
        if not self._slot.acquire(timeout=max(0.0, deadline - time.monotonic())):
            self._raise_timeout()

        finished = Event()
        completion: tuple[float, list[RankedSong] | BaseException]

        def infer() -> None:
            nonlocal completion
            result: list[RankedSong] | BaseException
            try:
                try:
                    result = self._ranker.rank(audio, start)
                except BaseException as error:
                    result = error
                completion = time.monotonic(), result
                finished.set()
            finally:
                self._slot.release()

        try:
            self._start_inference(infer, deadline)
        except BaseException:
            self._slot.release()
            raise

        if not finished.wait(timeout=max(0.0, deadline - time.monotonic())):
            self._raise_timeout()
        completed_at, result = completion
        # The event can already be set when the caller resumes after its deadline.
        if completed_at > deadline or isinstance(result, RecognitionTimeout):
            self._raise_timeout()
        if isinstance(result, BaseException):
            raise result
        return result

    def _start_inference(self, infer: Callable[[], None], deadline: float) -> None:
        with self._trip_lock:
            if not self._tripped and time.monotonic() < deadline:
                thread = Thread(target=infer, daemon=True, name="song-recognition")
                self._inference_thread = thread
                thread.start()
                return
        self._raise_timeout()

    def _raise_timeout(self) -> Never:
        with self._trip_lock:
            if not self._tripped:
                self._tripped = True
                self._on_timeout()
        raise RecognitionTimeout


def _initial_status(config: RuntimeConfig) -> RuntimeStatus:
    if config.mode is RecognitionMode.OFF:
        return RuntimeStatus.OFF
    if not (config.checkpoint_rights_confirmed and config.catalog_rights_confirmed):
        return RuntimeStatus.RIGHTS_UNCONFIRMED
    try:
        if config.bundle is not None and config.bundle.is_dir():
            return RuntimeStatus.PENDING
    except OSError:
        return RuntimeStatus.BUNDLE_MISSING
    return RuntimeStatus.BUNDLE_MISSING


def _measure[T](read: Callable[[], T]) -> T | None:
    try:
        return read()
    except Exception:
        return None


class RecognitionRuntime:
    def __init__(
        self,
        config: RuntimeConfig,
        *,
        verify: Callable[[Path], None],
        load: Callable[[Path], SongRanker],
        clock: Callable[[], float] = time.perf_counter,
        memory_bytes: Callable[[], int | None] | None = None,
        release: Callable[[], None] | None = None,
    ) -> None:
        self._config = config
        self._verify = verify
        self._load = load
        self._clock = clock
        self._memory_bytes = memory_bytes
        self._release = release
        self._release_lock = Lock()
        self._closed = False
        self._lock = Lock()
        self._prepared = PreparedRecognition(None, RecognitionPolicy(top_k=config.top_k))
        status = _initial_status(config)
        self._report = RuntimeReport(
            status=status, model=None, load_seconds=None, memory_bytes_after_load=None, failure=None
        )
        if status in (RuntimeStatus.RIGHTS_UNCONFIRMED, RuntimeStatus.BUNDLE_MISSING):
            logger.warning("Song recognition disabled: %s", status.value)

    @property
    def status(self) -> RuntimeStatus:
        return self._report.status

    def prepare(self) -> PreparedRecognition:
        with self._lock:
            if not self._closed and self.status is RuntimeStatus.PENDING:
                bundle = self._config.bundle
                assert bundle is not None
                self._prepare_bundle(bundle)
            return self._prepared

    def report(self) -> RuntimeReport:
        return self._report

    def close(self) -> None:
        with self._lock:
            self._closed = True
            self._prepared = PreparedRecognition(None, RecognitionPolicy(top_k=self._config.top_k))
        self._release_once()

    def _release_once(self) -> None:
        with self._release_lock:
            release, self._release = self._release, None
        if release is not None:
            try:
                release()
            except Exception as error:
                logger.warning("Song recognition release failed: %s", type(error).__name__)

    def _prepare_bundle(self, bundle: Path) -> None:
        started = _measure(self._clock)
        status = RuntimeStatus.BUNDLE_INVALID
        failure = model = None
        try:
            self._verify(bundle)
            status = RuntimeStatus.LOAD_FAILED
            ranker = self._load(bundle)
            model = ranker.model
        except Exception as error:
            failure = type(error).__name__
        else:
            status = RuntimeStatus.READY
            self._prepared = PreparedRecognition(
                TimedRanker(ranker, self._config.window_timeout_seconds, self._disable_after_timeout),
                RecognitionPolicy(mode=RecognitionMode.SUGGEST, top_k=self._config.top_k),
            )

        finished = _measure(self._clock)
        load_seconds = finished - started if started is not None and finished is not None else None
        memory_bytes = None
        if status is RuntimeStatus.READY and self._memory_bytes is not None:
            memory_bytes = _measure(self._memory_bytes)
        self._report = RuntimeReport(
            status=status,
            model=model,
            load_seconds=load_seconds,
            memory_bytes_after_load=memory_bytes,
            failure=failure,
        )
        if failure is not None:
            logger.warning("Song recognition disabled: %s", status.value)

    def _disable_after_timeout(self) -> None:
        with self._lock:
            self._prepared = PreparedRecognition(None, RecognitionPolicy(top_k=self._config.top_k))
            self._report = self._report.model_copy(update={"status": RuntimeStatus.TIMED_OUT})
        logger.warning("Song recognition disabled: %s", RuntimeStatus.TIMED_OUT.value)
        self._release_once()
