"""Own the shared tracking outbox and HTTP client."""

import logging
import math
import threading
import time
from collections.abc import Callable, Mapping
from pathlib import Path

import httpx
from sqlalchemy import Engine
from sqlalchemy.exc import SQLAlchemyError

from setlister.tracking.config import TrackingConfigError, load_tracking_config
from setlister.tracking.outbox import OutboxError, TrackingOutbox, ensure_outbox_schema, make_outbox_engine
from setlister.tracking.recorder import OutboxRecorder
from setlister.tracking.rest import MlflowRestClient, build_http_client
from setlister.tracking.sender import OutboxSender, PassResult
from setlister.tracking.uploader import SpoolArtifactUploader

_logger = logging.getLogger("setlister.tracking")
DRAIN_INTERVAL_SECONDS = 10.0
DRAIN_LIMIT = 20
STOP_JOIN_SECONDS = 10.0
SENDER_THREAD_NAME = "setlister-tracking-sender"

OUTBOX_PATH_ENV = "SETLISTER_TRACKING_OUTBOX_PATH"
DEFAULT_OUTBOX_DIRNAME = "tracking"
DEFAULT_OUTBOX_FILENAME = "outbox.db"


class TrackingLifecycleError(Exception):
    """Tracking storage could not be configured safely."""


def resolve_outbox_path(environ: Mapping[str, str], *, data_root: Path) -> Path:
    root = data_root.resolve()
    configured = environ.get(OUTBOX_PATH_ENV)
    if configured:
        path = Path(configured)
        if not path.is_absolute():
            raise TrackingLifecycleError("tracking outbox path must be absolute") from None
    else:
        path = root.parent / DEFAULT_OUTBOX_DIRNAME / DEFAULT_OUTBOX_FILENAME
        if path.is_relative_to(root):
            raise TrackingLifecycleError("tracking outbox path must be outside the audio data root") from None
        try:
            path.parent.mkdir(exist_ok=True)
        except OSError:
            raise TrackingLifecycleError("tracking outbox directory could not be created") from None

    resolved = path.resolve()
    if resolved.is_relative_to(root):
        raise TrackingLifecycleError("tracking outbox path must be outside the audio data root") from None
    return resolved


def wall_clock_ms() -> int:
    return time.time_ns() // 1_000_000


def _validate_options(interval_seconds: float, drain_limit: int, join_seconds: float) -> None:
    if not all(math.isfinite(value) and value > 0 for value in (interval_seconds, join_seconds)):
        raise ValueError("tracking runtime intervals must be positive and finite")
    if isinstance(drain_limit, bool) or drain_limit < 1:
        raise ValueError("tracking drain limit must be a positive integer")


def _release(action: Callable[[], None], *, warn: bool) -> None:
    try:
        action()
    except Exception as exc:
        if warn:
            _logger.warning("tracking cleanup failed: %s", type(exc).__name__)


class TrackingRuntime:
    def __init__(
        self,
        *,
        engine: Engine,
        http: httpx.Client,
        recorder: OutboxRecorder,
        sender: OutboxSender,
        interval_seconds: float = DRAIN_INTERVAL_SECONDS,
        drain_limit: int = DRAIN_LIMIT,
        join_seconds: float = STOP_JOIN_SECONDS,
    ) -> None:
        _validate_options(interval_seconds, drain_limit, join_seconds)
        self._engine = engine
        self._http = http
        self._recorder = recorder
        self._sender = sender
        self._interval_seconds = interval_seconds
        self._drain_limit = drain_limit
        self._join_seconds = join_seconds
        self._closed = False
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._run, name=SENDER_THREAD_NAME, daemon=True)

    @property
    def recorder(self) -> OutboxRecorder:
        return self._recorder

    @property
    def running(self) -> bool:
        return self._thread.is_alive()

    @property
    def closed(self) -> bool:
        return self._closed

    def start(self) -> None:
        if self._closed:
            raise RuntimeError("tracking runtime is closed")
        if self._thread.ident is None:
            self._thread.start()

    def _run(self) -> None:
        while True:
            self._cycle()
            if self._stop.wait(self._interval_seconds):
                return

    def _cycle(self) -> None:
        for _ in range(self._drain_limit):
            if self._stop.is_set():
                return
            try:
                result = self._sender.run_once()
            except Exception as exc:
                _logger.warning("tracking sender pass failed: %s", type(exc).__name__)
                continue
            if result == PassResult.IDLE:
                return

    def close(self, *, join_seconds: float | None = None) -> bool:
        if join_seconds is not None:
            _validate_options(self._interval_seconds, self._drain_limit, join_seconds)
        if not self._closed:
            self._stop.set()
            if self._thread.ident is not None:
                self._thread.join(self._join_seconds if join_seconds is None else join_seconds)
                if self.running:
                    _logger.warning("tracking sender still running at shutdown")
                    return False
            _release(self._http.close, warn=True)
            _release(self._engine.dispose, warn=True)
            self._closed = True
        return True


def open_tracking_runtime(
    environ: Mapping[str, str],
    *,
    data_root: Path,
    transport: httpx.BaseTransport | None = None,
    clock_ms: Callable[[], int] = wall_clock_ms,
    artifact_uploads: bool = False,
    interval_seconds: float = DRAIN_INTERVAL_SECONDS,
    drain_limit: int = DRAIN_LIMIT,
    join_seconds: float = STOP_JOIN_SECONDS,
) -> TrackingRuntime | None:
    _validate_options(interval_seconds, drain_limit, join_seconds)
    try:
        config = load_tracking_config(environ)
        if config is None:
            return None
        path = resolve_outbox_path(environ, data_root=data_root)
    except (TrackingConfigError, TrackingLifecycleError) as exc:
        _logger.warning("tracking disabled: %s", exc)
        return None

    engine = None
    http = None
    try:
        engine = make_outbox_engine(path)
        ensure_outbox_schema(engine)
    except (OutboxError, SQLAlchemyError, OSError) as exc:
        failure = type(exc).__name__
    else:
        try:
            http = build_http_client(config.timeout_seconds, transport)
            outbox = TrackingOutbox(engine)
            recorder = OutboxRecorder(outbox, salt=config.salt)
            client = MlflowRestClient(config.uri, http)
            upload = SpoolArtifactUploader(outbox, client) if artifact_uploads else None
            sender = OutboxSender(
                outbox,
                client,
                experiment=config.experiment,
                clock_ms=clock_ms,
                upload_artifacts=upload,
            )
            runtime = TrackingRuntime(
                engine=engine,
                http=http,
                recorder=recorder,
                sender=sender,
                interval_seconds=interval_seconds,
                drain_limit=drain_limit,
                join_seconds=join_seconds,
            )
        except Exception as exc:
            failure = type(exc).__name__
        else:
            _logger.info("tracking enabled")
            return runtime

    if http is not None:
        _release(http.close, warn=False)
    if engine is not None:
        _release(engine.dispose, warn=False)
    _logger.warning("tracking disabled: %s", failure)
    return None
