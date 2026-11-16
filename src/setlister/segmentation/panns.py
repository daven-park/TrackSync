"""
PANNs CNN14 as the segment classifier (specs/018): per-second AudioSet probabilities -> frame labels -> spans.

torch and panns_inference are imported inside `PannsScorer` only, so importing this module (and the API
and ingest packages around it) stays cheap; the model is loaded when a worker first needs it.
"""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path
from typing import Protocol

import numpy as np
import numpy.typing as npt

PANNS_MODEL = "panns@1"
PANNS_SAMPLE_RATE = 32000
PANNS_WINDOW_SECONDS = 30
PANNS_FRAMES_PER_SECOND = 100


class AudioSetScorer(Protocol):
    """32 kHz mono samples -> (seconds, classes) max probabilities per second, columns as `class_names`."""

    @property
    def class_names(self) -> Sequence[str]: ...  # pragma: no cover

    def __call__(self, samples: npt.NDArray[np.float32]) -> npt.NDArray[np.float32]: ...  # pragma: no cover


class PannsScorer:
    """`Cnn14_DecisionLevelMax` on the CPU, run over 30 s windows and pooled from 100 fps to 1 fps."""

    def __init__(self, checkpoint: Path) -> None:
        from panns_inference import SoundEventDetection, labels

        self._detector = SoundEventDetection(checkpoint_path=str(checkpoint), device="cpu")
        self._class_names: list[str] = list(labels)

    @property
    def class_names(self) -> Sequence[str]:
        return self._class_names

    def __call__(self, samples: npt.NDArray[np.float32]) -> npt.NDArray[np.float32]:
        window = PANNS_WINDOW_SECONDS * PANNS_SAMPLE_RATE
        rows: list[npt.NDArray[np.float32]] = []
        for offset in range(0, len(samples), window):
            piece = samples[offset : offset + window]
            seconds = -(-len(piece) // PANNS_SAMPLE_RATE)
            frames = self._detector.inference(piece[None, :])[0][: seconds * PANNS_FRAMES_PER_SECOND]
            starts = np.arange(0, len(frames), PANNS_FRAMES_PER_SECOND)
            rows.append(np.maximum.reduceat(frames, starts, axis=0))
        return np.concatenate(rows).astype(np.float32, copy=False)
