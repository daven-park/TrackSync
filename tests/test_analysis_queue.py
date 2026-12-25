import asyncio
import threading

import pytest

from setlister.ingest.analysis_queue import enqueue

pytestmark = pytest.mark.unit


def test_enqueue_runs_the_work_on_the_analysis_pool() -> None:
    calls: list[tuple[str, int, str]] = []

    def work(source_id: int, *, title: str) -> None:
        calls.append((threading.current_thread().name, source_id, title))

    asyncio.run(enqueue(work, 7, title="공연"))
    [(thread, source_id, title)] = calls
    assert thread.startswith("analysis")
    assert (source_id, title) == (7, "공연")


def test_enqueue_propagates_the_work_exception() -> None:
    error = RuntimeError("analysis failed")

    def work() -> None:
        raise error

    with pytest.raises(RuntimeError) as caught:
        asyncio.run(enqueue(work))
    assert caught.value is error
