from __future__ import annotations

import json
import os
import re
import subprocess
from dataclasses import dataclass
from typing import Literal
from urllib.parse import urlsplit

from pydantic import JsonValue, TypeAdapter

CHANNEL_PATH = re.compile(r"^/(@[\w.\-]+|channel/UC[\w\-]{10,}|c/[\w.\-]+|user/[\w.\-]+)/?$")
YOUTUBE_HOSTS = {"youtube.com", "www.youtube.com", "m.youtube.com"}


class ChannelReadError(Exception):
    """yt-dlp could not list the channel's streams."""


@dataclass(frozen=True)
class ChannelVideo:
    video_id: str
    title: str | None
    url: str
    thumbnail_url: str | None
    duration_seconds: float | None


def normalize_channel_url(value: str) -> str | None:
    """https://www.youtube.com/<path> for a YouTube channel address, None for anything else (specs/086)."""
    value = value.strip()
    if "://" not in value:
        value = "https://" + value
    try:
        parts = urlsplit(value)
    except ValueError:
        return None
    if parts.netloc.lower() not in YOUTUBE_HOSTS or CHANNEL_PATH.fullmatch(parts.path) is None:
        return None
    return "https://www.youtube.com" + parts.path.rstrip("/")


def recent_streams(
    channel_url: str, limit: int = 5, *, tab: Literal["streams", "videos"] = "streams"
) -> list[ChannelVideo]:
    """The channel's latest videos from one flat yt-dlp tab listing (no per-video calls)."""
    raw = os.environ.get("SETLISTER_FAKE_CHANNEL_STREAMS")
    if raw is None:
        try:
            result = subprocess.run(
                ["yt-dlp", "--flat-playlist", "-J", "--playlist-end", str(limit), f"{channel_url}/{tab}"],
                capture_output=True,
                text=True,
                check=False,
                timeout=60,
            )
        except subprocess.TimeoutExpired as exc:
            raise ChannelReadError("could not read the channel") from exc
        if result.returncode != 0:
            raise ChannelReadError("could not read the channel")
        raw = result.stdout
    try:
        data: JsonValue = TypeAdapter(JsonValue).validate_python(json.loads(raw))
    except json.JSONDecodeError as exc:
        raise ChannelReadError("could not read the channel") from exc
    entries = data.get("entries") if isinstance(data, dict) else None
    if not isinstance(entries, list):
        return []
    videos: list[ChannelVideo] = []
    for entry in entries:
        if not isinstance(entry, dict):
            continue
        video_id = entry.get("id")
        if not isinstance(video_id, str):
            continue
        title = entry.get("title")
        duration = entry.get("duration")
        thumbnails = entry.get("thumbnails")
        last = thumbnails[-1] if isinstance(thumbnails, list) and thumbnails else None
        thumbnail = last.get("url") if isinstance(last, dict) else None
        videos.append(
            ChannelVideo(
                video_id=video_id,
                title=title if isinstance(title, str) else None,
                url=f"https://www.youtube.com/watch?v={video_id}",
                thumbnail_url=thumbnail
                if isinstance(thumbnail, str) and thumbnail.startswith("https://")
                else None,
                duration_seconds=float(duration)
                if isinstance(duration, (int, float)) and not isinstance(duration, bool)
                else None,
            )
        )
    return videos[:limit]
