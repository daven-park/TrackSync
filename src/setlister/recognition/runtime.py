from __future__ import annotations

import logging
import time
from collections.abc import Callable
from enum import StrEnum
from pathlib import Path
from threading import Lock
from typing import NamedTuple

from pydantic import BaseModel, ConfigDict, Field

from setlister.recognition.candidates import RecognitionMode, RecognitionPolicy, SongRanker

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
    ) -> None:
        self._config = config
        self._verify = verify
        self._load = load
        self._clock = clock
        self._memory_bytes = memory_bytes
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
            if self.status is RuntimeStatus.PENDING:
                bundle = self._config.bundle
                assert bundle is not None
                self._prepare_bundle(bundle)
            return self._prepared

    def report(self) -> RuntimeReport:
        return self._report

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
                ranker, RecognitionPolicy(mode=RecognitionMode.SUGGEST, top_k=self._config.top_k)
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
