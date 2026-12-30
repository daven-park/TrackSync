import logging
from collections.abc import Iterator, Sequence
from pathlib import Path

import pytest
from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session

from setlister.catalog.models import Song
from setlister.db.database import Base, make_engine
from setlister.db.models import (
    ChunkRecord,
    ChunkStatus,
    SourceRecord,
    SourceStatus,
    TrackCorrectionRecord,
    TrackMethod,
    TrackRecord,
    UserRecord,
)
from setlister.recognition.candidates import (
    RankedSong,
    RecognitionMode,
    RecognitionPolicy,
    RecognitionStats,
    SkipReason,
    combine_stats,
    recognize_candidates,
)
from setlister.tracklist.service import (
    confirm_track_suggestion,
    list_track_suggestions,
    save_track_suggestions,
)

pytestmark = pytest.mark.unit


class FakeRanker:
    def __init__(self, results: dict[float, list[RankedSong] | RuntimeError]) -> None:
        self.results = results
        self.calls: list[tuple[Path, float]] = []

    @property
    def model(self) -> str:
        return "fixture@1"

    def rank(self, audio: Path, start: float) -> list[RankedSong]:
        self.calls.append((audio, start))
        result = self.results[start]
        if isinstance(result, RuntimeError):
            raise result
        return result


@pytest.fixture
def source_session() -> Iterator[tuple[Session, UserRecord, SourceRecord]]:
    engine = make_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    with Session(engine) as session:
        user = UserRecord(google_sub="local", email="local@example.test")
        session.add(user)
        session.flush()
        source = SourceRecord(user_id=user.id, status=SourceStatus.SEGMENTING)
        session.add(source)
        session.flush()
        yield session, user, source
    engine.dispose()


@pytest.fixture
def audio(tmp_path: Path) -> Path:
    path = tmp_path / "chunk.wav"
    path.touch()
    return path


def _tracks(
    session: Session,
    source: SourceRecord,
    *starts: float,
    ends: Sequence[float | None] | None = None,
) -> list[TrackRecord]:
    tracks = [
        TrackRecord(
            source_id=source.id,
            start_time=start,
            end_time=ends[index] if ends is not None else None,
            method=TrackMethod.SEGMENT,
            confidence=0.42,
        )
        for index, start in enumerate(starts)
    ]
    session.add_all(tracks)
    session.flush()
    return tracks


def _chunks(
    source: SourceRecord, *ranges: tuple[ChunkStatus, float | None, float | None, Path]
) -> list[ChunkRecord]:
    return [
        ChunkRecord(
            source_id=source.id,
            chunk_index=index,
            status=status,
            audio_path=str(path),
            start_time=start,
            end_time=end,
        )
        for index, (status, start, end, path) in enumerate(ranges)
    ]


def _ranked_song(song_id: str, score: float) -> RankedSong:
    song = Song(song_id=song_id, title=f"Song {song_id}", artist=f"Artist {song_id}")
    return RankedSong(song=song, score=score)


def test_default_policy_is_off_and_never_calls_ranker(
    source_session: tuple[Session, UserRecord, SourceRecord], audio: Path
) -> None:
    session, _, source = source_session
    candidates = _tracks(session, source, 10)
    (track,) = candidates
    chunks = _chunks(source, (ChunkStatus.DONE, 0, 30, audio))
    ranker = FakeRanker({10: [_ranked_song("A", 0.9)]})
    default_policy = RecognitionPolicy()

    assert default_policy.mode is RecognitionMode.OFF
    assert default_policy.top_k == 3
    for active_ranker, policy in (
        (ranker, default_policy),
        (None, RecognitionPolicy(mode=RecognitionMode.SUGGEST, top_k=5)),
    ):
        stats = recognize_candidates(session, active_ranker, policy, chunks, candidates)
        assert stats == RecognitionStats(
            mode=RecognitionMode.OFF,
            model=None,
            top_k=policy.top_k,
            candidates=1,
            ranked=0,
            skipped={},
            suggestions_saved=0,
            window_seconds=None,
        )

    assert ranker.calls == []
    assert list_track_suggestions(session, source.id) == {}
    assert track.title is None and track.artist is None
    assert track.method is TrackMethod.SEGMENT and track.confidence == 0.42


