"""Raw geometry must retain amplitude and aggregate all chunks of a song."""

import numpy as np
import numpy.typing as npt
import pytest

from setlister.pipeline.raw_distance import raw_song_scores

pytestmark = pytest.mark.unit


def test_raw_geometry() -> None:
    q = np.asarray([[1, 0]], dtype=np.float32)
    r = np.asarray([[10, 0], [1, 1], [1, -1]], dtype=np.float32)
    assert raw_song_scores(q, r, ["same_direction", "b", "a"]) == [
        ("a", 0.5),
        ("b", 0.5),
        ("same_direction", 40.5),
    ]
    assert raw_song_scores(q, np.concatenate([r, q]), ["x", "b", "b", "x"]) == [("x", 0), ("b", 0.5)]
    queries = np.asarray([[0, 0], [1, 0]], dtype=np.float32)
    assert raw_song_scores(queries, q, ["one"]) == [("one", 0)]


@pytest.mark.parametrize(
    ("q", "r", "ids"),
    [
        (np.asarray([1], dtype=np.float32), np.ones((1, 2), np.float32), ["a"]),
        (np.ones((1, 2), np.float32), np.asarray([1], dtype=np.float32), ["a"]),
        (np.empty((0, 2), np.float32), np.ones((1, 2), np.float32), ["a"]),
        (np.ones((1, 2), np.float32), np.empty((0, 2), np.float32), []),
        (np.empty((1, 0), np.float32), np.empty((1, 0), np.float32), ["a"]),
        (np.ones((1, 2), np.float32), np.ones((1, 3), np.float32), ["a"]),
        (np.full((1, 2), np.nan, np.float32), np.ones((1, 2), np.float32), ["a"]),
        (np.ones((1, 2), np.float32), np.full((1, 2), np.inf, np.float32), ["a"]),
        (np.ones((1, 2), np.float32), np.ones((1, 2), np.float32), []),
        (np.ones((1, 2), np.float32), np.ones((1, 2), np.float32), [""]),
    ],
)
def test_invalid_raw_inputs(q: npt.NDArray[np.float32], r: npt.NDArray[np.float32], ids: list[str]) -> None:
    with pytest.raises(ValueError):
        raw_song_scores(q, r, ids)
