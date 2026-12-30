from __future__ import annotations

import json
import subprocess
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Literal

from pydantic import JsonValue

from setlister.catalog.setlist import SetlistEntry, is_songlike, parse_setlist
from setlister.ingest.channel import ChannelVideo

RunYtDlp = Callable[[list[str]], str]


class CollectError(Exception):
    pass


@dataclass(frozen=True)
class CollectedSetlist:
    video_id: str
    title: str | None
    source: Literal["description", "comment", "chart"]
    entries: list[SetlistEntry]


def video_texts(run: RunYtDlp, video_id: str) -> tuple[str | None, list[str]]:
    raw = run(
        [
            "yt-dlp",
            "--skip-download",
            "--write-comments",
            "--no-warnings",
            "--extractor-args",
            "youtube:max_comments=200,all,0,0;comment_sort=top",
            "-J",
            "--",
            f"https://www.youtube.com/watch?v={video_id}",
        ]
    )
    try:
        data: JsonValue = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise CollectError(f"invalid video metadata for {video_id!r}") from exc
    if not isinstance(data, dict):
        raise CollectError(f"video metadata for {video_id!r} is not an object")
    title = data.get("title")
    description = data.get("description")
    texts = [description if isinstance(description, str) else ""]
    comments = data.get("comments")
    if isinstance(comments, list):
        for comment in comments:
            if isinstance(comment, dict):
                text = comment.get("text")
                if isinstance(text, str):
                    texts.append(text)
    return title if isinstance(title, str) else None, texts


def pick_setlist(texts: list[str]) -> tuple[int, list[SetlistEntry]] | None:
    best: tuple[int, list[SetlistEntry]] | None = None
    best_count = 0
    for index, text in enumerate(texts):
        entries = parse_setlist(text)
        count = sum(is_songlike(entry) for entry in entries)
        if count >= 5 and count > best_count:
            best = index, entries
            best_count = count
    return best


def collect(run: RunYtDlp, videos: Sequence[ChannelVideo], exclude: set[str]) -> list[CollectedSetlist]:
    collected: list[CollectedSetlist] = []
    for video in videos:
        if video.video_id in exclude:
            continue
        try:
            title, texts = video_texts(run, video.video_id)
        except CollectError:
            continue
        picked = pick_setlist(texts)
        if picked is not None:
            index, entries = picked
            collected.append(
                CollectedSetlist(video.video_id, title, "description" if index == 0 else "comment", entries)
            )
    return collected


def run_yt_dlp(args: list[str]) -> str:
    try:
        result = subprocess.run(
            args, capture_output=True, text=True, encoding="utf-8", timeout=300, check=False
        )
    except subprocess.TimeoutExpired as exc:
        raise CollectError("yt-dlp timed out after 300 seconds") from exc
    if result.returncode != 0:
        raise CollectError(f"yt-dlp exited with code {result.returncode}")
    return result.stdout
