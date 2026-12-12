import numpy as np
import pytest

from setlister.db.models import SegmentLabel
from setlister.segmentation.audioset import (
    HUMMING_CLASSES,
    MUSIC_CLASSES,
    SINGING_CLASSES,
    SPEECH_CLASSES,
    AudioSetThresholds,
    labels_from_audioset,
)

pytestmark = pytest.mark.unit

# An unrelated class goes first and last so the group scores must be picked by name, not by position.
CLASS_NAMES = ["Dog", *SINGING_CLASSES, *HUMMING_CLASSES, *SPEECH_CLASSES, *MUSIC_CLASSES, "Silence"]


def _frame(**scores: float) -> list[float]:
    """One frame: group -> probability on its last class, 0 elsewhere (Dog and Silence stay loud)."""
    last = {
        "sing": SINGING_CLASSES[-1],
        "hum": HUMMING_CLASSES[-1],
        "speech": SPEECH_CLASSES[-1],
        "music": MUSIC_CLASSES[-1],
    }
    row = dict.fromkeys(CLASS_NAMES, 0.0) | {"Dog": 0.99, "Silence": 0.99}
    for group, probability in scores.items():
        row[last[group]] = probability
    return [row[name] for name in CLASS_NAMES]


@pytest.mark.parametrize(
    ("frame", "thresholds", "label", "confidence"),
    [
        pytest.param(
            _frame(sing=0.6, speech=0.2), AudioSetThresholds(), SegmentLabel.SINGING, 0.6, id="singing"
        ),
        pytest.param(
            _frame(sing=0.3, speech=0.3),
            AudioSetThresholds(),
            SegmentLabel.SINGING,
            0.3,
            id="singing-ties-speech",
        ),
        pytest.param(
            _frame(sing=0.6, speech=0.7),
            AudioSetThresholds(),
            SegmentLabel.TALK,
            0.7,
            id="singing-loses-to-speech",
        ),
        pytest.param(
            _frame(sing=0.2, speech=0.1),
            AudioSetThresholds(),
            SegmentLabel.TALK,
            0.1,
            id="singing-below-threshold",
        ),
        pytest.param(
            _frame(sing=0.2, speech=0.1),
            AudioSetThresholds(singing=0.1),
            SegmentLabel.SINGING,
            0.2,
            id="singing-threshold-is-an-argument",
        ),
        pytest.param(
            _frame(hum=0.5, speech=0.2), AudioSetThresholds(), SegmentLabel.HUMMING, 0.5, id="humming"
        ),
        pytest.param(
            _frame(hum=0.5, speech=0.6),
            AudioSetThresholds(),
            SegmentLabel.TALK,
            0.6,
            id="humming-loses-to-speech",
        ),
        pytest.param(_frame(music=0.8, speech=0.1), AudioSetThresholds(), SegmentLabel.BGM, 0.8, id="bgm"),
        pytest.param(
            _frame(music=0.8, speech=0.4),
            AudioSetThresholds(),
            SegmentLabel.TALK,
            0.4,
            id="music-with-speech",
        ),
        pytest.param(
            _frame(music=0.4, speech=0.1),
            AudioSetThresholds(),
            SegmentLabel.TALK,
            0.1,
            id="music-below-threshold",
        ),
        pytest.param(_frame(speech=0.9), AudioSetThresholds(), SegmentLabel.TALK, 0.9, id="talk"),
    ],
)
def test_labels_from_audioset_applies_the_decision_order(
    frame: list[float], thresholds: AudioSetThresholds, label: SegmentLabel, confidence: float
) -> None:
    labels, confidences = labels_from_audioset(np.array([frame], dtype=np.float32), CLASS_NAMES, thresholds)

    assert labels == [label]
    assert confidences == pytest.approx([confidence])


def test_labels_from_audioset_names_the_missing_classes() -> None:
    names = [name for name in CLASS_NAMES if name not in ("Singing", "Humming")]
    probs = np.zeros((1, len(names)), dtype=np.float32)

    with pytest.raises(ValueError, match="Singing") as error:
        labels_from_audioset(probs, names)

    assert "Humming" in str(error.value)


def _singing_run_with_a_dip() -> np.ndarray:
    """Five frames of strong singing with one low-probability frame in the middle."""
    return np.array(
        [_frame(sing=0.6), _frame(sing=0.6), _frame(sing=0.0), _frame(sing=0.6), _frame(sing=0.6)],
        dtype=np.float32,
    )


def test_labels_from_audioset_smooths_group_scores_with_a_median_window() -> None:
    probs = _singing_run_with_a_dip()

    raw, _ = labels_from_audioset(probs, CLASS_NAMES, smooth_seconds=1)
    smoothed, confidences = labels_from_audioset(probs, CLASS_NAMES, smooth_seconds=3)

    assert raw[2] == SegmentLabel.TALK
    assert smoothed == [SegmentLabel.SINGING] * 5
    assert confidences == pytest.approx([0.6] * 5)  # edge padding keeps the first and last frames


@pytest.mark.parametrize("smooth_seconds", [0, -1, 2, 4])
def test_labels_from_audioset_rejects_even_or_non_positive_smoothing(smooth_seconds: int) -> None:
    probs = np.zeros((3, len(CLASS_NAMES)), dtype=np.float32)

    with pytest.raises(ValueError, match="smooth_seconds"):
        labels_from_audioset(probs, CLASS_NAMES, smooth_seconds=smooth_seconds)
