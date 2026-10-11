import pytest
from sqlalchemy.orm import Session, sessionmaker

from setlister.db.database import Base, make_engine
from setlister.db.models import SegmentLabel, SegmentRecord, SourceRecord, UserRecord
from setlister.segmentation.spans import SegmentSpan
from setlister.segmentation.store import list_segments, merge_stored_segments, replace_chunk_segments

pytestmark = pytest.mark.unit


def span(
    start: float,
    end: float,
    label: SegmentLabel = SegmentLabel.SINGING,
    confidence: float | None = 0.8,
    model: str = "fake@1",
) -> SegmentSpan:
    return SegmentSpan(start=start, end=end, label=label, confidence=confidence, model=model)


@pytest.fixture
def db():
    engine = make_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    with sessionmaker(bind=engine, autoflush=False)() as session:  # the app's setting
        user = UserRecord(google_sub="sub-1", email="a@example.com")
        session.add(user)
        session.commit()
        sources = [SourceRecord(user_id=user.id, status="segmenting") for _ in range(2)]
        session.add_all(sources)
        session.commit()
        yield session, sources[0].id, sources[1].id


def rows(session: Session, source_id: int) -> list[tuple[int | None, float, float]]:
    return [(r.chunk_index, r.start_time, r.end_time) for r in list_segments(session, source_id)]


def test_replace_chunk_segments_replaces_only_that_chunks_rows(db) -> None:
    session, source_id, other_source_id = db
    replace_chunk_segments(session, source_id, 0, [span(500, 615), span(10, 20)])
    # Chunk 1 starts at 600 and overlaps chunk 0 by 15 seconds: by time alone the rows cannot be told apart.
    replace_chunk_segments(session, source_id, 1, [span(600, 650)])
    replace_chunk_segments(session, source_id, 1, [span(600, 700)])  # again, before any commit
    replace_chunk_segments(session, other_source_id, 0, [span(1, 2)])
    session.add(
        SegmentRecord(
            source_id=source_id,
            chunk_index=None,
            start_time=900,
            end_time=950,
            label=SegmentLabel.TALK,
            confidence=None,
            model="fake@1",
        )
    )
    session.commit()

    replace_chunk_segments(session, source_id, 0, [span(505, 610, SegmentLabel.HUMMING, None, "other@2")])
    session.commit()

    assert rows(session, source_id) == [(0, 505, 610), (1, 600, 700), (None, 900, 950)]
    stored = list_segments(session, source_id)[0]
    assert (stored.label, stored.confidence, stored.model) == (SegmentLabel.HUMMING, None, "other@2")
    assert rows(session, other_source_id) == [(0, 1, 2)]

    replace_chunk_segments(session, source_id, 1, [])
    session.commit()

    assert rows(session, source_id) == [(0, 505, 610), (None, 900, 950)]


def test_merge_stored_segments_replaces_rows_with_the_merged_result(db) -> None:
    session, source_id, other_source_id = db
    # One song, heard by two chunks across their 15 second overlap, plus a later one and some talk.
    replace_chunk_segments(
        session, source_id, 0, [span(500, 615, confidence=0.6), span(10, 20, SegmentLabel.TALK, None)]
    )
    replace_chunk_segments(session, source_id, 1, [span(600, 700, confidence=0.9), span(900, 950)])
    replace_chunk_segments(session, other_source_id, 0, [span(1, 2)])
    session.commit()

    merged = merge_stored_segments(session, source_id)
    session.commit()

    assert [(s.start, s.end, s.label) for s in merged] == [
        (10, 20, SegmentLabel.TALK),
        (500, 700, SegmentLabel.SINGING),
        (900, 950, SegmentLabel.SINGING),
    ]
    assert merged[1].confidence == pytest.approx((115 * 0.6 + 100 * 0.9) / 215)
    # The rows are now the merged result and belong to no single chunk any more.
    assert rows(session, source_id) == [(None, 10, 20), (None, 500, 700), (None, 900, 950)]
    assert rows(session, other_source_id) == [(0, 1, 2)]

    # Merging what is already merged changes nothing, so finalizing twice cannot multiply segments.
    assert merge_stored_segments(session, source_id) == merged
    session.commit()
    assert rows(session, source_id) == [(None, 10, 20), (None, 500, 700), (None, 900, 950)]
    assert merge_stored_segments(session, 999) == []
