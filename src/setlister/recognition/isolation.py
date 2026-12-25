from __future__ import annotations

import logging
import multiprocessing
import os
import sys
import time
from collections.abc import Callable
from contextlib import suppress
from multiprocessing.connection import Connection, wait
from multiprocessing.process import BaseProcess
from pathlib import Path
from threading import Lock, Thread
from typing import Annotated, Literal, Protocol, cast

from pydantic import BaseModel, ConfigDict, Field, TypeAdapter, ValidationError

from setlister.recognition.candidates import RankedSong, SongRanker
from setlister.recognition.runtime import RecognitionTimeout

logger = logging.getLogger(__name__)


class IsolationLimits(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    load_timeout_seconds: float = Field(default=120.0, gt=0, le=900)  # spawn + import + load + Ready
    inference_timeout_seconds: float = Field(default=20.0, gt=0, le=300)  # 요청 하나의 왕복
    shutdown_grace_seconds: float = Field(default=5.0, gt=0, le=30)  # 종료 단계마다
    max_message_bytes: int = Field(default=65_536, ge=1_024, le=1_048_576)  # 한 방향 메시지 하나


class IsolatedRankerError(Exception):
    pass  # 인자는 고정 토큰 또는 예외 클래스 이름 하나뿐이다


class ChildProcess(Protocol):  # 표준 SpawnProcess의 모양. 가짜는 테스트에만 있다
    @property
    def exitcode(self) -> int | None: ...  # pragma: no cover
    def is_alive(self) -> bool: ...  # pragma: no cover
    def join(self, timeout: float | None = None) -> None: ...  # pragma: no cover
    def terminate(self) -> None: ...  # pragma: no cover
    def kill(self) -> None: ...  # pragma: no cover
    def close(self) -> None: ...  # pragma: no cover


type RankerLoader = Callable[[Path], SongRanker]
type ChildStarter = Callable[[Connection, RankerLoader, Path, int], ChildProcess]


class _Message(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class _Rank(_Message):
    kind: Literal["rank"] = "rank"
    audio: str
    start: float


class _Stop(_Message):
    kind: Literal["stop"] = "stop"


class _Ready(_Message):
    kind: Literal["ready"] = "ready"
    model: str


class _Ranked(_Message):
    kind: Literal["ranked"] = "ranked"
    songs: list[RankedSong]


class _Failed(_Message):
    kind: Literal["failed"] = "failed"
    error: str = Field(max_length=100, pattern=r"^[A-Za-z_][A-Za-z_0-9]*$")


type _Reply = _Ready | _Ranked | _Failed
_request: TypeAdapter[_Rank | _Stop] = TypeAdapter(Annotated[_Rank | _Stop, Field(discriminator="kind")])
_reply: TypeAdapter[_Reply] = TypeAdapter(Annotated[_Reply, Field(discriminator="kind")])


def spawn_child(conn: Connection, load: RankerLoader, bundle: Path, max_message_bytes: int) -> ChildProcess:
    process = multiprocessing.get_context("spawn").Process(
        target=child_main,
        args=(conn, load, bundle, max_message_bytes),
        name="song-recognition-worker",
        daemon=True,
    )
    process.start()
    return process


def watch_parent(sentinel: int | Connection, exit_process: Callable[[int], object]) -> Thread:
    def watch() -> None:
        wait([sentinel])
        exit_process(70)

    thread = Thread(target=watch, name="song-recognition-parent-watch", daemon=True)
    thread.start()
    return thread


def child_main(
    conn: Connection,
    load: RankerLoader,
    bundle: Path,
    max_message_bytes: int,
    *,
    parent: Callable[[], BaseProcess | None] = multiprocessing.parent_process,
    exit_process: Callable[[int], object] = os._exit,
) -> None:
    def send(reply: _Reply) -> None:
        data = reply.model_dump_json().encode()
        if len(data) > max_message_bytes:
            data = _Failed(error="reply_too_large").model_dump_json().encode()
        conn.send_bytes(data)

    with conn, suppress(EOFError, OSError, ValidationError):
        owner = parent()
        if owner is not None:
            watch_parent(owner.sentinel, exit_process)
        try:
            ranker = load(bundle)
            ready = _Ready(model=ranker.model)
        except Exception as exc:
            send(_Failed(error=type(exc).__name__))
            return
        send(ready)
        while True:
            request = _request.validate_json(conn.recv_bytes(max_message_bytes))
            if isinstance(request, _Stop):
                return
            try:
                songs = ranker.rank(Path(request.audio), request.start)
            except Exception as exc:
                send(_Failed(error=type(exc).__name__))
            else:
                send(_Ranked(songs=songs))


class IsolatedSongRanker:
    def __init__(
        self,
        load: RankerLoader,
        limits: IsolationLimits | None = None,
        *,
        start_child: ChildStarter = spawn_child,
    ) -> None:
        self._load = load
        self._limits = limits or IsolationLimits()
        self._start_child = start_child
        self._state = Lock()
        self._call_lock = Lock()
        self._started = False
        self._closed = False
        self._model: str | None = None
        self._process: ChildProcess | None = None
        self._conn: Connection

    @property
    def model(self) -> str:
        if self._model is None:
            raise IsolatedRankerError("closed")
        return self._model

    @property
    def alive(self) -> bool:
        with self._state:
            return not self._closed and self._process is not None and self._process.is_alive()

    def start(self, bundle: Path) -> IsolatedSongRanker:
        deadline = time.monotonic() + self._limits.load_timeout_seconds
        with self._state:
            if self._started:
                raise IsolatedRankerError("already_started")
            if self._closed:
                raise IsolatedRankerError("closed")
            self._started = True
            self._call_lock.acquire(timeout=0)
        try:
            try:
                endpoints = multiprocessing.get_context("spawn").Pipe()
                # Only Windows returns PipeConnection handles for the same byte protocol.
                if sys.platform == "win32":
                    local, remote = cast(tuple[Connection, Connection], endpoints)
                else:
                    local, remote = endpoints
                self._conn = local
                with remote:
                    process = self._start_child(remote, self._load, bundle, self._limits.max_message_bytes)
            except Exception as exc:
                raise IsolatedRankerError(type(exc).__name__) from None
            with self._state:
                self._process = process
                cancelled = self._closed
            if cancelled:
                self._shutdown(process, False)
                raise IsolatedRankerError("closed")
            reply = self._receive(deadline)
            if isinstance(reply, _Failed):
                raise IsolatedRankerError(reply.error)
            if not isinstance(reply, _Ready):
                raise IsolatedRankerError("invalid_message")
            self._model = reply.model
            return self
        except (RecognitionTimeout, IsolatedRankerError) as exc:
            self._stop(str(exc) or "RecognitionTimeout")
            raise
        finally:
            self._release()

    def _receive(self, deadline: float) -> _Reply:
        try:
            remaining = deadline - time.monotonic()
            if remaining <= 0 or not self._conn.poll(remaining):
                raise RecognitionTimeout
            return _reply.validate_json(self._conn.recv_bytes(self._limits.max_message_bytes))
        except (EOFError, OSError):
            raise IsolatedRankerError("child_lost") from None
        except ValidationError:
            raise IsolatedRankerError("invalid_message") from None

    def _release(self) -> None:
        with self._state:
            if self._closed and hasattr(self, "_conn"):
                self._conn.close()
            self._call_lock.release()

    def rank(self, audio: Path, start: float) -> list[RankedSong]:
        deadline = time.monotonic() + self._limits.inference_timeout_seconds
        if self._closed or self._model is None:
            raise IsolatedRankerError("closed")
        if not self._call_lock.acquire(timeout=max(0, deadline - time.monotonic())):
            self._stop("RecognitionTimeout")
            raise RecognitionTimeout
        try:
            if self._closed:
                raise IsolatedRankerError("closed")
            data = _Rank(audio=str(audio), start=start).model_dump_json().encode()
            if len(data) > self._limits.max_message_bytes:
                raise IsolatedRankerError("invalid_message")
            try:
                self._conn.send_bytes(data)
            except OSError:
                raise IsolatedRankerError("child_lost") from None
            reply = self._receive(deadline)
            if isinstance(reply, _Ready):
                raise IsolatedRankerError("invalid_message")
        except (RecognitionTimeout, IsolatedRankerError) as exc:
            self._stop(str(exc) or "RecognitionTimeout")
            raise
        finally:
            self._release()
        if isinstance(reply, _Failed):
            raise IsolatedRankerError(reply.error)
        return reply.songs

    def close(self) -> None:
        self._stop(None)

    def _stop(self, reason: str | None) -> None:
        with self._state:
            if self._closed:
                return
            self._closed = True
            process = self._process
        if reason:
            logger.warning("Song recognition worker stopped: %s", reason)
        if process is None:
            return
        idle = self._call_lock.acquire(timeout=0)
        try:
            self._shutdown(process, idle and reason is None)
        finally:
            if idle:
                self._release()

    def _shutdown(self, process: ChildProcess, graceful: bool) -> None:
        grace = self._limits.shutdown_grace_seconds
        if graceful and process.is_alive():
            with suppress(OSError):
                self._conn.send_bytes(_Stop().model_dump_json().encode())
            process.join(timeout=grace)
        for action in (process.terminate, process.kill):
            if process.is_alive():
                with suppress(OSError):
                    action()
                process.join(timeout=grace)
        if process.is_alive():
            logger.warning("Song recognition worker did not exit")
        else:
            with suppress(ValueError):
                process.close()
