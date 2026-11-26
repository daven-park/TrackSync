"""Track storage and ordering (specs/012 T1)."""

import pytest
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker

from setlister.db.database import Base, make_engine
from setlister.db.models import (
    CorrectionAction,
    SegmentLabel,
    SourceRecord,
    SourceStatus,
    TrackCorrectionRecord,
    TrackKind,
    TrackMethod,
    TrackRecord,
    UserRecord,
)
from setlister.segmentation.spans import SegmentSpan
from setlister.tracklist.schemas import TrackCreate, TrackUpdate
from setlister.tracklist.service import (
    add_track,
    delete_track,
    list_tracks,
    replace_candidate_tracks,
    update_track,
)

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


def _singing(start: float, end: float, confidence: float | None = 0.8) -> SegmentSpan:
    return SegmentSpan(
        start=start, end=end, label=SegmentLabel.SINGING, confidence=confidence, model="fake@1"
    )


def _candidate(source_id: int, start_time: float, end_time: float) -> TrackRecord:
    return TrackRecord(
        source_id=source_id, start_time=start_time, end_time=end_time, method=TrackMethod.SEGMENT
    )


def _summary(tracks):
    return [(t.start_time, t.end_time, t.title, t.method, t.confidence) for t in tracks]


def test_replace_candidate_tracks_creates_untitled_segment_tracks(session):
    mine, other = session.query(SourceRecord).order_by(SourceRecord.id).all()
    session.add_all([_candidate(mine.id, 1.0, 2.0), _candidate(other.id, 5.0, 6.0)])
    session.commit()

    replace_candidate_tracks(
        session, mine.id, [_singing(872.0, 1094.5, 0.91), _singing(2000.0, 2100.0, None)]
    )
    session.commit()

    assert _summary(list_tracks(session, mine.id)) == [
        (872.0, 1094.5, None, TrackMethod.SEGMENT, 0.91),
        (2000.0, 2100.0, None, TrackMethod.SEGMENT, None),
    ]
    assert list_tracks(session, mine.id)[0].artist is None
    assert _summary(list_tracks(session, other.id)) == [(5.0, 6.0, None, TrackMethod.SEGMENT, None)]


def test_replace_candidate_tracks_keeps_titled_tracks_and_skips_their_spans(session):
    mine = session.query(SourceRecord).order_by(SourceRecord.id).first()
    named = _candidate(mine.id, 100.0, 200.0)
    named.title = "사건의 지평선"  # a candidate the user gave a name
    manual = _track(mine.id, 505.0, "손으로 넣은 곡")
    session.add_all([named, manual, _candidate(mine.id, 300.0, 400.0)])
    session.commit()

    spans = [_singing(100.0, 200.0), _singing(300.0, 400.0), _singing(500.0, 600.0), _singing(700.0, 800.0)]
    replace_candidate_tracks(session, mine.id, spans)
    session.commit()
    replace_candidate_tracks(session, mine.id, spans)  # again: nothing multiplies
    session.commit()

    tracks = list_tracks(session, mine.id)
    assert [(t.start_time, t.title) for t in tracks] == [
        (100.0, "사건의 지평선"),
        (300.0, None),
        (505.0, "손으로 넣은 곡"),
        (700.0, None),
    ]
    assert tracks[0].id == named.id  # the user's track is the same row, not a copy


@pytest.mark.parametrize(
    ("start", "end", "skipped"),
    [
        (50.0, 100.0, False),  # ends where the span starts: touching is not overlapping
        (200.0, 250.0, False),  # starts where the span ends
        (50.0, 150.0, True),  # overlaps the front
        (150.0, 250.0, True),  # overlaps the back
        (120.0, 130.0, True),  # inside
        (90.0, 210.0, True),  # around
        (100.0, None, True),  # no end: its start is the span's first second
        (199.9, None, True),
        (200.0, None, False),  # no end, starting where the span ends
        (99.9, None, False),
    ],
)
def test_replace_candidate_tracks_overlap_rules(session, start, end, skipped):
    mine = session.query(SourceRecord).order_by(SourceRecord.id).first()
    session.add(
        TrackRecord(
            source_id=mine.id, start_time=start, end_time=end, title="named", method=TrackMethod.MANUAL
        )
    )
    session.commit()

    replace_candidate_tracks(session, mine.id, [_singing(100.0, 200.0)])

    candidates = [t for t in list_tracks(session, mine.id) if t.title is None]
    assert len(candidates) == (0 if skipped else 1)


