"""
Weak labels and metrics for comparing segment classifiers (specs/017, reused by 021).

Pure Python: no audio, no ML library. A classifier only has to produce `SegmentSpan`s.
"""

from __future__ import annotations

import csv
import math
import re
from bisect import bisect_right
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict

from setlister.db.models import SegmentLabel
from setlister.segmentation.spans import SegmentSpan, candidate_spans, merge_segments


class Chapter(BaseModel):
    """One entry of the uploader's chapter list (yt-dlp `chapters`)."""

    model_config = ConfigDict(frozen=True)

    start: float
    end: float
    title: str


class LabeledSpan(BaseModel):
    """A stretch with a known label. Stretches we are unsure about are simply not in the list."""

    model_config = ConfigDict(frozen=True)

    start: float
    end: float
    label: SegmentLabel


class KeywordRule(BaseModel):
    model_config = ConfigDict(frozen=True)

    keyword: str  # a chapter whose title contains it...
    label: SegmentLabel | None  # ...gets this label; None means "unsure"


class WeakLabelRules(BaseModel):
    model_config = ConfigDict(frozen=True)

    song_pattern: str  # regex with groups `artist` and `title`; a match makes the chapter a song
    keywords: list[KeywordRule]  # tried in order for chapters that are not songs
    boundary_margin: float = 15.0  # seconds left unsure at both ends of a song
    unknown_tail: float = 60.0  # seconds left unsure at the chapter end when the song's length is unknown


def _song_core(chapter: Chapter, duration: float | None, rules: WeakLabelRules) -> LabeledSpan | None:
    margin = rules.boundary_margin
    if duration is None:
        end = chapter.end - rules.unknown_tail
    else:
        end = min(chapter.start + duration, chapter.end) - margin
    start = chapter.start + margin
    return LabeledSpan(start=start, end=end, label=SegmentLabel.SINGING) if end > start else None


def weak_labels(
    chapters: Sequence[Chapter], rules: WeakLabelRules, durations: Mapping[str, float]
) -> list[LabeledSpan]:
    """
    Song chapters (title matches the pattern) become `singing` for the original song's length from the chapter
    start, minus the margins; `durations` is keyed by the exact chapter title. Other chapters take the first
    matching keyword's label for their whole length. Everything else is unsure and left out.
    """
    song = re.compile(rules.song_pattern)
    spans: list[LabeledSpan] = []
    for chapter in chapters:
        if song.match(chapter.title):
            core = _song_core(chapter, durations.get(chapter.title), rules)
            if core is not None:
                spans.append(core)
            continue
        label = next((rule.label for rule in rules.keywords if rule.keyword in chapter.title), None)
        if label is not None:
            spans.append(LabeledSpan(start=chapter.start, end=chapter.end, label=label))
    return spans


def write_labels_csv(path: Path, spans: Sequence[LabeledSpan]) -> None:
    """`start,end,label` with seconds to the millisecond, one labeled span per row."""
    with path.open("w", newline="") as file:
        writer = csv.writer(file, lineterminator="\n")
        writer.writerow(["start", "end", "label"])
        writer.writerows((f"{span.start:.3f}", f"{span.end:.3f}", span.label.value) for span in spans)


def read_labels_csv(path: Path) -> list[LabeledSpan]:
    with path.open(newline="") as file:
        return [
            LabeledSpan(start=float(row["start"]), end=float(row["end"]), label=SegmentLabel(row["label"]))
            for row in csv.DictReader(file)
        ]


class FrameMetrics(BaseModel):
    model_config = ConfigDict(frozen=True)

    # truth label (singing/talk/bgm) -> predicted label (all four) -> number of frames
    confusion: dict[str, dict[str, int]]
    singing_precision: float | None  # None when nothing was predicted as singing
    singing_recall: float | None  # None when the truth has no singing


def _label_at(time: float, starts: list[float], spans: list[SegmentSpan]) -> SegmentLabel:
    """The predicted label at `time`; with no covering span the classifier said nothing, i.e. talk."""
    index = bisect_right(starts, time) - 1
    if index >= 0 and time < spans[index].end:
        return spans[index].label
    return SegmentLabel.TALK


