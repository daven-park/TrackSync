"""Fixed source windows never depend on calibration scores."""

import math

import pytest

from setlister.pipeline.reference_windows import fixed_reference_windows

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
