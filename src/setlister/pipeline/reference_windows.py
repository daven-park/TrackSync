"""Score-independent source windows for a bounded exploratory reference pilot."""

import math
from collections.abc import Mapping, Sequence

import numpy as np
import numpy.typing as npt


def fixed_reference_windows(duration_seconds: float) -> tuple[tuple[float, float], tuple[float, float]]:
    if not math.isfinite(duration_seconds) or duration_seconds < 30:
        raise ValueError("source duration must be finite and at least 30 seconds")
    return (
        (duration_seconds / 3 - 10, duration_seconds / 3 + 10),
        (2 * duration_seconds / 3 - 10, 2 * duration_seconds / 3 + 10),
    )


def replace_reference_rows(
    raw: npt.NDArray[np.float32],
    ids: Sequence[str],
    replacements: Mapping[str, npt.NDArray[np.float32]],
) -> npt.NDArray[np.float32]:
    if raw.dtype != np.float32 or raw.ndim != 2:
        raise ValueError("references must be a float32 matrix")
    if len(ids) != len(raw) or any(not identity for identity in ids):
        raise ValueError("one nonempty song ID per reference row required")
    if not np.isfinite(raw).all() or not (np.linalg.norm(raw.astype(np.float64), axis=1) > 0).all():
        raise ValueError("references must be finite with positive norms")
    output = raw.copy()
    for identity, values in replacements.items():
        positions = [index for index, song in enumerate(ids) if song == identity]
        if len(positions) != 2 or values.shape != (2, raw.shape[1]) or values.dtype != np.float32:
            raise ValueError("each replacement must preserve exactly two rows and their dimension")
        if not np.isfinite(values).all() or not (np.linalg.norm(values.astype(np.float64), axis=1) > 0).all():
            raise ValueError("replacement vectors must be finite with positive norms")
        output[positions] = values
    return output