def frame_metrics(
    truth: Sequence[LabeledSpan], predicted: Sequence[SegmentSpan], *, hop_seconds: float = 1.0
) -> FrameMetrics:
    """
    Confusion over the frames whose centre lies inside a labeled span; frames outside every labeled span
    (the unsure ones) are not counted. Frame i covers [i*hop, (i+1)*hop).
    """
    spans = sorted(predicted, key=lambda span: span.start)
    starts = [span.start for span in spans]
    confusion = {
        label.value: dict.fromkeys((member.value for member in SegmentLabel), 0)
        for label in (SegmentLabel.SINGING, SegmentLabel.TALK, SegmentLabel.BGM)
    }
    for item in truth:
        first = math.ceil(item.start / hop_seconds - 0.5)
        last = math.ceil(item.end / hop_seconds - 0.5)
        for frame in range(first, last):
            guess = _label_at((frame + 0.5) * hop_seconds, starts, spans)
            confusion[item.label.value][guess.value] += 1
    sung = sum(confusion["singing"].values())
    predicted_singing = sum(row["singing"] for row in confusion.values())
    hits = confusion["singing"]["singing"]
    return FrameMetrics(
        confusion=confusion,
        singing_precision=hits / predicted_singing if predicted_singing else None,
        singing_recall=hits / sung if sung else None,
    )


class CandidateMetrics(BaseModel):
    model_config = ConfigDict(frozen=True)

    songs: int  # labeled singing spans
    songs_hit: int  # ...that a track candidate overlaps by at least half of their length
    recall: float | None  # None when there are no songs
    false_candidates: int  # candidates that lie at least half inside labeled talk
    talk_hours: float
    false_per_talk_hour: float | None  # None when there is no labeled talk


def _overlap(start: float, end: float, spans: Sequence[LabeledSpan | SegmentSpan]) -> float:
    return sum(max(0.0, min(end, span.end) - max(start, span.start)) for span in spans)


def candidate_metrics(truth: Sequence[LabeledSpan], predicted: Sequence[SegmentSpan]) -> CandidateMetrics:
    """What 015 would make of the predictions: its merged `singing` candidates against the labeled spans."""
    candidates = candidate_spans(merge_segments(list(predicted)))
    songs = [item for item in truth if item.label == SegmentLabel.SINGING]
    talk = [item for item in truth if item.label == SegmentLabel.TALK]
    hit = sum(_overlap(song.start, song.end, candidates) >= (song.end - song.start) / 2 for song in songs)
    false = sum(_overlap(c.start, c.end, talk) >= (c.end - c.start) / 2 for c in candidates)
    talk_hours = sum(item.end - item.start for item in talk) / 3600
    return CandidateMetrics(
        songs=len(songs),
        songs_hit=hit,
        recall=hit / len(songs) if songs else None,
        false_candidates=false,
        talk_hours=talk_hours,
        false_per_talk_hour=false / talk_hours if talk_hours else None,
    )


CandidateRule = Literal["singing-only", "music-present"]  # music-present: singing, humming and bgm all count


class TuningCell(BaseModel):
    """One point of the specs/018 grid with what it scored over the labeled videos."""

    model_config = ConfigDict(frozen=True)

    rule: CandidateRule
    singing: float
    speech: float
    smooth_seconds: int
    merge_gap_seconds: float
    recall: float | None
    false_per_talk_hour: float | None


class TuningChoice(BaseModel):
    model_config = ConfigDict(frozen=True)

    cell: TuningCell
    target_met: bool


def _best_under(cells: Sequence[TuningCell], false_cap: float) -> TuningCell | None:
    """Highest recall among cells within the cap; ties go to fewer false candidates, then smaller windows."""
    eligible = [
        (cell, cell.recall, cell.false_per_talk_hour)
        for cell in cells
        if cell.recall is not None
        and cell.false_per_talk_hour is not None
        and cell.false_per_talk_hour <= false_cap
    ]
    best = min(
        eligible, key=lambda e: (-e[1], e[2], e[0].smooth_seconds, e[0].merge_gap_seconds), default=None
    )
    return best[0] if best else None


def choose_setting(
    cells: Sequence[TuningCell],
    *,
    max_false: float = 1.0,
    fallback_false: float = 2.0,
    min_recall: float = 0.8,
) -> TuningChoice:
    """
    The specs/018 R1 decision rule. Best recall within `max_false` false candidates per talk hour; the target
    is met when that recall reaches `min_recall`. Otherwise (no such cell, or its recall is too low) the best
    within `fallback_false`, never "met". With none of those either, there is nothing to choose.
    """
    best = _best_under(cells, max_false)
    if best is not None and (best.recall or 0.0) >= min_recall:
        return TuningChoice(cell=best, target_met=True)
    fallback = _best_under(cells, fallback_false)
    if fallback is None:
        raise ValueError(f"no tuning cell has at most {fallback_false} false candidates per talk hour")
    return TuningChoice(cell=fallback, target_met=False)
