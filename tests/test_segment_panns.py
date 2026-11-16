from __future__ import annotations

import math
import sys
import types
from pathlib import Path
from typing import ClassVar

import numpy as np
import numpy.typing as npt
import pytest

from setlister.segmentation.panns import PANNS_SAMPLE_RATE, PannsScorer

pytestmark = pytest.mark.unit

CLASS_COUNT = 527
FAKE_LABELS = [f"class {i}" for i in range(CLASS_COUNT)]


class FakeSoundEventDetection:
    """`panns_inference.SoundEventDetection` stand-in: 100 frames a second plus one extra frame."""

    instances: ClassVar[list[FakeSoundEventDetection]] = []

    def __init__(self, *, checkpoint_path: str, device: str) -> None:
        self.checkpoint_path = checkpoint_path
        self.device = device
        self.window_lengths: list[int] = []
        FakeSoundEventDetection.instances.append(self)

    def inference(self, batch: npt.NDArray[np.float32]) -> npt.NDArray[np.float32]:
        assert batch.shape[0] == 1
        self.window_lengths.append(batch.shape[1])
        frames = math.ceil(batch.shape[1] / PANNS_SAMPLE_RATE * 100) + 1
        output = np.zeros((1, frames, CLASS_COUNT), dtype=np.float32)
        output[0, :, 0] = np.arange(frames) / 10_000  # the frame index inside the window, so pooling shows
        return output


@pytest.fixture
def fake_panns_inference(monkeypatch: pytest.MonkeyPatch) -> type[FakeSoundEventDetection]:
    FakeSoundEventDetection.instances = []
    module = types.ModuleType("panns_inference")
    module.__dict__.update(SoundEventDetection=FakeSoundEventDetection, labels=FAKE_LABELS)
    monkeypatch.setitem(sys.modules, "panns_inference", module)
    return FakeSoundEventDetection


def test_panns_scorer_pools_100fps_frames_to_seconds_over_30s_windows(
    fake_panns_inference: type[FakeSoundEventDetection], tmp_path: Path
) -> None:
    checkpoint = tmp_path / "model.pth"
    scorer = PannsScorer(checkpoint)

    probs = scorer(np.zeros(70 * PANNS_SAMPLE_RATE, dtype=np.float32))

    (detector,) = fake_panns_inference.instances
    assert detector.checkpoint_path == str(checkpoint)
    assert detector.device == "cpu"
    assert detector.window_lengths == [30 * PANNS_SAMPLE_RATE] * 2 + [10 * PANNS_SAMPLE_RATE]
    assert probs.shape == (70, CLASS_COUNT)
    assert probs.dtype == np.float32
    # the last frame of each second wins, and every 30 s window starts counting frames again
    assert probs[:, 0] == pytest.approx([((second % 30) * 100 + 99) / 10_000 for second in range(70)])
    assert list(scorer.class_names) == FAKE_LABELS
