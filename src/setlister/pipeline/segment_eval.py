"""
Weak labels and metrics for comparing segment classifiers (specs/017, reused by 021).

Pure Python: no audio, no ML library. A classifier only has to produce `SegmentSpan`s.
"""

from __future__ import annotations

import csv
import re
from collections.abc import Mapping, Sequence
from pathlib import Path

from pydantic import BaseModel, ConfigDict

from setlister.db.models import SegmentLabel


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
