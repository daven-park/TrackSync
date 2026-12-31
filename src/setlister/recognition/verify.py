from __future__ import annotations

from collections.abc import Sequence
from enum import StrEnum

import numpy as np
import numpy.typing as npt

from setlister.catalog.itunes import ItunesError
from setlister.catalog.models import ItunesTrack
from setlister.catalog.resolve import ResolvedSong, TrackSource
from setlister.catalog.text import core_title
from setlister.recognition.clews import normalized

SPAN_LEAD_SECONDS = 15.0
SPAN_MAX_SECONDS = 300.0
WINDOW_SECONDS = 20.0
WINDOW_HOP_SECONDS = 10.0
VERIFIED_SCORE = 0.70
KEEP_SCORE = 0.50
REPLACE_SCORE = 0.80
MAX_ALTERNATIVES = 12


class Verdict(StrEnum):
    VERIFIED = "verified"
    UNCLEAR = "unclear"
    WRONG = "wrong"
    SKIPPED = "skipped"


def span_for(seconds: float, next_seconds: float | None) -> tuple[float, float]:
    start = max(0.0, seconds - SPAN_LEAD_SECONDS)
    end = seconds + SPAN_MAX_SECONDS if next_seconds is None else next_seconds
    return start, min(SPAN_MAX_SECONDS, end - start)


def window_starts(length: float) -> list[tuple[float, float]]:
    if length < WINDOW_SECONDS:
        return [(0.0, length)]
    count = int((length - WINDOW_SECONDS) // WINDOW_HOP_SECONDS) + 1
    return [
        (index * WINDOW_HOP_SECONDS, index * WINDOW_HOP_SECONDS + WINDOW_SECONDS) for index in range(count)
    ]


def best_score(queries: npt.NDArray[np.float32], references: npt.NDArray[np.float32]) -> float:
    return float((normalized(queries) @ normalized(references).T).max())


def judge(scores: Sequence[float]) -> Verdict:
    if not scores:
        return Verdict.SKIPPED
    best = max(scores)
    if best >= VERIFIED_SCORE:
        return Verdict.VERIFIED
    if best >= KEEP_SCORE:
        return Verdict.UNCLEAR
    return Verdict.WRONG


def pick_replacement(scored: Sequence[tuple[ResolvedSong, float]]) -> tuple[ResolvedSong, float] | None:
    best = max(scored, key=lambda item: item[1], default=None)
    return best if best is not None and best[1] >= REPLACE_SCORE else None


def alternatives(titles: Sequence[str], client: TrackSource, exclude_id: int) -> list[ResolvedSong]:
    tracks: dict[int, ItunesTrack] = {}
    for title in titles[:2]:
        for track in client.search_tracks(title, country="US"):
            tracks.setdefault(track.trackId, track)
    wanted = {core_title(title) for title in titles}
    candidates = [
        (track, track.previewUrl)
        for track in tracks.values()
        if track.trackId != exclude_id
        and core_title(track.trackName) in wanted
        and isinstance(track.previewUrl, str)
    ][:MAX_ALTERNATIVES]
    if not candidates:
        return []
    try:
        korean = {
            track.trackId: track
            for track in client.lookup_tracks([track.trackId for track, _ in candidates], country="KR")
        }
    except ItunesError:
        korean = {}
    result: list[ResolvedSong] = []
    for track, preview in candidates:
        localized = korean.get(track.trackId, track)
        result.append(
            ResolvedSong(
                f"it{track.trackId}",
                localized.trackName or track.trackName,
                localized.artistName or track.artistName,
                track.trackId,
                track.trackTimeMillis / 1000,
                preview,
                "audio",
                track.trackName,
                track.artistName,
            )
        )
    return result
