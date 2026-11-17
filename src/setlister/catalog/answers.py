"""
The 020 answer key (specs/032): the catalog song each song chapter of the spike videos should be.

httpx, pydantic and the standard library only, like the rest of the catalog package.
"""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from typing import NamedTuple

from pydantic import BaseModel, ConfigDict

from .build import parse_song_chapter
from .itunes import song_key
from .models import CatalogEntry, ItunesTrack

ANSWER_COLUMNS = ("video_id", "start", "end", "chapter", "song_id")
NONE = "none"  # the song is not in the catalog
SKIP = "skip"  # not graded
# Two songs in one chapter, so no single catalog song is the answer. Stream song keys (`artist - title`).
MASHUPS = frozenset({"박재범, Zion. T (Feat. 에리스) - All I Wanna Do × Click Me(Remix ver.)"})


class AnswerRow(BaseModel):
    """One song chapter and the catalog `song_id` it should be recognized as (or `none`, or `skip`)."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    video_id: str
    start: float
    end: float
    chapter: str
    song_id: str


class VideoChapters(NamedTuple):
    """A video's chapters as (start, end, title) and the pattern that tells its song chapters."""

    video_id: str
    song_pattern: str
    chapters: Sequence[tuple[float, float, str]]


def answer_key(
    videos: Sequence[VideoChapters],
    resolved: Mapping[tuple[str, str], ItunesTrack | None],
    catalog: Sequence[CatalogEntry],
) -> list[AnswerRow]:
    """
    A row per song chapter, in video and chapter order. The chapter's song is the resolved one with the same
    `song_key` (so a key-shifted take or a typo in the title is the same song); its answer is the catalog
    `song_id` of that iTunes track, `none` when no track was found, `skip` for a mashup. A song the catalog
    lacks although it was found, or one that was never resolved, is a `ValueError`, not a quiet `none`.
    """
    by_song = {song_key(*pair): track for pair, track in resolved.items()}
    song_ids = {entry.itunes_track_id: entry.song_id for entry in catalog}
    rows: list[AnswerRow] = []
    for video in videos:
        pattern = re.compile(video.song_pattern)
        for start, end, chapter in video.chapters:
            if (song := parse_song_chapter(pattern, chapter)) is None:
                continue
            if f"{song[0]} - {song[1]}" in MASHUPS:
                answer = SKIP
            elif (key := song_key(*song)) not in by_song:
                raise ValueError(f"{chapter}: not among the resolved stream songs")
            elif (track := by_song[key]) is None:
                answer = NONE
            elif track.trackId not in song_ids:
                raise ValueError(f"{chapter}: track {track.trackId} is not in the catalog")
            else:
                answer = song_ids[track.trackId]
            rows.append(
                AnswerRow(video_id=video.video_id, start=start, end=end, chapter=chapter, song_id=answer)
            )
    return rows
