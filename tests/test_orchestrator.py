import inspect
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from unittest.mock import MagicMock

import pytest
from sqlalchemy.orm import sessionmaker

from setlister.api.database import Base, make_engine
from setlister.api.models import ChunkRecord, SourceRecord, UserRecord
from setlister.ingest.orchestrator import process_chunks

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
                source_id=source.id, chunk_index=i, status="pending", attempt_count=0, audio_path=f"{i}.wav"
            )
            session.add(chunk)
            chunks.append(chunk)
        session.commit()
        for chunk in chunks:
            session.refresh(chunk)

        yield session, chunks


def test_process_chunks_marks_each_chunk_done_on_success(session_and_chunks):
    session, chunks = session_and_chunks
    processor = MagicMock(return_value=None)

    process_chunks(session, chunks, processor=processor, executor_factory=ThreadPoolExecutor)

    assert processor.call_count == 5
    for chunk in chunks:
        session.refresh(chunk)
        assert chunk.status == "done"


def test_process_chunks_isolates_a_failing_chunk(session_and_chunks):
    session, chunks = session_and_chunks

    def flaky_processor(audio_path: str) -> None:
        if audio_path == "2.wav":
            raise RuntimeError("boom")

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
