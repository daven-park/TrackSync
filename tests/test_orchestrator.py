import inspect
import logging
import pickle
from concurrent.futures import Future, ProcessPoolExecutor, ThreadPoolExecutor
from types import TracebackType
from typing import Self
from unittest.mock import MagicMock

import pytest
from sqlalchemy.orm import Session, sessionmaker

from setlister.db.database import Base, make_engine
from setlister.db.models import ChunkRecord, ChunkStatus, SegmentLabel, SourceRecord, UserRecord
from setlister.ingest import orchestrator
from setlister.ingest.orchestrator import CLASSIFIER_ENV, configured_processor, process_chunks, stub_processor
from setlister.segmentation.panns import panns_classifier
from setlister.segmentation.spans import SegmentSpan
from setlister.segmentation.store import list_segments

pytestmark = pytest.mark.unit


@pytest.fixture
def session_and_chunks():
    engine = make_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    session_local = sessionmaker(bind=engine)
    with session_local() as session:
        user = UserRecord(google_sub="sub-1", email="a@example.com")
        session.add(user)
        session.commit()
        source = SourceRecord(user_id=user.id, status="segmenting")
        session.add(source)
        session.commit()

        chunks = []
        for i in range(5):
            chunk = ChunkRecord(
                source_id=source.id,
                chunk_index=i,
                status="pending",
                attempt_count=0,
                audio_path=f"{i}.wav",
                start_time=i * 600.0,
            )
            session.add(chunk)
            chunks.append(chunk)
        session.commit()
        for chunk in chunks:
            session.refresh(chunk)

        yield session, chunks


def test_process_chunks_marks_each_chunk_done_on_success(session_and_chunks):
    session, chunks = session_and_chunks
    processor = MagicMock(return_value=[])

    process_chunks(session, chunks, processor=processor, executor_factory=ThreadPoolExecutor)

    assert processor.call_count == 5
    for chunk in chunks:
        session.refresh(chunk)
        assert chunk.status == "done"


@pytest.mark.parametrize("cancelled", [False, True])
def test_process_chunks_logs_start_each_chunk_and_summary(
    session_and_chunks: tuple[Session, list[ChunkRecord]],
    caplog: pytest.LogCaptureFixture,
    monkeypatch: pytest.MonkeyPatch,
    cancelled: bool,
) -> None:
    session, all_chunks = session_and_chunks
    chunks = all_chunks[:3]
    source_id = chunks[0].source_id
    failure = RuntimeError("fixture classification failed")
    futures = [Future[list[SegmentSpan]]() for _ in chunks]
    pending = iter(futures)
    writes = MagicMock(wraps=orchestrator.replace_chunk_segments)
    original_commit = session.commit

    def commit_after_workers() -> None:
        assert len(caplog.records) == 4
        original_commit()

    commit = MagicMock(side_effect=commit_after_workers)
    monkeypatch.setattr(orchestrator, "replace_chunk_segments", writes)
    monkeypatch.setattr(session, "commit", commit)

    def processor(audio_path: str) -> list[SegmentSpan]:
        if audio_path == chunks[1].audio_path:
            raise failure
        return [span(0, 10)]

    class DeferredExecutor:
        def __enter__(self) -> Self:
            return self

        def submit(
            self, submitted: orchestrator.ChunkProcessor, audio_path: str
        ) -> Future[list[SegmentSpan]]:
            assert submitted is processor
            assert audio_path in {chunk.audio_path for chunk in chunks}
            return next(pending)

        def __exit__(
            self,
            exc_type: type[BaseException] | None,
            exc_value: BaseException | None,
            traceback: TracebackType | None,
        ) -> None:
            assert [record.getMessage() for record in caplog.records] == [
                f"Segmenting source {source_id}: 3 chunks"
            ]
            for index in (2, 1, 0):
                if cancelled and index == 1:
                    assert futures[index].cancel()
                else:
                    try:
                        result = processor(chunks[index].audio_path)
                    except RuntimeError as error:
                        futures[index].set_exception(error)
                    else:
                        futures[index].set_result(result)
                writes.assert_not_called()
                commit.assert_not_called()
                assert all(chunk.status == ChunkStatus.PENDING for chunk in chunks)

    readings = iter([0.0, 1.0, 2.5, 4.0, 5.0])
    with caplog.at_level(logging.INFO, logger="setlister.ingest.orchestrator"):
        process_chunks(
            session,
            chunks,
            processor=processor,
            executor_factory=DeferredExecutor,
            clock=readings.__next__,
        )
    assert [record.getMessage() for record in caplog.records] == [
        f"Segmenting source {source_id}: 3 chunks",
        f"Chunk 2 done for source {source_id} (1/3) after 1.0s",
        f"Chunk 1 failed for source {source_id} (2/3) after 2.5s",
        f"Chunk 0 done for source {source_id} (3/3) after 4.0s",
        f"Segmenting finished for source {source_id}: 2 done, 1 failed in 5.0s",
    ]
    assert [record.levelname for record in caplog.records] == ["INFO", "INFO", "WARNING", "INFO", "INFO"]
    warning = caplog.records[2]
    if cancelled:
        assert warning.exc_info is None
    else:
        assert warning.exc_info is not None and warning.exc_info[1] is failure
    assert all(record.exc_info is None for record in caplog.records if record.levelname == "INFO")
    assert all(chunk.audio_path not in caplog.text for chunk in chunks)
    assert [chunk.status for chunk in chunks] == [ChunkStatus.DONE, ChunkStatus.FAILED, ChunkStatus.DONE]
    assert [call.args[2] for call in writes.call_args_list] == [0, 2]
    commit.assert_called_once_with()


