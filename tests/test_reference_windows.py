"""Fixed source windows never depend on calibration scores."""

import math

import numpy as np
import pytest

from setlister.pipeline.reference_windows import fixed_reference_windows, replace_reference_rows

pytestmark = pytest.mark.unit


@pytest.mark.parametrize(
    ("duration", "expected"),
    [(30.0, ((0.0, 20.0), (10.0, 30.0))), (180.0, ((50.0, 70.0), (110.0, 130.0)))],
)
def test_reference_windows_use_fixed_duration_fractions(
    duration: float, expected: tuple[tuple[float, float], tuple[float, float]]
) -> None:
    assert fixed_reference_windows(duration) == expected
    for invalid in (0.0, -1.0, 29.99, math.nan, math.inf, -math.inf):
        with pytest.raises(ValueError, match="duration"):
            fixed_reference_windows(invalid)


def test_reference_replacement_preserves_other_rows() -> None:
    raw = np.arange(1, 13, dtype=np.float32).reshape(6, 2)
    ids = ("a", "b", "c", "a", "b", "c")
    replacement = np.ones((2, 2), dtype=np.float32)
    actual = replace_reference_rows(raw, ids, {"b": replacement})
    assert np.array_equal(actual[[1, 4]], replacement)
    assert actual[[0, 2, 3, 5]].tobytes() == raw[[0, 2, 3, 5]].tobytes()
    assert not np.shares_memory(actual, raw)
    assert np.array_equal(raw, np.arange(1, 13, dtype=np.float32).reshape(6, 2))
    empty = replace_reference_rows(raw, ids, {})
    assert np.array_equal(empty, raw) and not np.shares_memory(empty, raw)


@pytest.mark.parametrize(
    "fault",
    [
        "dtype",
        "ndim",
        "id_count",
        "empty_id",
        "nan",
        "zero",
        "missing",
        "budget",
        "shape",
        "replacement_dtype",
        "replacement_nan",
        "replacement_zero",
    ],
)
def test_reference_replacement_rejects_invalid_budget(fault: str) -> None:
    raw = np.ones((4, 2), dtype=np.float32)
    ids = ("a", "b", "a", "b")
    replacement = np.full((2, 2), 2.0, dtype=np.float32)
    if fault == "dtype":
        raw = raw.astype(np.float64)
    elif fault == "ndim":
        raw = raw.ravel()
    elif fault == "id_count":
        ids = ids[:3]
    elif fault == "empty_id":
        ids = ("a", "", "a", "b")
    elif fault == "nan":
        raw[0, 0] = np.nan
    elif fault == "zero":
        raw[0] = 0
    elif fault == "missing":
        ids = ("a", "c", "a", "c")
    elif fault == "budget":
        ids = ("a", "b", "a", "a")
    elif fault == "shape":
        replacement = replacement[:1]
    elif fault == "replacement_dtype":
        replacement = replacement.astype(np.float64)
    elif fault == "replacement_nan":
        replacement[0, 0] = np.inf
    else:
        replacement[0] = 0
    with pytest.raises(ValueError):
        replace_reference_rows(raw, ids, {"b": replacement})
