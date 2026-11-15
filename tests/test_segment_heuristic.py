from pathlib import Path

import numpy as np
import numpy.typing as npt
import pytest
import soundfile as sf

from setlister.db.models import SegmentLabel
from setlister.segmentation.heuristic import HEURISTIC_MODEL, heuristic_classifier, heuristic_frame_labels

pytestmark = pytest.mark.unit

SR = 22050


def _tone_then_noise() -> npt.NDArray[np.float32]:
    """3 s of a vibrato 220 Hz harmonic tone ("singing"), then 3 s of white noise ("talk")."""
    t = np.arange(3 * SR) / SR
    phase = 2 * np.pi * np.cumsum(220.0 * (1 + 0.01 * np.sin(2 * np.pi * 5 * t))) / SR
    tone = sum(np.sin(k * phase) / k for k in range(1, 7))
    noise = np.random.default_rng(0).normal(0.0, 0.3, 3 * SR)
    return np.asarray(np.concatenate([0.3 * tone, noise]), dtype=np.float32)


def test_heuristic_frame_labels_separates_a_tone_from_noise() -> None:
    labels = heuristic_frame_labels(_tone_then_noise(), SR)

    assert labels == [SegmentLabel.SINGING] * 3 + [SegmentLabel.TALK] * 3


def test_heuristic_frame_labels_counts_the_trailing_partial_frame_and_accepts_empty_audio() -> None:
    audio = _tone_then_noise()[: int(3.5 * SR)]

    assert heuristic_frame_labels(audio, SR) == [SegmentLabel.SINGING] * 3 + [SegmentLabel.TALK]
    assert heuristic_frame_labels(np.zeros(0, dtype=np.float32), SR) == []


def test_heuristic_classifier_covers_the_whole_file_with_singing_and_talk(tmp_path: Path) -> None:
    path = tmp_path / "chunk.wav"
    sf.write(path, _tone_then_noise(), SR)

    spans = heuristic_classifier(str(path))

    assert [(s.start, s.end, s.label) for s in spans] == [
        (0.0, 3.0, SegmentLabel.SINGING),
        (3.0, 6.0, SegmentLabel.TALK),
    ]
    assert {s.model for s in spans} == {HEURISTIC_MODEL} == {"heuristic@0"}
    assert {s.confidence for s in spans} == {None}