@pytest.mark.parametrize("fields", [{"top_k": 0}, {"top_k": 6}, {"mode": "autofill"}, {"unknown": True}])
def test_policy_rejects_out_of_range_k_and_unknown_fields(fields: dict[str, int | str | bool]) -> None:
    with pytest.raises(ValidationError):
        RecognitionPolicy.model_validate(fields)


def test_suggest_saves_distinct_top_k_without_naming(
    source_session: tuple[Session, UserRecord, SourceRecord], audio: Path
) -> None:
    session, _, source = source_session
    candidates = _tracks(session, source, 12)
    (track,) = candidates
    session.commit()
    other_audio = audio.with_name("overlap.wav")
    other_audio.touch()
    chunks = _chunks(source, (ChunkStatus.DONE, 2, 32, audio), (ChunkStatus.DONE, 0, 40, other_audio))
    scores = [("A", 0.9), ("A", 0.8), ("B", 0.7), ("C", 0.4), ("D", 0.3)]
    ranker = FakeRanker({12: [_ranked_song(song_id, score) for song_id, score in scores]})
    policy = RecognitionPolicy(mode=RecognitionMode.SUGGEST, top_k=3)

    stats = recognize_candidates(session, ranker, policy, chunks, candidates)

    assert ranker.calls == [(other_audio, 12.0)]
    assert [(row.rank, row.song_id) for row in list_track_suggestions(session, source.id)[track.id]] == [
        (1, "A"),
        (2, "B"),
        (3, "C"),
    ]
    assert track.title is None and track.artist is None
    assert track.method is TrackMethod.SEGMENT and track.confidence == 0.42
    assert stats.mode is RecognitionMode.SUGGEST
    assert stats.model == ranker.model
    assert stats.top_k == 3
    assert stats.candidates == stats.ranked == 1
    assert stats.skipped == {SkipReason.NO_WINDOW: 0, SkipReason.EMPTY: 0, SkipReason.FAILED: 0}
    assert stats.suggestions_saved == 3
    session.rollback()
    assert list_track_suggestions(session, source.id) == {}


def test_saved_suggestion_confirms_through_existing_path(
    source_session: tuple[Session, UserRecord, SourceRecord], audio: Path
) -> None:
    session, user, source = source_session
    candidates = _tracks(session, source, 10)
    (track,) = candidates
    chunks = _chunks(source, (ChunkStatus.DONE, 0, 30, audio))
    ranker = FakeRanker({10: [_ranked_song("A", 0.9), _ranked_song("B", 0.8)]})
    policy = RecognitionPolicy(mode=RecognitionMode.SUGGEST)

    recognize_candidates(session, ranker, policy, chunks, candidates)
    session.commit()
    suggestions = list_track_suggestions(session, source.id)[track.id]
    confirmed = confirm_track_suggestion(session, track, user, suggestions[1].id)

    assert (confirmed.title, confirmed.artist) == ("Song B", "Artist B")
    assert confirmed.method is TrackMethod.SEGMENT
    (correction,) = session.scalars(select(TrackCorrectionRecord)).all()
    assert correction.track_id == track.id


def test_skips_are_counted_by_reason_and_sum_to_candidates(
    source_session: tuple[Session, UserRecord, SourceRecord], audio: Path, caplog: pytest.LogCaptureFixture
) -> None:
    session, _, source = source_session
    candidates = _tracks(
        session, source, 0, 90, 160, 210, 260, 310, 330, 350, ends=[15, 105, 175, 225, 275, 325, 345, 365]
    )
    chunks = _chunks(
        source,
        (ChunkStatus.FAILED, 0, 40, audio),
        (ChunkStatus.DONE, 80, 109, audio),
        (ChunkStatus.DONE, 150, 190, audio.with_name("missing.wav")),
        (ChunkStatus.DONE, None, 230, audio),
        (ChunkStatus.DONE, 250, None, audio),
        (ChunkStatus.DONE, 300, 370, audio),
    )
    ranker = FakeRanker({10: [], 30: RuntimeError("fixture failure"), 50: [_ranked_song("A", 0.4)]})
    policy = RecognitionPolicy(mode=RecognitionMode.SUGGEST)

    stats = recognize_candidates(session, ranker, policy, chunks, candidates)

    assert ranker.calls == [(audio, 10.0), (audio, 30.0), (audio, 50.0)]
    (warning,) = caplog.records
    assert warning.levelname == "WARNING"
    assert warning.getMessage() == f"Song recognition failed for track {candidates[-2].id}"
    assert warning.exc_info is not None and isinstance(warning.exc_info[1], RuntimeError)
    assert stats.skipped == {SkipReason.NO_WINDOW: 5, SkipReason.EMPTY: 1, SkipReason.FAILED: 1}
    assert stats.ranked == stats.suggestions_saved == 1
    assert stats.ranked + sum(stats.skipped.values()) == stats.candidates == len(candidates)
    assert set(list_track_suggestions(session, source.id)) == {candidates[-1].id}


