"""
AudioSet class probabilities (527 classes, as PANNs predicts them) -> our four segment labels (specs/017).

The model itself (torch, panns-inference) is not imported here: whatever produces a (frames, classes)
matrix can use this, so swapping the model changes nothing below.
"""

from __future__ import annotations

from collections.abc import Sequence

import numpy as np
import numpy.typing as npt
from numpy.lib.stride_tricks import sliding_window_view
from pydantic import BaseModel, ConfigDict

from setlister.db.models import SegmentLabel

SINGING_CLASSES = ("Singing", "Male singing", "Female singing", "Child singing", "Choir", "Rapping")
HUMMING_CLASSES = ("Humming",)
SPEECH_CLASSES = (
    "Speech",
    "Male speech, man speaking",
    "Female speech, woman speaking",
    "Conversation",
    "Narration, monologue",
)
MUSIC_CLASSES = ("Music",)


class AudioSetThresholds(BaseModel):
    """Group-score cut-offs; the defaults are the ones specs/017 starts from."""

    model_config = ConfigDict(frozen=True)

    singing: float = 0.3  # lower bound of the singing score
    humming: float = 0.3
    music: float = 0.5  # lower bound of the music score for bgm
    speech: float = 0.3  # bgm needs speech below this


def _group_scores(
    probs: npt.NDArray[np.float32], class_names: Sequence[str], group: Sequence[str]
) -> npt.NDArray[np.float32]:
    columns = [class_names.index(name) for name in group]
    return np.asarray(probs[:, columns].max(axis=1), dtype=np.float32)


def _smoothed(scores: npt.NDArray[np.float32], window: int) -> npt.NDArray[np.float32]:
    """Moving median of odd length `window`; the ends are padded with their own edge value."""
    if window == 1:
        return scores
    padded = np.pad(scores, window // 2, mode="edge")
    return np.asarray(np.median(sliding_window_view(padded, window), axis=1), dtype=np.float32)


def labels_from_audioset(
    probs: npt.NDArray[np.float32],
    class_names: Sequence[str],
    thresholds: AudioSetThresholds = AudioSetThresholds(),  # noqa: B008 -- frozen, so sharing the default is safe
    *,
    smooth_seconds: int = 1,
) -> tuple[list[SegmentLabel], list[float]]:
    """
    Per frame, a group's score is the highest probability among its classes. The first rule that holds wins:
    singing, humming, bgm (music without speech), else talk. Confidence is the winner's score (talk: speech).
    `smooth_seconds` (odd; 1 = off) first takes a moving median of each group's score over that many frames.
    """
    if smooth_seconds < 1 or smooth_seconds % 2 == 0:
        raise ValueError(f"smooth_seconds must be a positive odd number, got {smooth_seconds}")
    missing = [
        name
        for name in (*SINGING_CLASSES, *HUMMING_CLASSES, *SPEECH_CLASSES, *MUSIC_CLASSES)
        if name not in class_names
    ]
    if missing:
        raise ValueError(f"class names missing from the model's labels: {', '.join(missing)}")
    sing = _smoothed(_group_scores(probs, class_names, SINGING_CLASSES), smooth_seconds)
    hum = _smoothed(_group_scores(probs, class_names, HUMMING_CLASSES), smooth_seconds)
    speech = _smoothed(_group_scores(probs, class_names, SPEECH_CLASSES), smooth_seconds)
    music = _smoothed(_group_scores(probs, class_names, MUSIC_CLASSES), smooth_seconds)

    labels: list[SegmentLabel] = []
    confidences: list[float] = []
    for s, h, p, m in zip(sing.tolist(), hum.tolist(), speech.tolist(), music.tolist(), strict=True):
        if s >= thresholds.singing and s >= p:
            labels.append(SegmentLabel.SINGING)
            confidences.append(s)
        elif h >= thresholds.humming and h >= p:
            labels.append(SegmentLabel.HUMMING)
            confidences.append(h)
        elif m >= thresholds.music and p < thresholds.speech:
            labels.append(SegmentLabel.BGM)
            confidences.append(m)
        else:
            labels.append(SegmentLabel.TALK)
            confidences.append(p)
    return labels, confidences
