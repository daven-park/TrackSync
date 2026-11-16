import pytest

from setlister.db.models import SegmentLabel
from setlister.pipeline.segment_eval import (
    LabeledSpan,
    TuningCell,
    candidate_metrics,
    choose_setting,
    frame_metrics,
)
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


def test_candidate_metrics_counts_recall_and_false_candidates_per_talk_hour() -> None:
    truth = [_truth(0, 200, S), _truth(300, 500, S), _truth(500, 4100, T)]
    predicted = [
        _predicted(10, 100, S),  # merges with the next span (1 s apart) into the candidate [10, 190)
        _predicted(101, 190, S),
        _predicted(1000, 1040, S),  # a 40 s candidate inside the talk: false
        _predicted(2000, 2010, S),  # too short to be a candidate at all
        _predicted(5000, 5100, S),  # a candidate outside every labeled span: neither a hit nor false
    ]

    metrics = candidate_metrics(truth, predicted)

    assert (metrics.songs, metrics.songs_hit, metrics.recall) == (2, 1, 0.5)
    assert (metrics.false_candidates, metrics.talk_hours, metrics.false_per_talk_hour) == (1, 1.0, 1.0)

    # Nothing to measure against: the rates are undefined, not zero.
    empty = candidate_metrics([], predicted)

    assert (empty.songs, empty.recall, empty.talk_hours, empty.false_per_talk_hour) == (0, None, 0.0, None)


def _cell(
    recall: float | None,
    false: float | None,
    *,
    smooth: int = 1,
    gap: float = 2.0,
    singing: float = 0.05,
) -> TuningCell:
    return TuningCell(
        rule="singing-only",
        singing=singing,
        speech=0.3,
        smooth_seconds=smooth,
        merge_gap_seconds=gap,
        recall=recall,
        false_per_talk_hour=false,
    )


def test_choose_setting_prefers_recall_under_the_false_candidate_cap() -> None:
    best = _cell(0.85, 0.9, singing=0.07)
    cells = [
        _cell(0.95, 1.1),  # over the cap, however good the recall
        _cell(0.7, 0.2),
        best,
        _cell(0.85, 0.9, smooth=5, singing=0.03),  # tie on recall and false: smaller smoothing wins
        _cell(0.85, 0.9, smooth=1, gap=5, singing=0.03),  # ...then the smaller gap
        _cell(0.85, 0.95),  # tie on recall: fewer false candidates wins
        _cell(None, 0.0),  # no songs to hit: not eligible
    ]

    choice = choose_setting(cells)

    assert choice.cell == best
    assert choice.target_met is True
    assert choose_setting([_cell(0.79, 0.5)]).target_met is False
    assert choose_setting([_cell(0.8, 1.0)]).target_met is True  # both bounds are inclusive


def test_choose_setting_falls_back_to_the_looser_cap_or_fails() -> None:
    loose = _cell(0.9, 1.5)

    choice = choose_setting([_cell(0.95, 2.5), loose, _cell(0.6, 1.2)])

    assert choice.cell == loose
    assert choice.target_met is False  # the fallback never claims the target, even at recall >= 0.8
    with pytest.raises(ValueError, match="no tuning cell"):
        choose_setting([_cell(0.95, 2.5), _cell(None, 0.1), _cell(0.9, None)])


def test_choose_setting_falls_back_when_the_capped_best_misses_the_recall_target() -> None:
    """A cell under the cap with almost no recall is not a choice: the looser cap's best is."""
    useless = _cell(0.09, 0.75)
    useful = _cell(0.94, 1.9, smooth=1, gap=10)

    choice = choose_setting([useless, useful, _cell(0.99, 2.6)])

    assert choice.cell == useful
    assert choice.target_met is False
