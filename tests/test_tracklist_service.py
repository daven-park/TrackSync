"""Track storage and ordering (specs/012 T1)."""

import pytest
from sqlalchemy.orm import Session, sessionmaker

from setlister.db.database import Base, make_engine
from setlister.db.models import SourceRecord, SourceStatus, TrackMethod, TrackRecord, UserRecord
from setlister.tracklist.service import list_tracks

pytestmark = pytest.mark.unit


@pytest.fixture
def session() -> Session:
    engine = make_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    with sessionmaker(bind=engine)() as session:
        user = UserRecord(google_sub="sub-1", email="a@example.com")
        session.add(user)
        session.commit()
        session.add_all(SourceRecord(user_id=user.id, status=SourceStatus.DONE) for _ in range(2))
        session.commit()
        yield session


def _track(source_id: int, start_time: float, title: str) -> TrackRecord:
    return TrackRecord(source_id=source_id, start_time=start_time, title=title, method=TrackMethod.MANUAL)


def test_list_tracks_orders_by_start_time_then_id(session):
    mine, other = session.query(SourceRecord).order_by(SourceRecord.id).all()
    session.add_all(
        [
            _track(mine.id, 874.0, "late"),
            _track(mine.id, 10.0, "tie, inserted first"),
            _track(mine.id, 10.0, "tie, inserted second"),
            _track(other.id, 0.0, "someone else's job"),
        ]
    )
    session.commit()

    tracks = list_tracks(session, mine.id)

    assert [track.title for track in tracks] == ["tie, inserted first", "tie, inserted second", "late"]
    assert tracks[0].id < tracks[1].id
    assert tracks[0].method is TrackMethod.MANUAL
    assert (tracks[0].end_time, tracks[0].artist, tracks[0].confidence) == (None, None, None)
    assert tracks[0].created_at is not None
