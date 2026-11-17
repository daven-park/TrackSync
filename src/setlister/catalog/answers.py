"""
The 020 answer key (specs/032): the catalog song each song chapter of the spike videos should be.

httpx, pydantic and the standard library only, like the rest of the catalog package.
"""

from __future__ import annotations

import argparse
import csv
import json
import re
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import NamedTuple

from pydantic import BaseModel, ConfigDict

from .build import Manifest, load_overrides, parse_song_chapter, stream_songs, stream_tracks
from .itunes import ItunesClient, default_client, song_key
from .models import CatalogEntry, ItunesTrack
from .seed_catalog import load_catalog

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


class _InfoChapter(BaseModel):
    model_config = ConfigDict(extra="ignore")

    start_time: float
    end_time: float
    title: str


class _Info(BaseModel):
    model_config = ConfigDict(extra="ignore")

    chapters: list[_InfoChapter]


def main(argv: Sequence[str] | None = None, *, client: ItunesClient | None = None) -> None:
    """
    Write the 020 answer key `data/spike-017/answers.csv`. Chapter starts and ends come from each video's
    yt-dlp `info.json` (the manifest only has titles and lengths); the songs are resolved as the catalog build
    did (overrides included, from its cache), so run the build first.
    """
    parser = argparse.ArgumentParser(description=main.__doc__)
    parser.add_argument("--manifest", type=Path, default=Path("data/spike-017/manifest.json"))
    parser.add_argument("--audio", type=Path, default=Path("data/spike-017/audio"))
    parser.add_argument("--cache", type=Path, default=Path("data/catalog-build"))
    parser.add_argument("--overrides", type=Path, default=Path("data/catalog_stream_overrides.csv"))
    parser.add_argument("--catalog", type=Path, default=Path("data/catalog.csv"))
    parser.add_argument("--out", type=Path, default=Path("data/spike-017/answers.csv"))
    args = parser.parse_args(argv)

    raw = json.loads(args.manifest.read_text())
    streamed = {f"{artist} - {title}": (artist, title) for artist, title in stream_songs(raw)}
    tracks = stream_tracks(args.cache, streamed, load_overrides(args.overrides), client or default_client())
    videos = [
        VideoChapters(
            video.videoId,
            video.rules.song_pattern,
            [
                (c.start_time, c.end_time, c.title)
                for c in _Info.model_validate_json(
                    (args.audio / f"{video.videoId}.info.json").read_bytes()
                ).chapters
            ],
        )
        for video in Manifest.model_validate(raw).videos
    ]
    rows = answer_key(videos, {streamed[key]: tracks[key] for key in streamed}, load_catalog(args.catalog))

    with args.out.open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(ANSWER_COLUMNS)
        writer.writerows((r.video_id, f"{r.start:.3f}", f"{r.end:.3f}", r.chapter, r.song_id) for r in rows)
    print(f"{len(rows)} chapters -> {args.out}")


if __name__ == "__main__":
    main()