def test_window_seconds_records_each_ranker_call(
    source_session: tuple[Session, UserRecord, SourceRecord], audio: Path
) -> None:
    session, _, source = source_session
    candidates = _tracks(session, source, 0, 20, 40, 60, ends=[15, 35, 55, 75])
    chunks = _chunks(source, (ChunkStatus.DONE, 20, 80, audio))
    ranker = FakeRanker({0: [_ranked_song("A", 0.4)], 20: [], 40: RuntimeError("fixture failure")})
    policy = RecognitionPolicy(mode=RecognitionMode.SUGGEST)
    readings = iter([0.0, 1.5, 2.0, 2.25, 10.0, 13.0])

    stats = recognize_candidates(session, ranker, policy, chunks, candidates, clock=readings.__next__)

    assert ranker.calls == [(audio, 0.0), (audio, 20.0), (audio, 40.0)]
    assert stats.window_seconds == [1.5, 0.25, 3.0]
    assert stats.skipped[SkipReason.NO_WINDOW] == 1


def test_suggest_logs_one_summary_line(
    source_session: tuple[Session, UserRecord, SourceRecord], audio: Path, caplog: pytest.LogCaptureFixture
) -> None:
    session, _, source = source_session
    candidates = _tracks(session, source, 0, 20, 40, ends=[15, 35, 55])
    chunks = _chunks(source, (ChunkStatus.DONE, 0, 40, audio))
    ranker = FakeRanker({0: [_ranked_song("A", 0.9)], 20: []})
    readings = iter([0.0, 1.5, 2.0, 2.25])

    with caplog.at_level(logging.INFO, logger="setlister.recognition.candidates"):
        stats = recognize_candidates(
            session,
            ranker,
            RecognitionPolicy(mode=RecognitionMode.SUGGEST),
            chunks,
            candidates,
            clock=readings.__next__,
        )

    (summary,) = caplog.records
    assert summary.getMessage() == (
        f"Song suggestions for source {source.id}: 3 candidates, 1 ranked, "
        "skipped 1 no_window / 1 empty / 0 failed, 2 windows, inference 1.8s"
    )
    assert summary.levelname == "INFO"
    assert summary.exc_info is None
    assert stats.window_seconds == [1.5, 0.25]


def test_off_or_no_candidates_logs_nothing(
    source_session: tuple[Session, UserRecord, SourceRecord], audio: Path, caplog: pytest.LogCaptureFixture
) -> None:
    session, _, source = source_session
    candidates = _tracks(session, source, 0)
    chunks = _chunks(source, (ChunkStatus.DONE, 0, 20, audio))
    ranker = FakeRanker({0: [_ranked_song("A", 0.9)]})
    suggest = RecognitionPolicy(mode=RecognitionMode.SUGGEST)

    with caplog.at_level(logging.INFO, logger="setlister.recognition.candidates"):
        for active_ranker, policy, tracks in (
            (ranker, RecognitionPolicy(), candidates),
            (None, suggest, candidates),
            (ranker, suggest, []),
        ):
            recognize_candidates(session, active_ranker, policy, chunks, tracks)

    assert caplog.records == []
    assert ranker.calls == []


def test_suggestions_store_ranker_scores(
    source_session: tuple[Session, UserRecord, SourceRecord], audio: Path
) -> None:
    session, _, source = source_session
    candidates = _tracks(session, source, 10)
    chunks = _chunks(source, (ChunkStatus.DONE, 0, 30, audio))
    ranker = FakeRanker(
        {
            10: [
                _ranked_song(song_id, score)
                for song_id, score in [("A", 0.9), ("A", 0.8), ("B", 0.7), ("C", 0.5), ("D", 0.4)]
            ]
        }
    )
    recognize_candidates(session, ranker, RecognitionPolicy(mode=RecognitionMode.SUGGEST), chunks, candidates)
    session.commit()
    rows = list_track_suggestions(session, source.id)[candidates[0].id]
    assert [(row.rank, row.song_id, row.score) for row in rows] == [
        (1, "A", 0.9),
        (2, "B", 0.7),
        (3, "C", 0.5),
    ]