def test_process_chunks_logs_nothing_for_no_chunks(
    session_and_chunks: tuple[Session, list[ChunkRecord]],
    caplog: pytest.LogCaptureFixture,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    session, _ = session_and_chunks
    processor = MagicMock()
    commit = MagicMock(wraps=session.commit)
    monkeypatch.setattr(session, "commit", commit)
    with caplog.at_level(logging.INFO, logger="setlister.ingest.orchestrator"):
        process_chunks(session, [], processor=processor, executor_factory=ThreadPoolExecutor)
    assert not caplog.records
    processor.assert_not_called()
    commit.assert_called_once_with()


def test_process_chunks_records_in_submission_order_after_every_worker_finishes(
    session_and_chunks, monkeypatch
):
    session, chunks = session_and_chunks
    futures = [Future[list[SegmentSpan]]() for _ in range(4)]
    pending = iter(futures)
    writes = MagicMock()
    monkeypatch.setattr(orchestrator, "replace_chunk_segments", writes)

    class ReverseExecutor:
        def __enter__(self):
            return self

        def submit(self, processor, audio_path):
            return next(pending)

        def __exit__(self, exc_type, exc_value, traceback):
            writes.assert_not_called()
            assert all(chunk.status == ChunkStatus.PENDING for chunk in chunks[:4])
            futures[3].set_exception(RuntimeError("classification failed"))
            for future in reversed(futures[:3]):
                future.set_result([])
            writes.assert_not_called()

    process_chunks(session, chunks[:4], executor_factory=ReverseExecutor)

    assert [call.args[2] for call in writes.call_args_list] == [0, 1, 2]
    assert chunks[3].status == ChunkStatus.FAILED


def test_process_chunks_isolates_a_failing_chunk(session_and_chunks):
    session, chunks = session_and_chunks

    def flaky_processor(audio_path: str) -> list[SegmentSpan]:
        if audio_path == "2.wav":
            raise RuntimeError("boom")
        return []

    process_chunks(session, chunks, processor=flaky_processor, executor_factory=ThreadPoolExecutor)

    for chunk in chunks:
        session.refresh(chunk)
        if chunk.audio_path == "2.wav":
            assert chunk.status == "failed"
        else:
            assert chunk.status == "done"


def test_process_chunks_uses_a_stub_processor_by_default(session_and_chunks):
    session, chunks = session_and_chunks

    process_chunks(session, chunks, executor_factory=ThreadPoolExecutor)

    for chunk in chunks:
        session.refresh(chunk)
        assert chunk.status == "done"


def test_process_chunks_defaults_to_a_real_process_pool():
    # Production must actually parallelize across processes -- only tests
    # substitute ThreadPoolExecutor to keep Mock processors picklable-free.
    default = inspect.signature(process_chunks).parameters["executor_factory"].default
    assert default is ProcessPoolExecutor


def span(start: float, end: float, label: SegmentLabel = SegmentLabel.SINGING) -> SegmentSpan:
    return SegmentSpan(start=start, end=end, label=label, confidence=0.9, model="fake@1")


def test_process_chunks_stores_returned_spans_with_chunk_offset(session_and_chunks):
    session, chunks = session_and_chunks
    chunks[4].start_time = None  # a chunk with no recorded start is offset by 0
    spans_by_path = {
        "1.wav": [span(5, 50), span(100, 130, SegmentLabel.TALK)],
        "3.wav": [span(0, 12)],
        "4.wav": [span(7, 9)],
    }

    process_chunks(
        session,
        chunks,
        processor=lambda path: spans_by_path.get(path, []),
        executor_factory=ThreadPoolExecutor,
    )

    stored = [
        (r.chunk_index, r.start_time, r.end_time, r.label, r.model)
        for r in list_segments(session, chunks[0].source_id)
    ]
    assert stored == [
        (4, 7, 9, SegmentLabel.SINGING, "fake@1"),
        (1, 605, 650, SegmentLabel.SINGING, "fake@1"),
        (1, 700, 730, SegmentLabel.TALK, "fake@1"),
        (3, 1800, 1812, SegmentLabel.SINGING, "fake@1"),
    ]
    assert {chunk.status for chunk in chunks} == {"done"}


def test_process_chunks_stores_nothing_for_a_failed_chunk(session_and_chunks):
    session, chunks = session_and_chunks

    def processor(audio_path: str) -> list[SegmentSpan]:
        if audio_path == "2.wav":
            raise RuntimeError("boom")
        return [span(0, 40)]

    process_chunks(session, chunks, processor=processor, executor_factory=ThreadPoolExecutor)

    stored = list_segments(session, chunks[0].source_id)
    assert sorted(r.chunk_index for r in stored) == [0, 1, 3, 4]
    assert chunks[2].status == "failed"


def test_process_chunks_replaces_a_chunks_earlier_segments_when_it_runs_again(session_and_chunks):
    session, chunks = session_and_chunks

    process_chunks(session, chunks, processor=lambda path: [span(0, 40)], executor_factory=ThreadPoolExecutor)
    process_chunks(
        session, chunks[1:3], processor=lambda path: [span(10, 50)], executor_factory=ThreadPoolExecutor
    )

    stored = [(r.chunk_index, r.start_time) for r in list_segments(session, chunks[0].source_id)]
    assert stored == [(0, 0), (1, 610), (2, 1210), (3, 1800), (4, 2400)]


def test_the_stub_processor_is_a_picklable_module_function_that_finds_no_segments():
    assert pickle.loads(pickle.dumps(stub_processor)) is stub_processor
    assert stub_processor("0.wav") == []


@pytest.mark.parametrize(
    ("value", "expected"),
    [(None, panns_classifier), ("panns", panns_classifier), ("stub", stub_processor)],
)
def test_configured_processor_reads_the_classifier_env(monkeypatch, value, expected):
    if value is None:
        monkeypatch.delenv(CLASSIFIER_ENV, raising=False)
    else:
        monkeypatch.setenv(CLASSIFIER_ENV, value)

    assert configured_processor() is expected


def test_configured_processor_rejects_an_unknown_classifier(monkeypatch):
    monkeypatch.setenv(CLASSIFIER_ENV, "other")

    with pytest.raises(
        ValueError, match="SETLISTER_SEGMENT_CLASSIFIER must be 'panns' or 'stub', got 'other'"
    ):
        configured_processor()


def test_chunk_writes_begin_after_parallel_inference(session_and_chunks):
    from sqlalchemy import event

    session, chunks = session_and_chunks
    pool = ThreadPoolExecutor(max_workers=2)
    executor = MagicMock()
    executor.__enter__.return_value = pool
    executor.__exit__.side_effect = lambda *_: pool.shutdown()
    writes = []

    @event.listens_for(session, "do_orm_execute")
    def observe(statement):
        if statement.is_delete:
            writes.append(executor.__exit__.called)

    process_chunks(session, chunks, processor=stub_processor, executor_factory=lambda: executor)
    assert writes == [True] * len(chunks)
