"""Validate a YouTube playback reference without contacting the provider."""

import re
from urllib.parse import parse_qs, urlsplit

_VIDEO_ID = re.compile(r"[A-Za-z0-9_-]{11}")
_VIDEO_PATH = re.compile(r"/(?:embed|live|shorts)/([A-Za-z0-9_-]{11})")
_YOUTUBE_HOSTS = {"youtube.com", "www.youtube.com", "m.youtube.com", "music.youtube.com"}


def canonical_playback_url(value: str) -> str | None:
    value = value.strip()
    if not value:
        return None
    parts = urlsplit(value)
    host = parts.netloc.lower()
    if parts.scheme not in ("http", "https"):
        raise ValueError("unsupported YouTube URL scheme")

    path = parts.path.removesuffix("/")
    if host == "youtu.be":
        video_id = path.removeprefix("/")
    elif host in _YOUTUBE_HOSTS:
        if path == "/watch":
            query_ids = parse_qs(parts.query, keep_blank_values=True).get("v", [])
            video_id = query_ids[0] if len(query_ids) == 1 else ""
        else:
            match = _VIDEO_PATH.fullmatch(path)
            video_id = match.group(1) if match else ""
    else:
        raise ValueError("unsupported YouTube host")

    if not _VIDEO_ID.fullmatch(video_id):
        raise ValueError("invalid YouTube video ID")
    return f"https://www.youtube.com/watch?v={video_id}"