@pytest.mark.parametrize(
    ("windows", "expected"),
    [
        (
            [[("A", 0.6), ("B", 0.5), ("C", 0.4)], [("C", 0.9), ("A", 0.7), ("D", 0.3)], []],
            [(1, "C", 0.9), (2, "A", 0.7), (3, "B", 0.5)],
        ),
        (
            [[("B", 0.7), ("A", 0.7), ("D", 0.6)], [("A", 0.7), ("C", 0.6)], [("B", 0.5)]],
            [(1, "A", 0.7), (2, "B", 0.7), (3, "C", 0.6)],
        ),
    ],
)
def test_window_results_merge_by_each_song_best_score(
    source_session: tuple[Session, UserRecord, SourceRecord],
    audio: Path,
    windows: list[list[tuple[str, float]]],
    expected: list[tuple[int, str, float]],
) -> None:
    session, _, source = source_session
    tracks = _tracks(session, source, 100, ends=[170])
    chunks = _chunks(source, (ChunkStatus.DONE, 0, 600, audio))
    ranker = FakeRanker(
        {
            offset: [_ranked_song(song_id, score) for song_id, score in window]
            for offset, window in zip((100.0, 120.0, 140.0), windows, strict=True)
        }
    )
    stats = recognize_candidates(
        session, ranker, RecognitionPolicy(mode=RecognitionMode.SUGGEST, top_k=3), chunks, tracks
    )
    session.commit()
    rows = list_track_suggestions(session, source.id)[tracks[0].id]
    assert [(row.rank, row.song_id, row.score) for row in rows] == expected
    assert stats.ranked == 1 and stats.suggestions_saved == 3
    assert ranker.calls == [(audio, 100.0), (audio, 120.0), (audio, 140.0)]


def test_save_rejects_mismatched_scores(source_session: tuple[Session, UserRecord, SourceRecord]) -> None:
    session, _, source = source_session
    (track,) = _tracks(session, source, 0)
    songs = [_ranked_song("A", 0.9).song, _ranked_song("B", 0.7).song]
    with pytest.raises(ValueError, match="^scores must match songs$"):
        save_track_suggestions(session, track, songs, [0.9])
    assert list_track_suggestions(session, source.id) == {}
    save_track_suggestions(session, track, songs, scores=None)
    session.commit()
    assert [row.score for row in list_track_suggestions(session, source.id)[track.id]] == [None, None]


def test_combine_stats_sums_suggest_and_falls_back_to_off() -> None:
    off = RecognitionStats(
        mode=RecognitionMode.OFF,
        model=None,
        top_k=5,
        candidates=4,
        ranked=0,
        skipped={},
        suggestions_saved=0,
        window_seconds=None,
    )
    for stats in ([], [off]):
        assert combine_stats(stats, candidates=4, top_k=5) == off
    first = RecognitionStats(
        mode=RecognitionMode.SUGGEST,
        model="first@1",
        top_k=3,
        candidates=2,
        ranked=1,
        skipped={SkipReason.EMPTY: 1},
        suggestions_saved=3,
        window_seconds=[0.1, 0.2],
    )
    second = RecognitionStats(
        mode=RecognitionMode.SUGGEST,
        model="second@1",
        top_k=4,
        candidates=3,
        ranked=1,
        skipped={SkipReason.NO_WINDOW: 1, SkipReason.FAILED: 1},
        suggestions_saved=2,
        window_seconds=[0.3],
    )
    assert combine_stats([off, first, second], candidates=9, top_k=5) == RecognitionStats(
        mode=RecognitionMode.SUGGEST,
        model="first@1",
        top_k=3,
        candidates=9,
        ranked=2,
        skipped=dict.fromkeys(SkipReason, 1),
        suggestions_saved=5,
        window_seconds=[0.1, 0.2, 0.3],
    )
    assert (
        combine_stats(
            [first.model_copy(update={"window_seconds": None})], candidates=2, top_k=5
        ).window_seconds
        == []
    )