def test_track_correction_record_persists(session):
    mine = session.query(SourceRecord).order_by(SourceRecord.id).first()
    before = {"start_time": 872.0, "end_time": 1094.5, "title": None, "artist": None, "confidence": 0.91}
    session.add(
        TrackCorrectionRecord(
            track_id=None,
            source_id=mine.id,
            user_id=mine.user_id,
            action=CorrectionAction.DELETE,
            before_json={**before, "method": "segment"},
        )
    )
    session.commit()
    session.expire_all()

    stored = session.query(TrackCorrectionRecord).one()
    assert stored.track_id is None
    assert (stored.source_id, stored.user_id) == (mine.id, mine.user_id)
    assert stored.action is CorrectionAction.DELETE
    assert stored.before_json == {**before, "method": "segment"}
    assert stored.after_json is None
    assert stored.created_at is not None


def _correction(track: TrackRecord, user_id: int) -> TrackCorrectionRecord:
    """The `update` row `update_track` would leave for this track (these tests ignore the values)."""
    values = {"start_time": 1.0, "end_time": 2.0, "title": None, "artist": None, "confidence": None}
    return TrackCorrectionRecord(
        track_id=track.id,
        source_id=track.source_id,
        user_id=user_id,
        action=CorrectionAction.UPDATE,
        before_json={**values, "method": "segment"},
        after_json={**values, "start_time": 1.5, "method": "segment"},
    )


def test_replacing_candidates_detaches_their_corrections_without_logging_a_delete(session):
    mine = session.query(SourceRecord).order_by(SourceRecord.id).first()
    candidate = _candidate(mine.id, 1.0, 2.0)
    named = _track(mine.id, 500.0, "손으로 넣은 곡")
    session.add_all([candidate, named])
    session.commit()
    session.add_all([_correction(candidate, mine.user_id), _correction(named, mine.user_id)])
    session.commit()

    replace_candidate_tracks(session, mine.id, [_singing(10.0, 20.0)])
    session.commit()

    rows = session.query(TrackCorrectionRecord).order_by(TrackCorrectionRecord.id).all()
    assert [(row.action, row.track_id, row.source_id) for row in rows] == [
        (CorrectionAction.UPDATE, None, mine.id),  # its candidate was replaced; the row stays
        (CorrectionAction.UPDATE, named.id, mine.id),  # the titled track was not touched
    ]


@pytest.mark.parametrize("reused_by", ["regenerated candidate", "new manual track"])
def test_a_reused_track_id_does_not_inherit_old_corrections(session, reused_by):
    """SQLite reuses a deleted row's id (no AUTOINCREMENT); the old correction must not follow it."""
    mine = session.query(SourceRecord).order_by(SourceRecord.id).first()
    user = session.get(UserRecord, mine.user_id)
    candidate = _candidate(mine.id, 100.0, 200.0)
    session.add(candidate)
    session.commit()
    old_id = candidate.id
    update_track(session, mine, candidate, TrackUpdate(startTime=110.0), user)  # time-only: still untitled

    if reused_by == "regenerated candidate":
        replace_candidate_tracks(session, mine.id, [_singing(100.0, 200.0)])  # finalizing again
        session.commit()
        (reused,) = list_tracks(session, mine.id)
    else:
        replace_candidate_tracks(session, mine.id, [])
        session.commit()
        reused = add_track(session, mine, TrackCreate(startTime=300.0, title="손으로 넣은 곡"))

    assert reused.id == old_id  # the premise: the new track took the deleted one's id
    (correction,) = session.query(TrackCorrectionRecord).all()
    assert (correction.track_id, correction.source_id) == (None, mine.id)


