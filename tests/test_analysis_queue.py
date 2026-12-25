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


def test_third_job_waits_and_runs_after_worker_failure() -> None:
    from setlister.ingest.analysis_queue import analyses, enqueue

    started = threading.Barrier(3)
    release = threading.Event()
    third = threading.Event()

    def occupy() -> None:
        started.wait(timeout=5)
        assert release.wait(5)
        raise ValueError("failed")

    async def run() -> None:
        first = analyses.submit(occupy)
        second = analyses.submit(occupy)
        try:
            started.wait(timeout=5)
            pending = asyncio.create_task(enqueue(third.set))
            await asyncio.sleep(0)
            assert not third.wait(0.1)
        finally:
            release.set()
        await asyncio.wait_for(pending, timeout=5)
        assert third.is_set()
        for future in (first, second):
            with pytest.raises(ValueError, match="failed"):
                future.result(timeout=5)

    asyncio.run(run())
