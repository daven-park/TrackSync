"""Pure scoring and answer-key helpers for the cover-song embedding comparison."""

from __future__ import annotations

import csv
from enum import StrEnum
from pathlib import Path

from pydantic import BaseModel, ConfigDict


class AnswerKind(StrEnum):
    SONG = "song"
    NONE = "none"
    SKIP = "skip"


class Answer(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    video_id: str
    start: float
    end: float
    chapter: str
    kind: AnswerKind
    song_id: str | None


def load_answers(path: Path) -> list[Answer]:
    """Read the CSV in row order, distinguishing catalog songs, misses and skipped chapters."""
    answers: list[Answer] = []
    with path.open(encoding="utf-8", newline="") as file:
        for row in csv.DictReader(file):
            song_id = row["song_id"]
            kind = AnswerKind(song_id) if song_id in (AnswerKind.NONE, AnswerKind.SKIP) else AnswerKind.SONG
            answers.append(
                Answer(
                    video_id=row["video_id"],
                    start=float(row["start"]),
                    end=float(row["end"]),
                    chapter=row["chapter"],
                    kind=kind,
                    song_id=song_id if kind == AnswerKind.SONG else None,
                )
            )
    return answers


def chunk_windows(duration: float, *, window: float, hop: float) -> list[tuple[float, float]]:
    """Cover the end exactly, retaining a single short window for short recordings."""
    if duration <= 0 or window <= 0 or hop <= 0:
        raise ValueError("duration, window and hop must be positive")
    if duration < window:
        return [(0.0, duration)]
    windows: list[tuple[float, float]] = []
    start = 0.0
    while start + window <= duration:
        windows.append((start, start + window))
        start += hop
    if windows[-1][1] < duration:
        windows.append((duration - window, duration))
    return windows
