import pytest

from setlister.db.models import SegmentLabel
from setlister.segmentation.frames import spans_from_frame_labels

pytestmark = pytest.mark.unit

S, T = SegmentLabel.SINGING, SegmentLabel.TALK


def test_spans_from_frame_labels_groups_runs_and_averages_confidence() -> None:
    spans = spans_from_frame_labels([S, S, T, T, T, S], hop_seconds=1.0, model="fake@1")

    assert [(s.start, s.end, s.label, s.confidence, s.model) for s in spans] == [
        (0.0, 2.0, S, None, "fake@1"),
        (2.0, 5.0, T, None, "fake@1"),
        (5.0, 6.0, S, None, "fake@1"),
    ]

    scored = spans_from_frame_labels(
        [S, S, T, T, T, S], hop_seconds=0.5, model="fake@1", confidences=[0.2, 0.4, 0.5, 0.5, 1.0, 0.9]
    )

    assert [(s.start, s.end) for s in scored] == [(0.0, 1.0), (1.0, 2.5), (2.5, 3.0)]
    assert [s.confidence for s in scored] == pytest.approx([0.3, 2.0 / 3.0, 0.9])


def test_spans_from_frame_labels_rejects_mismatched_lengths_and_accepts_empty() -> None:
    assert spans_from_frame_labels([], hop_seconds=1.0, model="fake@1") == []
    with pytest.raises(ValueError, match="confidences"):
        spans_from_frame_labels([S, T], hop_seconds=1.0, model="fake@1", confidences=[0.5])
    with pytest.raises(ValueError, match="hop_seconds"):
        spans_from_frame_labels([S], hop_seconds=0.0, model="fake@1")
