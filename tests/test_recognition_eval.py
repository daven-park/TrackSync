from pathlib import Path

import numpy as np
import pytest

from setlister.pipeline.recognition_eval import (
    AnswerKind,
    best_without,
    chunk_windows,
    load_answers,
    rank_metrics,
    rank_of,
    rejection_metrics,
    song_scores,
)

pytestmark = pytest.mark.unit


def test_load_answers_reads_song_none_and_skip_rows(tmp_path: Path) -> None:
    path = tmp_path / "answers.csv"
    path.write_text(
        "video_id,start,end,chapter,song_id\n"
        'A,1.5,25,"가수 - 노래, 라이브",it123\n'
        "B,30,50,카탈로그 밖,none\n"
        "D,55,80,매시업,skip\n",
        encoding="utf-8",
    )

    answers = load_answers(path)

    assert [answer.model_dump() for answer in answers] == [
        dict(
            video_id="A",
            start=1.5,
            end=25.0,
            chapter="가수 - 노래, 라이브",
            kind=AnswerKind.SONG,
            song_id="it123",
        ),
        dict(video_id="B", start=30.0, end=50.0, chapter="카탈로그 밖", kind=AnswerKind.NONE, song_id=None),
        dict(video_id="D", start=55.0, end=80.0, chapter="매시업", kind=AnswerKind.SKIP, song_id=None),
    ]


@pytest.mark.parametrize(
    ("duration", "window", "hop", "expected"),
    [
        (45, 20, 10, [(0, 20), (10, 30), (20, 40), (25, 45)]),
        (12, 20, 10, [(0, 12)]),
        (40, 20, 10, [(0, 20), (10, 30), (20, 40)]),
        (20, 20, 10, [(0, 20)]),
        (45, 20, 100, [(0, 20), (25, 45)]),
        (0, 20, 10, None),
        (-1, 20, 10, None),
        (45, 0, 10, None),
        (45, -1, 10, None),
        (45, 20, 0, None),
        (45, 20, -1, None),
    ],
)
def test_chunk_windows_align_the_last_window_to_the_end(
    duration: float, window: float, hop: float, expected: list[tuple[float, float]] | None
) -> None:
    if expected is None:
        with pytest.raises(ValueError):
            chunk_windows(duration, window=window, hop=hop)
    else:
        assert chunk_windows(duration, window=window, hop=hop) == expected


def test_song_scores_take_the_best_chunk_pair_per_song() -> None:
    queries = np.array([[1, 0, 0], [0, 1, 0]], dtype=np.float32)
    references = np.array([[0.6, 0, 0.8], [0, 0.8, 0.6], [1, 0, 0], [0, 0.8, 0.6]], dtype=np.float32)

    scores = song_scores(queries, references, ["a", "a", "b", "c"])

    assert [song_id for song_id, _ in scores] == ["b", "a", "c"]
    assert [score for _, score in scores] == pytest.approx([1, 0.8, 0.8])
    assert all(isinstance(score, float) for _, score in scores)


def test_rank_metrics_count_song_queries_only() -> None:
    scores = [("a", 0.9), ("b", 0.7), ("c", 0.5)]
    ranks = [rank_of(scores, "a"), rank_of(scores, "c"), rank_of(scores, "outside")]

    metrics = rank_metrics(ranks)

    assert ranks == [1, 3, None]
    assert metrics.n == 3
    assert metrics.top1 == pytest.approx(1 / 3)
    assert metrics.top5 == pytest.approx(2 / 3)
    assert metrics.mrr == pytest.approx((1 + 1 / 3) / 3)
    assert rank_metrics([]).model_dump() == dict(n=0, top1=None, top5=None, mrr=None)
    assert rank_metrics([6]).model_dump() == dict(n=1, top1=0.0, top5=0.0, mrr=1 / 6)


@pytest.mark.parametrize(
    ("positives", "negatives", "precision", "auc", "threshold", "fill"),
    [
        ([0.9, 0.8], [0.85, 0.3], 0.9, 0.75, 0.9, 0.5),
        ([0.5], [0.5], 0.5, 0.5, 0.5, 1.0),
        ([0.5], [0.5], 0.9, 0.5, None, None),
        ([0.3], [0.8], 0.9, 0.0, None, None),
        ([], [0.8], 0.9, None, None, None),
        ([0.9], [], 0.9, None, None, None),
        ([], [], 0.9, None, None, None),
        ([0.9, 0.9], [0.3], 0.9, 1.0, 0.9, 1.0),
    ],
)
def test_rejection_metrics_find_the_lowest_threshold_at_the_precision(
    positives: list[float],
    negatives: list[float],
    precision: float,
    auc: float | None,
    threshold: float | None,
    fill: float | None,
) -> None:
    metrics = rejection_metrics(positives, negatives, precision=precision)

    assert metrics.positives == len(positives)
    assert metrics.negatives == len(negatives)
    assert metrics.auc == auc
    assert metrics.threshold == threshold
    assert metrics.fill == fill


def test_best_without_drops_the_answer_song() -> None:
    scores = [("answer", 0.9), ("b", 0.8), ("c", 0.7)]

    assert best_without(scores, "answer") == 0.8
    assert best_without(scores, "outside") == 0.9
    assert best_without([("answer", 0.9)], "answer") is None
    assert best_without([], "answer") is None
