from __future__ import annotations

import math
import sys
import types
from pathlib import Path
from typing import ClassVar

import numpy as np
import numpy.typing as npt
import pytest
import soundfile as sf

from setlister.db.models import SegmentLabel
from setlister.segmentation import panns
from setlister.segmentation.audioset import (
    HUMMING_CLASSES,
    MUSIC_CLASSES,
    SINGING_CLASSES,
    SPEECH_CLASSES,
)
from setlister.segmentation.panns import (
    CHECKPOINT_ENV,
    DEFAULT_CHECKPOINT,
    PANNS_MODEL,
    PANNS_SAMPLE_RATE,
    PannsScorer,
    classify,
    frame_labels,
    panns_classifier,
)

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
    checkpoint.touch()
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


def test_panns_scorer_pads_a_sub_second_final_piece(
    fake_panns_inference: type[FakeSoundEventDetection], tmp_path: Path
) -> None:
    checkpoint = tmp_path / "model.pth"
    checkpoint.touch()
    scorer = PannsScorer(checkpoint)

    probs = scorer(np.zeros(30 * PANNS_SAMPLE_RATE + 10, dtype=np.float32))

    (detector,) = fake_panns_inference.instances
    assert detector.window_lengths == [30 * PANNS_SAMPLE_RATE, PANNS_SAMPLE_RATE]
    assert probs.shape == (31, CLASS_COUNT)


def test_panns_scorer_names_the_missing_checkpoint_and_env_var(tmp_path: Path) -> None:
    missing = tmp_path / "missing.pth"

    with pytest.raises(FileNotFoundError) as error:
        PannsScorer(missing)

    message = str(error.value)
    assert str(missing) in message
    assert "SETLISTER_PANNS_CHECKPOINT" in message
    assert "curl -L -o" in message
    assert "Cnn14_DecisionLevelMax" in message
    assert Path.home() / "panns_data" / "Cnn14_DecisionLevelMax.pth" == DEFAULT_CHECKPOINT


class CountingScorer:
    built: ClassVar[list[Path]] = []

    def __init__(self, checkpoint: Path) -> None:
        CountingScorer.built.append(checkpoint)


def test_panns_classifier_builds_the_scorer_once(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    CountingScorer.built = []
    monkeypatch.setattr(panns, "PannsScorer", CountingScorer)
    monkeypatch.setattr(panns, "_SCORER", None)
    monkeypatch.setattr(panns, "classify", lambda path, scorer: [])
    monkeypatch.setenv(CHECKPOINT_ENV, str(tmp_path / "custom.pth"))

    panns_classifier("first.wav")
    panns_classifier("second.wav")

    assert CountingScorer.built == [tmp_path / "custom.pth"]


GROUP_NAMES = ["Dog", *SINGING_CLASSES, *HUMMING_CLASSES, *SPEECH_CLASSES, *MUSIC_CLASSES]


def _probs(*seconds: dict[str, float]) -> npt.NDArray[np.float32]:
    """One row per second: a class name -> probability, everything else 0."""
    return np.array([[row.get(name, 0.0) for name in GROUP_NAMES] for row in seconds], dtype=np.float32)


class FakeScorer:
    class_names = GROUP_NAMES

    def __init__(self, probs: npt.NDArray[np.float32]) -> None:
        self.probs = probs
        self.heard: list[int] = []

    def __call__(self, samples: npt.NDArray[np.float32]) -> npt.NDArray[np.float32]:
        self.heard.append(len(samples))
        return self.probs


def test_classify_covers_the_chunk_with_production_labels_and_mean_confidence(tmp_path: Path) -> None:
    path = tmp_path / "chunk.wav"
    sf.write(path, np.random.default_rng(0).normal(0.0, 0.1, 3 * 22050), 22050)
    # singing 0.6 and 0.06 (both over the 0.05 cut-off), then speech
    scorer = FakeScorer(_probs({"Singing": 0.6}, {"Singing": 0.06}, {"Speech": 0.9}))

    spans = classify(str(path), scorer)

    assert scorer.heard == [3 * PANNS_SAMPLE_RATE]  # the 22.05 kHz file was resampled to 32 kHz
    assert [(s.start, s.end, s.label, s.model) for s in spans] == [
        (0, 2, SegmentLabel.SINGING, PANNS_MODEL),
        (2, 3, SegmentLabel.TALK, PANNS_MODEL),
    ]
    assert PANNS_MODEL == "panns@1"
    assert [s.confidence for s in spans] == pytest.approx([0.33, 0.9])


def test_frame_labels_folds_humming_and_bgm_into_singing_only_for_the_music_present_rule(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    probs = _probs({"Humming": 0.5}, {"Music": 0.9}, {"Speech": 0.9})

    singing_only, _ = frame_labels(probs, GROUP_NAMES)
    monkeypatch.setattr(panns, "PANNS_MUSIC_IS_SINGING", True)
    music_present, _ = frame_labels(probs, GROUP_NAMES)

    assert singing_only == [SegmentLabel.HUMMING, SegmentLabel.BGM, SegmentLabel.TALK]
    assert music_present == [SegmentLabel.SINGING, SegmentLabel.SINGING, SegmentLabel.TALK]


@pytest.mark.parametrize(("prefix", "tail"), [(30, 180), (0, 223)])
def test_panns_pads_subsecond_tail(
    fake_panns_inference: type[FakeSoundEventDetection], tmp_path: Path, prefix: int, tail: int
) -> None:
    checkpoint = tmp_path / "model.pth"
    checkpoint.touch()
    scorer = PannsScorer(checkpoint)
    result = scorer(np.ones(prefix * PANNS_SAMPLE_RATE + tail, dtype=np.float32))
    assert fake_panns_inference.instances[0].window_lengths[-1] == PANNS_SAMPLE_RATE
    assert result.shape == (prefix + 1, CLASS_COUNT)
