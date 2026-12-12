"""Pure scoring and answer-key helpers for the cover-song embedding comparison."""

from __future__ import annotations

import csv
from collections.abc import Sequence
from enum import StrEnum
from pathlib import Path

import numpy as np
import numpy.typing as npt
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


def song_scores(
    query: npt.NDArray[np.float32],
    references: npt.NDArray[np.float32],
    reference_ids: Sequence[str],
) -> list[tuple[str, float]]:
    """Rank songs by their best query/reference chunk pair, breaking ties by song id."""
    chunk_scores = (query @ references.T).max(axis=0)
    best: dict[str, float] = {}
    for song_id, score in zip(reference_ids, chunk_scores, strict=True):
        best[song_id] = max(best.get(song_id, float("-inf")), float(score))
    return sorted(best.items(), key=lambda item: (-item[1], item[0]))


def rank_of(scores: Sequence[tuple[str, float]], song_id: str) -> int | None:
    return next((rank for rank, (candidate, _) in enumerate(scores, start=1) if candidate == song_id), None)


class RankMetrics(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    n: int
    top1: float | None
    top5: float | None
    mrr: float | None


def rank_metrics(ranks: Sequence[int | None]) -> RankMetrics:
    """The caller supplies only SONG queries; missing ranks contribute zero."""
    n = len(ranks)
    if not n:
        return RankMetrics(n=0, top1=None, top5=None, mrr=None)
    return RankMetrics(
        n=n,
        top1=sum(rank == 1 for rank in ranks) / n,
        top5=sum(rank is not None and rank <= 5 for rank in ranks) / n,
        mrr=sum(1 / rank if rank is not None else 0.0 for rank in ranks) / n,
    )


def best_without(scores: Sequence[tuple[str, float]], song_id: str) -> float | None:
    """The best remaining score simulates a catalog lacking the answer song."""
    return max((score for candidate, score in scores if candidate != song_id), default=None)


class RejectionMetrics(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    positives: int
    negatives: int
    auc: float | None
    threshold: float | None
    fill: float | None


def rejection_metrics(
    positives: Sequence[float], negatives: Sequence[float], *, precision: float = 0.9
) -> RejectionMetrics:
    """Pairwise AUC and the lowest observed score meeting the requested precision."""
    n_positive, n_negative = len(positives), len(negatives)
    if not n_positive or not n_negative:
        return RejectionMetrics(
            positives=n_positive, negatives=n_negative, auc=None, threshold=None, fill=None
        )
    positive = np.asarray(positives, dtype=np.float64)
    negative = np.asarray(negatives, dtype=np.float64)
    greater = positive[:, None] > negative[None, :]
    tied = positive[:, None] == negative[None, :]
    auc = float(np.mean(greater + 0.5 * tied))
    threshold: float | None = None
    fill: float | None = None
    for score in sorted(set(positives) | set(negatives)):
        true_positive = int(np.count_nonzero(positive >= score))
        false_positive = int(np.count_nonzero(negative >= score))
        if true_positive / (true_positive + false_positive) >= precision:
            threshold, fill = score, true_positive / n_positive
            break
    return RejectionMetrics(
        positives=n_positive, negatives=n_negative, auc=auc, threshold=threshold, fill=fill
    )
