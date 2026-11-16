from __future__ import annotations

from abc import ABC, abstractmethod
from typing import ClassVar

import numpy as np
import numpy.typing as npt

from setlister.catalog.models import Performance


class FeatureExtractor(ABC):
    """Produces a fixed-size, L2-normalized embedding for one performance."""

    # "name@version" (CONTRIBUTING.md 3.1); an index records it so another model's vectors are never mixed in.
    model: ClassVar[str]

    @abstractmethod
    def extract(self, performance: Performance) -> npt.NDArray[np.floating]: ...  # pragma: no cover
