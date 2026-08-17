from __future__ import annotations

import numpy as np

from setlister.catalog.models import Performance

from .base import FeatureExtractor


class PrecomputedFeatureLoader(FeatureExtractor):
    """
    Loads a pre-extracted feature vector for a performance from disk --
    e.g. a Da-TACOS/SHS100K-style CQT, HPCP, or crema-PCP array saved as
    .npy. Intended as the Phase 0 bridge until a trained cover-song
    embedding model is wired in.

    Expects `performance.source_path` to point at a .npy file containing
    either a 1D vector, or a 2D (time x features) matrix -- the latter is
    mean-pooled into a single vector.
    """

    def extract(self, performance: Performance) -> np.ndarray:
        if performance.source_path is None:
            raise ValueError(f"no source_path set for performance {performance.performance_id!r}")
        arr = np.load(performance.source_path)
        if arr.ndim == 2:
            arr = arr.mean(axis=0)
        norm = np.linalg.norm(arr)
        return arr / norm if norm > 0 else arr
