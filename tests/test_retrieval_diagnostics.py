"""Audit geometry without changing model outputs, labels, or operating thresholds."""

import numpy as np
import pytest

from setlister.pipeline.retrieval_diagnostics import diagnose_query

pytestmark = pytest.mark.unit


def test_geometry_reconstructs_scores_without_mutating_vectors() -> None:
    query = np.array([3.0, 4.0], dtype=np.float32)
    references = np.array([[6.0, 8.0], [3.0, 3.0], [3.0, 4.0], [-3.0, -4.0]], dtype=np.float32)
    ids = ["same-direction", "other", "expected", "expected"]
    original_query, original_references, original_ids = query.copy(), references.copy(), ids.copy()
    result = diagnose_query(query, references, ids, "expected")
    assert result.expected_raw_rank == result.expected_cosine_rank == 1
    assert [name for name, _ in result.cosine_ranking] == ["expected", "same-direction", "other"]
    assert [name for name, _ in result.raw_ranking] == ["expected", "other", "same-direction"]
    assert len(result.chunks) == 4
    for index, chunk in enumerate(result.chunks):
        direct = float(np.square(query.astype(np.float64) - references[index]).sum() / 2)
        assert chunk.reference_index == index and chunk.song_id == ids[index]
        assert chunk.raw_distance == pytest.approx(direct, abs=1e-12)
        assert chunk.radial_term + chunk.directional_term == pytest.approx(direct, abs=1e-12)
        assert chunk.query_norm == 5
    assert result.chunks[0].radial_term == pytest.approx(12.5)
    assert result.chunks[0].directional_term == pytest.approx(0, abs=1e-12)
    assert result.chunks[3].radial_term == 0 and result.chunks[3].directional_term == 50
    assert np.array_equal(query, original_query) and np.array_equal(references, original_references)
    assert ids == original_ids
    ties = diagnose_query(query, references[[2, 2]], ["z", "a"], "z")
    assert ties.expected_raw_rank == ties.expected_cosine_rank == 2
    assert ties.raw_ranking[0][0] == ties.cosine_ranking[0][0] == "a"


@pytest.mark.parametrize(
    ("query", "references", "ids", "expected"),
    [
        ([[1, 2]], [[1, 2]], ["a"], "a"),
        ([], [[1, 2]], ["a"], "a"),
        ([1, 2], [], [], "a"),
        ([1, 2], [1, 2], ["a"], "a"),
        ([1, 2], [[1]], ["a"], "a"),
        ([1, 2], [[1, 2]], [], "a"),
        ([1, 2], [[1, 2]], [""], "a"),
        ([float("nan"), 2], [[1, 2]], ["a"], "a"),
        ([1, 2], [[float("inf"), 2]], ["a"], "a"),
        ([0, 0], [[1, 2]], ["a"], "a"),
        ([1, 2], [[0, 0]], ["a"], "a"),
        ([1, 2], [[1, 2]], ["a"], "missing"),
    ],
)
def test_geometry_rejects_invalid_inputs(
    query: list[float] | list[list[float]],
    references: list[float] | list[list[float]],
    ids: list[str],
    expected: str,
) -> None:
    with pytest.raises(ValueError):
        diagnose_query(
            np.asarray(query, dtype=np.float32), np.asarray(references, dtype=np.float32), ids, expected
        )
