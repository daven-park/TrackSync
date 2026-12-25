import threading
from collections.abc import Callable, Iterator
from concurrent.futures import Executor, Future
from contextlib import contextmanager
from pathlib import Path

import pytest
from analysis_snapshot_fixtures import CREATED as CREATED
from analysis_snapshot_fixtures import SECRET as SECRET
from analysis_snapshot_fixtures import memory_db
from sqlalchemy import Engine
from sqlalchemy.orm import Session
from tracking_payload_fixtures import T0 as T0

from setlister.db.models import Platform, SegmentLabel, SourceRecord, SourceStatus
from setlister.ingest.ffmpeg import Chunk
from setlister.segmentation.spans import SegmentSpan

pytestmark = pytest.mark.unit

YT_WALL = (T0 + 60000, T0 + 120000, T0 + 150000, T0 + 240000, T0 + 270000)
UP_WALL = (T0 + 30000, T0 + 60000, T0 + 80000, T0 + 90000)
MONO = (0, 12_500_000_000, 20_000_000_000, 50_000_000_000)


@contextmanager
def pipeline_db() -> Iterator[tuple[Engine, Session, int]]:
    with memory_db() as db:
        yield db


def add_queued_source(session: Session, user_id: int, platform: Platform) -> int:
    url = f"https://example.com/{SECRET}"
    source = SourceRecord(
        user_id=user_id,
        platform=platform,
        status=SourceStatus.QUEUED,
        title=SECRET,
        channel_name=SECRET,
        source_url=url,
        thumbnail_url=url,
        created_at=CREATED,
        duration_seconds=None,
    )
    session.add(source)
    session.commit()
    return source.id


def ticking(*values: int | Exception) -> Callable[[], int]:
    clock = iter(values)
    lock = threading.Lock()

    def tick() -> int:
        with lock:
            value = next(clock, None)
            if value is None:
                raise AssertionError
            if isinstance(value, Exception):
                raise value
            return value

    return tick


class InlineExecutor(Executor):
    def submit[**P, T](self, fn: Callable[P, T], /, *args: P.args, **kwargs: P.kwargs) -> Future[T]:
        future: Future[T] = Future()
        try:
            future.set_result(fn(*args, **kwargs))
        except Exception as exc:
            future.set_exception(exc)
        return future

    def shutdown(self, wait: bool = True, *, cancel_futures: bool = False) -> None:
        pass


def chunk_plan(tmp_path: Path) -> list[Chunk]:
    return [Chunk(tmp_path / "c0.wav", 0.0, 15.0), Chunk(tmp_path / "c1.wav", 13.0, 25.4)]


def two_chunk_processor(path: str) -> list[SegmentSpan]:
    spans = [(0, 5, 0.3), (8, 15, 0.8)] if Path(path).name == "c0.wav" else [(0, 7, 0.8)]
    return [
        SegmentSpan(start=start, end=end, label=SegmentLabel.SINGING, confidence=confidence, model="panns@1")
        for start, end, confidence in spans
    ]


def failing_second_processor(path: str) -> list[SegmentSpan]:
    if Path(path).name == "c1.wav":
        raise RuntimeError
    return two_chunk_processor(path)
