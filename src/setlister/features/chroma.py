from __future__ import annotations

import librosa
import numpy as np
import numpy.typing as npt

from setlister.catalog.models import Performance

from .base import FeatureExtractor


class ChromaFeatureExtractor(FeatureExtractor):
    """
    Real-audio baseline embedding: mean-pooled chroma (12-dim pitch-class
    energy per frame, averaged over time).

    Chroma folds all octaves of a pitch class together, so it tolerates
    octave and some instrumentation differences -- but it does NOT correct
    for key transposition (a cover sung a whole step up will score lower)
    and has none of the invariances a trained cover-song embedding model
    (ByteCover/CQTNet) learns. Treat this as a first real-audio sanity
    check, not a production-grade recognizer.
    """

    model = "chroma@0"

    def __init__(self, sr: int = 22050):
        self.sr = sr

    def extract(self, performance: Performance) -> npt.NDArray[np.floating]:
        if performance.source_path is None:
            raise ValueError(
                f"no source_path (audio file) set for performance {performance.performance_id!r}"
            )
        y, sr = librosa.load(performance.source_path, sr=self.sr, mono=True)
        chroma = librosa.feature.chroma_cqt(y=y, sr=sr)
        vec = chroma.mean(axis=1)
        norm = np.linalg.norm(vec)
        return vec / norm if norm > 0 else vec
