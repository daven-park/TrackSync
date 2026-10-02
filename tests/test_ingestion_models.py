from collections.abc import Generator

import pytest
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker

from setlister.api.database import Base, make_engine
from setlister.api.models import ChunkRecord, SourceRecord, UserRecord

pytestmark = pytest.mark.unit


@pytest.fixture
def session() -> Generator[Session]:
    engine = make_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    session_local = sessionmaker(bind=engine)
    with session_local() as session:
        yield session


def _make_user(session: Session, google_sub: str) -> UserRecord:
    user = UserRecord(google_sub=google_sub, email=f"{google_sub}@example.com")
    session.add(user)
    session.commit()
    return user


def test_source_record_persists_status(session: Session) -> None:
    user = _make_user(session, "sub-1")

    source = SourceRecord(user_id=user.id, status="queued")
    session.add(source)
    session.commit()

    reloaded = session.get(SourceRecord, source.id)
    assert reloaded is not None
    assert reloaded.status == "queued"
    assert reloaded.user_id == user.id


def test_chunk_record_rejects_duplicate_source_and_index(session: Session) -> None:
    user = _make_user(session, "sub-2")
    source = SourceRecord(user_id=user.id, status="queued")
    session.add(source)
    session.commit()

    session.add(
        ChunkRecord(source_id=source.id, chunk_index=0, status="pending", attempt_count=0, audio_path="a.wav")
    )
    session.commit()

    session.add(
        ChunkRecord(source_id=source.id, chunk_index=0, status="pending", attempt_count=0, audio_path="b.wav")
    )
    with pytest.raises(IntegrityError):
        session.commit()


def test_chunks_for_a_source_can_be_queried_in_index_order(session: Session) -> None:
    user = _make_user(session, "sub-3")
    source = SourceRecord(user_id=user.id, status="queued")
    session.add(source)
    session.commit()

    for index in (2, 0, 1):
        session.add(
            ChunkRecord(
                source_id=source.id,
                chunk_index=index,
                status="pending",
                attempt_count=0,
                audio_path=f"{index}.wav",
            )
        )
    session.commit()

    chunks = session.query(ChunkRecord).filter_by(source_id=source.id).order_by(ChunkRecord.chunk_index).all()
    assert [chunk.chunk_index for chunk in chunks] == [0, 1, 2]


def test_chunk_record_persists_start_and_end_time(session: Session) -> None:
    user = _make_user(session, "sub-4")
    source = SourceRecord(user_id=user.id, status="queued")
    session.add(source)
    session.commit()

    chunk = ChunkRecord(
        source_id=source.id,
        chunk_index=0,
        status="pending",
        attempt_count=0,
        audio_path="0.wav",
        start_time=0.0,
        end_time=615.0,
    )
    session.add(chunk)
    session.commit()

    reloaded = session.query(ChunkRecord).filter_by(source_id=source.id, chunk_index=0).one()
    assert reloaded.start_time == 0.0
    assert reloaded.end_time == 615.0


def test_chunk_record_start_and_end_time_default_to_none(session: Session) -> None:
    user = _make_user(session, "sub-5")
    source = SourceRecord(user_id=user.id, status="queued")
    session.add(source)
    session.commit()

    chunk = ChunkRecord(
        source_id=source.id, chunk_index=0, status="pending", attempt_count=0, audio_path="0.wav"
    )
    session.add(chunk)
    session.commit()

    reloaded = session.query(ChunkRecord).filter_by(source_id=source.id, chunk_index=0).one()
    assert reloaded.start_time is None
    assert reloaded.end_time is None
