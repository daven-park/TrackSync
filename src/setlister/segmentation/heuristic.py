"""
Baseline classifier: two librosa features decide singing vs talk per second (specs/017, `heuristic@0`).

It never says humming or bgm. It exists to show what a few lines of signal processing buy, so a heavier
model has to beat it. Features: spectral flatness (0 for a tone, 1 for noise) and the share of energy in
the harmonic part of an HPSS split. A frame is singing when it is tonal enough and harmonic enough.
"""

from __future__ import annotations

import math

import librosa
import numpy as np
import numpy.typing as npt
import soundfile as sf

from setlister.db.models import SegmentLabel
from setlister.segmentation.frames import spans_from_frame_labels
from setlister.segmentation.spans import SegmentSpan

HEURISTIC_MODEL = "heuristic@0"
_HOP_LENGTH = 512


def _per_frame_mean(
    values: npt.NDArray[np.float32], hop_seconds: float, sr: int, n_frames: int
) -> list[float]:
    """Averages per-STFT-column values into `n_frames` buckets of `hop_seconds` each."""
    seconds = np.arange(values.shape[-1]) * _HOP_LENGTH / sr
    bucket = np.minimum((seconds / hop_seconds).astype(np.int64), n_frames - 1)
    sums = np.bincount(bucket, weights=values.ravel(), minlength=n_frames)
    counts = np.maximum(np.bincount(bucket, minlength=n_frames), 1)
    return [float(x) for x in sums / counts]


def heuristic_frame_labels(
    y: npt.NDArray[np.float32],
    sr: int,
    *,
    hop_seconds: float = 1.0,
    flatness_max: float = 0.2,
    harmonic_min: float = 0.6,
) -> list[SegmentLabel]:
    """Singing when a frame is tonal (flatness <= flatness_max) and harmonic (share >= harmonic_min)."""
    n_frames = math.ceil(len(y) / (sr * hop_seconds))
    if n_frames == 0:
        return []
    magnitude = np.asarray(np.abs(librosa.stft(y, hop_length=_HOP_LENGTH)), dtype=np.float32)
    flatness = np.asarray(librosa.feature.spectral_flatness(S=magnitude), dtype=np.float32)
    harmonic, percussive = librosa.decompose.hpss(magnitude)
    harmonic_energy = np.square(np.asarray(harmonic, dtype=np.float32)).sum(axis=0)
    total_energy = harmonic_energy + np.square(np.asarray(percussive, dtype=np.float32)).sum(axis=0)
    harmonic_share = harmonic_energy / np.maximum(total_energy, np.float32(1e-12))
    flat = _per_frame_mean(flatness, hop_seconds, sr, n_frames)
    share = _per_frame_mean(harmonic_share, hop_seconds, sr, n_frames)
    return [
        SegmentLabel.SINGING if f <= flatness_max and h >= harmonic_min else SegmentLabel.TALK
        for f, h in zip(flat, share, strict=True)
    ]


def heuristic_classifier(path: str) -> list[SegmentSpan]:
    """
    A `SegmentClassifier` (ingest's `ChunkProcessor` seam): the file at `path`, mixed down to mono and read at
    its own sample rate, as 1 second singing/talk spans. Module-level so a worker process can pickle it.
    """
    samples, sr = sf.read(path, dtype="float32", always_2d=True)
    mono = np.asarray(samples.mean(axis=1), dtype=np.float32)
    return spans_from_frame_labels(
        heuristic_frame_labels(mono, int(sr)), hop_seconds=1.0, model=HEURISTIC_MODEL
    )
