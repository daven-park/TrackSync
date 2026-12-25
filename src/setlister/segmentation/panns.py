"""
PANNs CNN14 as the segment classifier (specs/018): per-second AudioSet probabilities -> frame labels -> spans.

torch and panns_inference are imported inside `PannsScorer` only, so importing this module (and the API
and ingest packages around it) stays cheap; the model is loaded when a worker first needs it.
"""

from __future__ import annotations

import os
from collections.abc import Sequence
from pathlib import Path
from typing import Protocol

import numpy as np
import numpy.typing as npt

from setlister.db.models import SegmentLabel
from setlister.segmentation.audioset import AudioSetThresholds, labels_from_audioset
from setlister.segmentation.frames import spans_from_frame_labels
from setlister.segmentation.spans import SegmentSpan

PANNS_MODEL = "panns@1"
PANNS_SAMPLE_RATE = 32000
PANNS_WINDOW_SECONDS = 30
PANNS_FRAMES_PER_SECOND = 100
CHECKPOINT_ENV = "SETLISTER_PANNS_CHECKPOINT"
DEFAULT_CHECKPOINT = Path.home() / "panns_data" / "Cnn14_DecisionLevelMax.pth"
# The cell specs/018 R1 chose on the cached probabilities of three VODs (DESIGN.md 3; results.json `tuning`).
# Speech only matters to the bgm rule, which this "singing-only" cell does not use for candidates.
PANNS_THRESHOLDS = AudioSetThresholds(singing=0.05, speech=0.1)
PANNS_SMOOTH_SECONDS = 1
PANNS_MUSIC_IS_SINGING = False  # True for the "music-present" rule: humming and bgm count as singing
_CHECKPOINT_URL = "https://zenodo.org/record/3987831/files/Cnn14_DecisionLevelMax_mAP%3D0.385.pth?download=1"


class AudioSetScorer(Protocol):
    """32 kHz mono samples -> (seconds, classes) max probabilities per second, columns as `class_names`."""

    @property
    def class_names(self) -> Sequence[str]: ...  # pragma: no cover

    def __call__(self, samples: npt.NDArray[np.float32]) -> npt.NDArray[np.float32]: ...  # pragma: no cover


class PannsScorer:
    """`Cnn14_DecisionLevelMax` on the CPU, run over 30 s windows and pooled from 100 fps to 1 fps."""

    def __init__(self, checkpoint: Path) -> None:
        if not checkpoint.exists():
            raise FileNotFoundError(
                f"PANNs checkpoint not found at {checkpoint}; set {CHECKPOINT_ENV} or download it: "
                f'mkdir -p {checkpoint.parent} && curl -L -o {checkpoint} "{_CHECKPOINT_URL}"'
            )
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
            # Codec rounding can leave only milliseconds after the final full window.
            if len(piece) < PANNS_SAMPLE_RATE:
                piece = np.pad(piece, (0, PANNS_SAMPLE_RATE - len(piece)))
            frames = self._detector.inference(piece[None, :])[0][: seconds * PANNS_FRAMES_PER_SECOND]
            starts = np.arange(0, len(frames), PANNS_FRAMES_PER_SECOND)
            rows.append(np.maximum.reduceat(frames, starts, axis=0))
        return np.concatenate(rows).astype(np.float32, copy=False)


def frame_labels(
    probs: npt.NDArray[np.float32], class_names: Sequence[str]
) -> tuple[list[SegmentLabel], list[float]]:
    """The production mapping from per-second probabilities to labels and confidences."""
    labels, confidences = labels_from_audioset(
        probs, class_names, PANNS_THRESHOLDS, smooth_seconds=PANNS_SMOOTH_SECONDS
    )
    if PANNS_MUSIC_IS_SINGING:
        music = (SegmentLabel.HUMMING, SegmentLabel.BGM)
        labels = [SegmentLabel.SINGING if label in music else label for label in labels]
    return labels, confidences


def classify(audio_path: str, scorer: AudioSetScorer) -> list[SegmentSpan]:
    """Spans that cover the whole file, one frame (second) at a time, made by the production mapping."""
    import librosa

    samples, _ = librosa.load(audio_path, sr=PANNS_SAMPLE_RATE, mono=True)
    labels, confidences = frame_labels(scorer(samples), scorer.class_names)
    return spans_from_frame_labels(labels, hop_seconds=1.0, model=PANNS_MODEL, confidences=confidences)


_SCORER: AudioSetScorer | None = None


def _scorer() -> AudioSetScorer:
    """One scorer per process: a ProcessPoolExecutor worker imports this module afresh, so once per worker."""
    global _SCORER
    if _SCORER is None:
        _SCORER = PannsScorer(Path(os.environ.get(CHECKPOINT_ENV, DEFAULT_CHECKPOINT)))
    return _SCORER


def panns_classifier(audio_path: str) -> list[SegmentSpan]:
    """The `ChunkProcessor` ingest runs in a worker process."""
    return classify(audio_path, _scorer())
