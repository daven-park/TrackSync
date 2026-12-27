from __future__ import annotations

import numpy as np
import numpy.typing as npt
import pytest

from setlister.catalog.setlist import SetlistEntry
from setlister.recognition.history_eval import Bundle, CatalogSong, TrackWindow, evaluate

pytestmark = pytest.mark.unit


def _vectors(*rows: tuple[float, float]) -> npt.NDArray[np.float32]:
    return np.asarray(rows, dtype=np.float32)


def _truth(seconds: int, title: str, artist: str | None) -> SetlistEntry:
    return SetlistEntry(seconds, title, artist, title)


@pytest.mark.parametrize(
    ("start", "matched", "first_song"),
    [
        (84.9, False, False),
        (85.0, True, True),
        (184.9, True, True),
        (185.0, True, False),
        (1099.9, True, False),
        (1100.0, False, False),
    ],
)
def test_maps_tracks_to_setlist_windows(start: float, matched: bool, first_song: bool) -> None:
    bundle = Bundle(
        [CatalogSong("a", "앞 곡", "가수 A"), CatalogSong("b", "뒤 곡", "가수 B")],
        _vectors((1, 0), (0, 1)),
        ["a", "b"],
    )
    truth = [_truth(200, "뒤 곡", "가수 B"), _truth(100, "앞 곡", "가수 A")]
    score = evaluate(
        references={"base": bundle},
        queries={1: _vectors((1, 0))},
        tracks=[TrackWindow(1, start)],
        truth=truth,
    )["base"]
    assert score.songs == 2
    assert score.in_catalog == 2
    assert score.top1 == int(first_song)
    assert score.top3 == int(matched)
    assert score.no_track == 2 - int(matched)
    assert score.wrong_max == (None if matched else 1.0)
    assert [entry.seconds for entry in truth] == [200, 100]


def test_counts_catalog_title_only_and_hits() -> None:
    catalog = [
        CatalogSong("a", "곡 A", "가수 A"),
        CatalogSong("a2", "곡 A (feat. 손님)", "가수 A 이름"),
        CatalogSong("b_wrong", "곡 B", "다른 가수"),
        CatalogSong("d", "곡 D", "가수 D"),
    ]
    raw = _vectors((1, 0), (2, 0), (0.8, 0.6), (0, 1), (-1, 0))
    base = Bundle(catalog, raw, ["a", "a", "a2", "b_wrong", "d"])
    extended = Bundle(
        catalog + [CatalogSong("b_right", "곡 B", "가수 B")],
        np.concatenate([raw, _vectors((-1, 0))]),
        base.ids + ["b_right"],
    )
    truth = [
        _truth(100, "곡 A", "가수 A"),
        _truth(200, "곡 B", "가수 B"),
        _truth(300, "곡 C", "가수 C"),
        _truth(400, "곡 D", "가수 D"),
    ]
    scores = evaluate(
        references={"base": base, "extended": extended},
        queries={1: _vectors((0, 1)), 2: _vectors((1, 0)), 3: _vectors((0, 1)), 4: _vectors((0.6, 0.8))},
        tracks=[TrackWindow(1, 100), TrackWindow(2, 120), TrackWindow(3, 200), TrackWindow(4, 300)],
        truth=truth,
    )
    original, expanded = scores["base"], scores["extended"]
    assert (
        original.songs,
        original.in_catalog,
        original.artist_confirmed,
        original.top1,
        original.top3,
        original.no_track,
    ) == (4, 3, 2, 2, 2, 1)
    assert original.wrong_max == pytest.approx(0.96)
    assert (
        expanded.songs,
        expanded.in_catalog,
        expanded.artist_confirmed,
        expanded.top1,
        expanded.top3,
        expanded.no_track,
    ) == (4, 3, 3, 2, 2, 1)
    assert expanded.wrong_max == pytest.approx(0.96)
    for threshold in (0.58, 0.65, 0.70, 0.75):
        assert original.thresholds[threshold] == {"accepted_correct": 2, "accepted_wrong": 2}
        assert expanded.thresholds[threshold] == {"accepted_correct": 2, "accepted_wrong": 2}


def test_wrong_max_and_threshold_counts() -> None:
    bundle = Bundle(
        [CatalogSong("known", "아는 곡", "가수"), CatalogSong("other", "다른 곡", "다른 가수")],
        _vectors((0, 1), (1, 0)),
        ["known", "other"],
    )
    score = evaluate(
        references={"base": bundle},
        queries={
            1: _vectors((0, 1)),
            2: _vectors((1, 0)),
            3: _vectors((0.6, -0.8)),
            4: _vectors((0.8, -0.6)),
        },
        tracks=[TrackWindow(1, 100), TrackWindow(2, 110), TrackWindow(3, 200), TrackWindow(4, 10)],
        truth=[_truth(100, "아는 곡", "가수"), _truth(200, "없는 곡", "가수")],
        thresholds=(0.58, 0.65, 0.70, 0.75, 0.80, 1.0, 1.01),
    )["base"]
    assert score.wrong_max == pytest.approx(0.8)
    assert score.top1 == 1
    assert score.top3 == 1
    assert score.thresholds[0.58] == {"accepted_correct": 1, "accepted_wrong": 3}
    for threshold in (0.65, 0.70, 0.75, 0.80):
        assert score.thresholds[threshold] == {"accepted_correct": 1, "accepted_wrong": 2}
    assert score.thresholds[1.0] == {"accepted_correct": 1, "accepted_wrong": 1}
    assert score.thresholds[1.01] == {"accepted_correct": 0, "accepted_wrong": 0}

    negative = evaluate(
        references={"base": Bundle([CatalogSong("x", "다른 곡", "가수")], _vectors((1, 0)), ["x"])},
        queries={1: _vectors((-1, 0))},
        tracks=[TrackWindow(1, 0)],
        truth=[],
        thresholds=(-1.0,),
    )["base"]
    assert negative.wrong_max == -1.0
    assert negative.thresholds[-1.0] == {"accepted_correct": 0, "accepted_wrong": 1}


def test_songs_without_tracks() -> None:
    bundle = Bundle(
        [CatalogSong("a", "곡 A", "가수 A"), CatalogSong("b", "곡 B", "가수 B")],
        _vectors((1, 0), (0, 1)),
        ["a", "b"],
    )
    truth = [_truth(100, "곡 A", "가수 A"), _truth(200, "곡 B", None)]
    for tracks, no_track in [([], 2), ([TrackWindow(1, 100)], 1)]:
        score = evaluate(references={"base": bundle}, queries={}, tracks=tracks, truth=truth)["base"]
        assert score.songs == 2
        assert score.in_catalog == 2
        assert score.artist_confirmed == 1
        assert score.no_track == no_track
        assert score.top1 == score.top3 == 0
        assert score.wrong_max is None
        assert all(
            counts == {"accepted_correct": 0, "accepted_wrong": 0} for counts in score.thresholds.values()
        )
    empty = evaluate(references={"base": bundle}, queries={}, tracks=[], truth=[])["base"]
    assert empty.songs == empty.in_catalog == empty.artist_confirmed == empty.no_track == 0
