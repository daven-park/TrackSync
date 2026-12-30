from __future__ import annotations

import logging
import math
import time
from collections.abc import Callable, Sequence
from enum import StrEnum
from pathlib import Path
from typing import Protocol

from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session

from setlister.catalog.models import Song
from setlister.db.models import ChunkRecord, ChunkStatus, TrackRecord
from setlister.tracklist.service import save_track_suggestions

RECOGNITION_WINDOW_SECONDS = 20.0
RECOGNITION_SPAN_SECONDS = 120.0
WINDOW_OFFSETS = (0.0, 20.0, 40.0, 60.0, 80.0, 100.0)
logger = logging.getLogger(__name__)


class RecognitionMode(StrEnum):
    OFF = "off"
    SUGGEST = "suggest"


class RankedSong(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    song: Song
    score: float


class SongRanker(Protocol):
    """Rank the 20-second window at the given file offset by descending score. Invalid input returns []."""

    @property
    def model(self) -> str: ...  # pragma: no cover

    def rank(self, audio: Path, start: float) -> list[RankedSong]: ...  # pragma: no cover


class RecognitionPolicy(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    mode: RecognitionMode = RecognitionMode.OFF
    top_k: int = Field(default=3, ge=1, le=5)


class SkipReason(StrEnum):
    NO_WINDOW = "no_window"
    EMPTY = "empty"
    FAILED = "failed"


class RecognitionStats(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    mode: RecognitionMode
    model: str | None
    top_k: int
    candidates: int
    ranked: int
    skipped: dict[SkipReason, int]
    suggestions_saved: int
    window_seconds: list[float] | None


def combine_stats(stats: Sequence[RecognitionStats], *, candidates: int, top_k: int) -> RecognitionStats:
    active = [item for item in stats if item.mode is RecognitionMode.SUGGEST]
    if not active:
        return RecognitionStats(
            mode=RecognitionMode.OFF,
            model=None,
            top_k=top_k,
            candidates=candidates,
            ranked=0,
            skipped={},
            suggestions_saved=0,
            window_seconds=None,
        )
    return RecognitionStats(
        mode=RecognitionMode.SUGGEST,
        model=active[0].model,
        top_k=active[0].top_k,
        candidates=candidates,
        ranked=sum(item.ranked for item in active),
        skipped={reason: sum(item.skipped.get(reason, 0) for item in active) for reason in SkipReason},
        suggestions_saved=sum(item.suggestions_saved for item in active),
        window_seconds=[seconds for item in active for seconds in (item.window_seconds or [])],
    )


def _select_windows(chunks: list[ChunkRecord], track: TrackRecord) -> list[tuple[Path, float]]:
    selected: tuple[Path, float, float] | None = None
    start_time = track.start_time
    for chunk in chunks:
        start, end = chunk.start_time, chunk.end_time
        if chunk.status is not ChunkStatus.DONE or start is None or end is None:
            continue
        audio = Path(chunk.audio_path)
        if (
            start <= start_time
            and start_time + RECOGNITION_WINDOW_SECONDS <= end
            and audio.is_file()
            and (selected is None or end > selected[2])
        ):
            selected = audio, start, end
    if selected is None:
        return []
    audio, start, end = selected
    span = min(
        RECOGNITION_SPAN_SECONDS,
        end - start_time,
        track.end_time - start_time if track.end_time is not None else RECOGNITION_SPAN_SECONDS,
    )
    return [
        (audio, start_time - start + offset)
        for offset in WINDOW_OFFSETS
        if offset == 0 or offset + RECOGNITION_WINDOW_SECONDS <= span
    ]


def _top_songs(results: list[RankedSong], top_k: int) -> list[RankedSong]:
    songs: list[RankedSong] = []
    seen: set[str] = set()
    for result in results:
        song = result.song
        if song.song_id in seen:
            continue
        seen.add(song.song_id)
        songs.append(result)
        if len(songs) == top_k:
            break
    return songs


def _merge(results: Sequence[list[RankedSong]]) -> list[RankedSong]:
    ranked = sorted(
        [result for window in results for result in window],
        key=lambda result: (-result.score, result.song.song_id),
    )
    return _top_songs(ranked, len(ranked))


def recognize_candidates(
    session: Session,
    ranker: SongRanker | None,
    policy: RecognitionPolicy,
    chunks: list[ChunkRecord],
    candidates: list[TrackRecord],
    *,
    clock: Callable[[], float] = time.perf_counter,
) -> RecognitionStats:
    if policy.mode is RecognitionMode.OFF or ranker is None:
        return RecognitionStats(
            mode=RecognitionMode.OFF,
            model=None,
            top_k=policy.top_k,
            candidates=len(candidates),
            ranked=0,
            skipped={},
            suggestions_saved=0,
            window_seconds=None,
        )

    skipped = dict.fromkeys(SkipReason, 0)
    ranked = suggestions_saved = 0
    window_seconds: list[float] = []
    for track in candidates:
        windows = _select_windows(chunks, track)
        if not windows:
            skipped[SkipReason.NO_WINDOW] += 1
            continue

        results: list[list[RankedSong]] = []
        try:
            for window in windows:
                t0 = clock()
                try:
                    results.append(ranker.rank(*window))
                finally:
                    window_seconds.append(clock() - t0)
        except Exception:
            logger.warning("Song recognition failed for track %d", track.id, exc_info=True)
            skipped[SkipReason.FAILED] += 1
            continue
        if not any(results):
            skipped[SkipReason.EMPTY] += 1
            continue

        top = _top_songs(_merge(results), policy.top_k)
        save_track_suggestions(
            session, track, [result.song for result in top], [result.score for result in top]
        )
        ranked += 1
        suggestions_saved += len(top)

    if candidates:
        logger.info(
            "Song suggestions for source %d: %d candidates, %d ranked, "
            "skipped %d no_window / %d empty / %d failed, %d windows, inference %.1fs",
            candidates[0].source_id,
            len(candidates),
            ranked,
            skipped[SkipReason.NO_WINDOW],
            skipped[SkipReason.EMPTY],
            skipped[SkipReason.FAILED],
            len(window_seconds),
            math.fsum(window_seconds),
        )

    return RecognitionStats(
        mode=RecognitionMode.SUGGEST,
        model=ranker.model,
        top_k=policy.top_k,
        candidates=len(candidates),
        ranked=ranked,
        skipped=skipped,
        suggestions_saved=suggestions_saved,
        window_seconds=window_seconds,
    )
