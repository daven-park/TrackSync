from __future__ import annotations

from collections.abc import Sequence

import numpy as np
import pytest

from setlister.catalog.itunes import ItunesError
from setlister.catalog.models import ItunesTrack
from setlister.catalog.resolve import ResolvedSong
from setlister.recognition.verify import (
    Verdict,
    alternatives,
    best_score,
    judge,
    pick_replacement,
    span_for,
    window_starts,
)

pytestmark = pytest.mark.unit


@pytest.mark.parametrize(
    ("seconds", "next_seconds", "expected"),
    [
        (100.0, 500.0, (85.0, 300.0)),
        (100.0, 200.0, (85.0, 115.0)),
        (10.0, 200.0, (0.0, 200.0)),
        (100.0, None, (85.0, 300.0)),
    ],
)
def test_span_for_starts_15s_early_and_caps_at_300s(
    seconds: float, next_seconds: float | None, expected: tuple[float, float]
) -> None:
    assert span_for(seconds, next_seconds) == expected


@pytest.mark.parametrize(
    ("length", "expected"),
    [
        (45.0, [(0.0, 20.0), (10.0, 30.0), (20.0, 40.0)]),
        (12.0, [(0.0, 12.0)]),
        (20.0, [(0.0, 20.0)]),
        (0.0, [(0.0, 0.0)]),
        (30.0, [(0.0, 20.0), (10.0, 30.0)]),
    ],
)
def test_window_starts_step_10s(length: float, expected: list[tuple[float, float]]) -> None:
    assert window_starts(length) == expected


def test_best_score_is_the_max_normalized_cosine() -> None:
    queries = np.array([[3, 0], [0, 4]], dtype=np.float32)
    references = np.array([[3, 4], [-4, 3]], dtype=np.float32)
    assert best_score(queries, references) == pytest.approx(0.8)


@pytest.mark.parametrize(
    ("scores", "expected"),
    [
        ([0.95], Verdict.VERIFIED),
        ([0.6, 0.3], Verdict.UNCLEAR),
        ([0.4, 0.1], Verdict.WRONG),
        ([], Verdict.SKIPPED),
        ([0.70], Verdict.VERIFIED),
        ([0.50], Verdict.UNCLEAR),
        ([0.3, 0.95], Verdict.VERIFIED),
    ],
)
def test_judge_thresholds(scores: list[float], expected: Verdict) -> None:
    assert judge(scores) is expected


@pytest.mark.parametrize(
    ("scores", "chosen"),
    [([0.85, 0.79], 0), ([0.79], None), ([0.79, 0.85], 1), ([0.80], 0), ([0.85, 0.85], 0), ([], None)],
)
def test_pick_replacement_needs_080(scores: list[float], chosen: int | None) -> None:
    songs = [ResolvedSong(f"it{i}", "곡", "가수", i, 180.0, "fixture", "audio") for i in range(len(scores))]
    scored = list(zip(songs, scores, strict=True))
    result = pick_replacement(scored)
    if chosen is None:
        assert result is None
    else:
        assert result == scored[chosen]
        assert result[0] is songs[chosen]


class FakeTrackSource:
    def __init__(
        self, searches: dict[str, list[ItunesTrack]], korean: list[ItunesTrack] | ItunesError
    ) -> None:
        self.searches = searches
        self.korean = korean
        self.search_calls: list[tuple[str, str]] = []
        self.lookup_calls: list[tuple[list[int], str]] = []

    def search_tracks(self, term: str, country: str = "US") -> list[ItunesTrack]:
        self.search_calls.append((term, country))
        return self.searches.get(term, [])

    def lookup_tracks(self, ids: Sequence[int], country: str = "KR") -> list[ItunesTrack]:
        self.lookup_calls.append((list(ids), country))
        if isinstance(self.korean, ItunesError):
            raise self.korean
        return self.korean


def _track(track_id: int, title: str = "Song", preview: str | None = "preview") -> ItunesTrack:
    return ItunesTrack(
        trackId=track_id,
        trackName=title,
        artistName=f"Artist {track_id}",
        artistId=track_id,
        trackTimeMillis=185500,
        previewUrl=preview,
    )


@pytest.mark.parametrize("count", [0, 1, 13])
def test_alternatives_keep_same_title_with_previews_up_to_12(count: int) -> None:
    candidates = [_track(i, "Song [Live]" if i % 2 else "Third") for i in range(1, count + 1)]
    client = FakeTrackSource(
        {
            "Song": [_track(100), _track(101, "Other"), _track(102, preview=None), *candidates[:1]],
            "Second": candidates,
            "Third": [_track(200, "Third")],
        },
        [
            _track(i, f"한국 곡 {i}").model_copy(update={"artistName": f"한국 가수 {i}"})
            for i in range(1, count + 1)
        ],
    )
    result = alternatives(["Song", "Second", "Third"], client, exclude_id=100)
    selected = candidates[:12]
    assert result == [
        ResolvedSong(
            f"it{track.trackId}",
            f"한국 곡 {track.trackId}",
            f"한국 가수 {track.trackId}",
            track.trackId,
            185.5,
            "preview",
            "audio",
            track.trackName,
            track.artistName,
        )
        for track in selected
    ]
    assert client.search_calls == [("Song", "US"), ("Second", "US")]
    assert client.lookup_calls == ([(list(range(1, min(count, 12) + 1)), "KR")] if count else [])


@pytest.mark.parametrize(
    "korean",
    [ItunesError("조회 실패"), [], [_track(1, "").model_copy(update={"artistName": ""})]],
)
def test_alternatives_use_us_names_when_the_korean_lookup_fails(
    korean: list[ItunesTrack] | ItunesError,
) -> None:
    client = FakeTrackSource({"Song": [_track(1)]}, korean)
    assert alternatives(["Song"], client, exclude_id=100) == [
        ResolvedSong("it1", "Song", "Artist 1", 1, 185.5, "preview", "audio", "Song", "Artist 1")
    ]
    assert client.search_calls == [("Song", "US")]
    assert client.lookup_calls == [([1], "KR")]
