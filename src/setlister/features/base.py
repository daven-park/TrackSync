from __future__ import annotations

from abc import ABC, abstractmethod

import numpy as np
import numpy.typing as npt

from setlister.catalog.models import Performance


class FeatureExtractor(ABC):
    """Produces a fixed-size, L2-normalized embedding for one performance."""

    @abstractmethod
    def extract(self, performance: Performance) -> npt.NDArray[np.floating]: ...  # pragma: no cover
