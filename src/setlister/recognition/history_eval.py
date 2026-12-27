from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass

import numpy as np
import numpy.typing as npt

from setlister.catalog.setlist import SetlistEntry
from setlister.catalog.text import core_title, same_artist
from setlister.recognition.clews import normalized, song_scores


@dataclass(frozen=True)
class CatalogSong:
    song_id: str
    title: str
    artist: str


@dataclass(frozen=True)
class Bundle:
    catalog: list[CatalogSong]
    raw: npt.NDArray[np.float32]
    ids: list[str]


@dataclass(frozen=True)
class TrackWindow:
    track_id: int
    start: float


@dataclass(frozen=True)
class BundleScore:
    songs: int
    in_catalog: int
    title_only: int
    top1: int
    top3: int
    no_track: int
    wrong_max: float | None
    thresholds: dict[float, dict[str, int]]


def _truth_index(start: float, truth: Sequence[SetlistEntry]) -> int | None:
    for index, entry in enumerate(truth):
        end = truth[index + 1].seconds - 15 if index + 1 < len(truth) else entry.seconds + 900
        if entry.seconds - 15 <= start < end:
            return index
    return None


def evaluate(
    *,
    references: Mapping[str, Bundle],
    queries: Mapping[int, npt.NDArray[np.float32]],
    tracks: Sequence[TrackWindow],
    truth: Sequence[SetlistEntry],
    thresholds: Sequence[float] = (0.58, 0.65, 0.70, 0.75),
) -> dict[str, BundleScore]:
    ordered = sorted(truth, key=lambda entry: entry.seconds)
    track_truth = {track.track_id: _truth_index(track.start, ordered) for track in tracks}
    with_tracks = {index for index in track_truth.values() if index is not None}
    no_track = len(ordered) - len(with_tracks)
    results: dict[str, BundleScore] = {}
    for name, bundle in references.items():
        catalog_ids: list[set[str]] = []
        title_only = 0
        for entry in ordered:
            title_matches = [
                song for song in bundle.catalog if core_title(song.title) == core_title(entry.title)
            ]
            matching = {
                song.song_id for song in title_matches if same_artist(song.artist, entry.artist or "")
            }
            catalog_ids.append(matching)
            title_only += bool(title_matches) and not matching
        reference_vectors = normalized(bundle.raw)
        top1: set[int] = set()
        top3: set[int] = set()
        wrong_max: float | None = None
        counts = {threshold: {"accepted_correct": 0, "accepted_wrong": 0} for threshold in thresholds}
        for track in tracks:
            query = queries.get(track.track_id)
            if query is None:
                continue
            ranked = song_scores(normalized(query), reference_vectors, bundle.ids)[:3]
            best_id, best_score = ranked[0]
            index = track_truth[track.track_id]
            expected = catalog_ids[index] if index is not None else set()
            correct = best_id in expected
            if index is not None and correct:
                top1.add(index)
            if index is not None and any(song_id in expected for song_id, _ in ranked):
                top3.add(index)
            if not expected:
                wrong_max = best_score if wrong_max is None else max(wrong_max, best_score)
            for threshold, accepted in counts.items():
                if best_score >= threshold:
                    accepted["accepted_correct" if correct else "accepted_wrong"] += 1
        results[name] = BundleScore(
            songs=len(ordered),
            in_catalog=sum(bool(ids) for ids in catalog_ids),
            title_only=title_only,
            top1=len(top1),
            top3=len(top3),
            no_track=no_track,
            wrong_max=wrong_max,
            thresholds=counts,
        )
    return results
