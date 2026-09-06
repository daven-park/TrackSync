from __future__ import annotations

from abc import ABC, abstractmethod

import numpy as np

from setlister.catalog.models import Performance


class FeatureExtractor(ABC):
    """Produces a fixed-size, L2-normalized embedding for one performance."""

    @abstractmethod
    def extract(self, performance: Performance) -> np.ndarray: ...  # pragma: no cover
