from pathlib import Path

import pytest

from setlister.db.models import SegmentLabel
from setlister.pipeline.segment_eval import (
    Chapter,
    KeywordRule,
    LabeledSpan,
    WeakLabelRules,
    read_labels_csv,
    weak_labels,
    write_labels_csv,
)

pytestmark = pytest.mark.unit

RULES = WeakLabelRules(
    song_pattern=r"^(?P<artist>[^|]+?) - (?P<title>[^|]+?)(?: \|.*)?$",
    keywords=[
        KeywordRule(keyword="중간 멘트", label=SegmentLabel.TALK),
        KeywordRule(keyword="방송 시작", label=None),
    ],
)


def _span(start: float, end: float, label: SegmentLabel) -> LabeledSpan:
    return LabeledSpan(start=start, end=end, label=label)


def test_weak_labels_core_keywords_and_unknown_durations() -> None:
    chapters = [
        Chapter(start=0, end=300, title="방송 시작"),
        Chapter(start=300, end=600, title="이무진 - 에피소드"),
        Chapter(start=600, end=900, title="중간 멘트"),
        Chapter(start=900, end=1100, title="X - Y"),
        Chapter(start=1100, end=1200, title="아무 규칙에도 안 걸리는 제목"),
    ]

    spans = weak_labels(chapters, RULES, {"이무진 - 에피소드": 205.0})

    # Known length: 15 s off both ends. Unknown length: 15 s off the start and 60 s off the chapter end.
    # The talk keyword labels the whole chapter; a null keyword and no match both leave a chapter unlabeled.
    assert spans == [
        _span(315, 490, SegmentLabel.SINGING),
        _span(600, 900, SegmentLabel.TALK),
        _span(915, 1040, SegmentLabel.SINGING),
    ]


def test_weak_labels_cut_the_core_at_the_chapter_end_for_a_short_chapter() -> None:
    chapters = [
        Chapter(start=0, end=100, title="A - B"),  # next song starts before the original length is over
        Chapter(start=100, end=140, title="C - D"),  # unknown length, chapter shorter than margin + tail
        Chapter(start=140, end=150, title="E - F"),  # known length, chapter shorter than two margins
    ]

    spans = weak_labels(chapters, RULES, {"A - B": 200.0, "E - F": 300.0})

    assert spans == [_span(15, 85, SegmentLabel.SINGING)]


def test_labels_csv_round_trips_with_three_decimals(tmp_path: Path) -> None:
    spans = [
        _span(315, 490.5, SegmentLabel.SINGING),
        _span(600, 900.125, SegmentLabel.TALK),
        _span(1000, 1040, SegmentLabel.BGM),
    ]
    path = tmp_path / "labels.csv"

    write_labels_csv(path, spans)

    assert path.read_text().splitlines() == [
        "start,end,label",
        "315.000,490.500,singing",
        "600.000,900.125,talk",
        "1000.000,1040.000,bgm",
    ]
    assert read_labels_csv(path) == spans
