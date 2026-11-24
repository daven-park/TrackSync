"""Score-independent source windows for a bounded exploratory reference pilot."""

import math


def fixed_reference_windows(duration_seconds: float) -> tuple[tuple[float, float], tuple[float, float]]:
    if not math.isfinite(duration_seconds) or duration_seconds < 30:
        raise ValueError("source duration must be finite and at least 30 seconds")
    return (
        (duration_seconds / 3 - 10, duration_seconds / 3 + 10),
        (2 * duration_seconds / 3 - 10, 2 * duration_seconds / 3 + 10),
    )