@pytest.mark.parametrize(
    ("end", "offsets"),
    [
        (400, [100, 120, 140, 160, 180, 200]),
        (170, [100, 120, 140]),
        (115, [100]),
        (None, [100, 120, 140, 160, 180, 200]),
    ],
)
def test_windows_cover_the_first_two_minutes_of_a_track(
    source_session: tuple[Session, UserRecord, SourceRecord],
    audio: Path,
    end: float | None,
    offsets: list[float],
) -> None:
    session, _, source = source_session
    tracks = _tracks(session, source, 100, ends=[end])
    chunks = _chunks(source, (ChunkStatus.DONE, 0, 600, audio))
    ranker = FakeRanker({offset: [_ranked_song("A", 0.8)] for offset in offsets})
    readings = iter(float(value) for value in range(12))
    stats = recognize_candidates(
        session,
        ranker,
        RecognitionPolicy(mode=RecognitionMode.SUGGEST),
        chunks,
        tracks,
        clock=readings.__next__,
    )
    assert ranker.calls == [(audio, offset) for offset in offsets]
    assert stats.window_seconds == [1.0] * len(offsets)
    assert stats.ranked == stats.suggestions_saved == 1
    assert list_track_suggestions(session, source.id)[tracks[0].id][0].song_id == "A"


@pytest.mark.parametrize("available", [True, False])
def test_windows_use_the_chunk_that_ends_last_and_stay_inside_it(
    source_session: tuple[Session, UserRecord, SourceRecord], audio: Path, available: bool
) -> None:
    session, _, source = source_session
    later = audio.with_name("later.wav")
    tied = audio.with_name("tied.wav")
    later.touch()
    tied.touch()
    chunks = _chunks(
        source,
        (ChunkStatus.DONE, 0, 130 if available else 119, audio),
        (ChunkStatus.DONE, 80, 150 if available else 119, later),
        (ChunkStatus.DONE, 90, 150 if available else 119, tied),
    )
    tracks = _tracks(session, source, 100, ends=[400])
    ranker = FakeRanker({20: [_ranked_song("A", 0.8)], 40: []})
    stats = recognize_candidates(
        session, ranker, RecognitionPolicy(mode=RecognitionMode.SUGGEST), chunks, tracks
    )
    assert ranker.calls == ([(later, 20.0), (later, 40.0)] if available else [])
    assert stats.skipped[SkipReason.NO_WINDOW] == int(not available)
    assert stats.ranked == int(available)
    assert len(stats.window_seconds or []) == (2 if available else 0)
    assert bool(list_track_suggestions(session, source.id)) is available


@pytest.mark.parametrize("case", ["exception", "empty", "partial"])
def test_a_failing_window_fails_the_track(
    source_session: tuple[Session, UserRecord, SourceRecord],
    audio: Path,
    caplog: pytest.LogCaptureFixture,
    case: str,
) -> None:
    session, _, source = source_session
    tracks = _tracks(session, source, 100, ends=[170])
    chunks = _chunks(source, (ChunkStatus.DONE, 0, 600, audio))
    results: dict[float, list[RankedSong] | RuntimeError] = {100: [], 120: [], 140: []}
    if case == "exception":
        results[100] = [_ranked_song("A", 0.8)]
        results[120] = RuntimeError("fixture window failed")
    elif case == "partial":
        results[120] = [_ranked_song("A", 0.8)]
    ranker = FakeRanker(results)
    readings = iter([0.0, 1.0, 10.0, 12.0, 20.0, 23.0])
    stats = recognize_candidates(
        session,
        ranker,
        RecognitionPolicy(mode=RecognitionMode.SUGGEST),
        chunks,
        tracks,
        clock=readings.__next__,
    )
    assert ranker.calls == [(audio, 100.0), (audio, 120.0)] + (
        [] if case == "exception" else [(audio, 140.0)]
    )
    assert stats.window_seconds == ([1.0, 2.0] if case == "exception" else [1.0, 2.0, 3.0])
    assert stats.skipped == {
        SkipReason.NO_WINDOW: 0,
        SkipReason.EMPTY: int(case == "empty"),
        SkipReason.FAILED: int(case == "exception"),
    }
    assert stats.ranked == stats.suggestions_saved == int(case == "partial")
    assert bool(list_track_suggestions(session, source.id)) is (case == "partial")
    if case == "exception":
        assert caplog.messages == [f"Song recognition failed for track {tracks[0].id}"]
        warning = caplog.records[0]
        assert warning.levelname == "WARNING"
        assert warning.exc_info is not None and isinstance(warning.exc_info[1], RuntimeError)
    else:
        assert not caplog.records