@pytest.mark.parametrize("action", [CorrectionAction.UPDATE, CorrectionAction.DELETE])
def test_failing_correction_write_rolls_back_the_track_change(tmp_path, action):
    """A user with no id breaks the correction row's NOT NULL `user_id`; the track change must go with it."""
    engine = make_engine(f"sqlite:///{tmp_path}/tracks.db")
    Base.metadata.create_all(engine)
    session_local = sessionmaker(bind=engine)
    with session_local() as session:
        user = UserRecord(google_sub="sub-1", email="a@example.com")
        session.add(user)
        session.commit()
        source = SourceRecord(user_id=user.id, status=SourceStatus.DONE)
        session.add(source)
        session.commit()
        track = _candidate(source.id, 100.0, 200.0)
        session.add(track)
        session.commit()
        nobody = UserRecord(google_sub="sub-2", email="b@example.com")  # never saved: id is None

        with pytest.raises(IntegrityError):
            if action is CorrectionAction.UPDATE:
                update_track(session, source, track, TrackUpdate(startTime=110.0), nobody)
            else:
                delete_track(session, track, nobody)

    with session_local() as session:
        (stored,) = session.query(TrackRecord).all()
        assert (stored.start_time, stored.end_time) == (100.0, 200.0)
        assert session.query(TrackCorrectionRecord).count() == 0


def test_chapters_do_not_block_song_candidates(session):
    mine = session.query(SourceRecord).order_by(SourceRecord.id).first()
    chapter = _track(mine.id, 110.0, "토크")
    chapter.kind = TrackKind.CHAPTER
    session.add(chapter)
    session.commit()
    chapter_id = chapter.id

    for _ in range(2):
        replace_candidate_tracks(session, mine.id, [_singing(100.0, 200.0)])
        session.commit()
        tracks = list_tracks(session, mine.id)
        assert [(track.kind, track.start_time) for track in tracks] == [
            (TrackKind.SONG, 100.0),
            (TrackKind.CHAPTER, 110.0),
        ]
        assert tracks[1].id == chapter_id
        assert tracks[0].method is TrackMethod.SEGMENT
        assert tracks[0].title is None


def test_suggestions_follow_track_lifetime(session: Session) -> None:
    from setlister.catalog.models import Song
    from setlister.db.models import TrackSuggestionRecord
    from setlister.tracklist.service import list_track_suggestions, save_track_suggestions

    mine, other = session.query(SourceRecord).order_by(SourceRecord.id).all()
    user = session.get_one(UserRecord, mine.user_id)
    [track] = replace_candidate_tracks(session, mine.id, [_singing(1, 40)])
    [outside] = replace_candidate_tracks(session, other.id, [_singing(4, 45)])
    songs = [
        Song(song_id="z", title="First", artist="Artist"),
        Song(song_id="a", title="Second", artist="Another artist"),
    ]
    save_track_suggestions(session, track, songs)
    save_track_suggestions(session, outside, songs[:1])
    session.commit()

    rows = list_track_suggestions(session, mine.id)
    assert list(rows) == [track.id]
    assert [(choice.song_id, choice.title, choice.artist, choice.rank) for choice in rows[track.id]] == [
        ("z", "First", "Artist", 1),
        ("a", "Second", "Another artist", 2),
    ]
    generated_ids = [choice.id for choice in rows[track.id]]

    [replacement] = replace_candidate_tracks(session, mine.id, [_singing(5, 52)])
    assert list_track_suggestions(session, mine.id) == {}
    assert all(session.get(TrackSuggestionRecord, key) is None for key in generated_ids)

    save_track_suggestions(session, replacement, songs)
    session.commit()
    replacement_ids = {choice.id for choice in list_track_suggestions(session, mine.id)[replacement.id]}
    assert replacement_ids.isdisjoint(generated_ids)

    delete_track(session, replacement, user)
    assert all(session.get(TrackSuggestionRecord, key) is None for key in replacement_ids)
    assert len(list_track_suggestions(session, other.id)[outside.id]) == 1
