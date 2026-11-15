import pytest

from setlister.db.models import SegmentLabel
from setlister.pipeline.segment_eval import LabeledSpan, frame_metrics
from setlister.segmentation.spans import SegmentSpan

pytestmark = pytest.mark.unit

S, T = SegmentLabel.SINGING, SegmentLabel.TALK


def _truth(start: float, end: float, label: SegmentLabel) -> LabeledSpan:
    return LabeledSpan(start=start, end=end, label=label)


def _predicted(start: float, end: float, label: SegmentLabel) -> SegmentSpan:
    return SegmentSpan(start=start, end=end, label=label, confidence=None, model="fake@1")


def _row(**counts: int) -> dict[str, int]:
    return {"singing": 0, "humming": 0, "talk": 0, "bgm": 0} | counts


def test_frame_metrics_counts_a_confusion_matrix_over_labeled_frames_only() -> None:
    metrics = frame_metrics(
        [_truth(0, 100, S), _truth(100, 200, T)], [_predicted(0, 90, S), _predicted(90, 200, T)]
    )

    assert metrics.confusion == {
        "singing": _row(singing=90, talk=10),
        "talk": _row(talk=100),
        "bgm": _row(),
    }
    assert metrics.singing_precision == 1.0
    assert metrics.singing_recall == 0.9

    # 10-20 s is not in the truth (unsure), so it is not counted; frames with no prediction count as talk.
    partial = frame_metrics([_truth(0, 10, S), _truth(20, 30, T)], [_predicted(0, 5, S)])

    assert partial.confusion == {"singing": _row(singing=5, talk=5), "talk": _row(talk=10), "bgm": _row()}
    assert partial.singing_precision == 1.0
    assert partial.singing_recall == 0.5

    # No singing predicted, none in the truth: both rates are undefined, not zero.
    silent = frame_metrics([_truth(0, 10, T)], [])

    assert (silent.singing_precision, silent.singing_recall) == (None, None)
    assert silent.confusion["talk"] == _row(talk=10)

    wrong = frame_metrics([_truth(0, 10, T)], [_predicted(0, 4, S)])

    assert (wrong.singing_precision, wrong.singing_recall) == (0.0, None)
