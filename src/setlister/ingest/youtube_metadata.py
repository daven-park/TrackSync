"""Optional title lookup for an already canonicalized YouTube watch URL."""

import os

import httpx
from pydantic import BaseModel, Field


class _Snippet(BaseModel):
    title: str = Field(min_length=1, max_length=200)


class _Video(BaseModel):
    id: str
    snippet: _Snippet


class _Videos(BaseModel):
    items: list[_Video]


def lookup_title(source_url: str) -> str | None:
    key = os.environ.get("SETLISTER_YOUTUBE_API_KEY")
    if not key:
        return None
    video_id = source_url.rsplit("=", 1)[1]
    try:
        response = httpx.get(
            "https://www.googleapis.com/youtube/v3/videos",
            params={"part": "snippet", "id": video_id, "fields": "items(id,snippet/title)"},
            headers={"X-Goog-Api-Key": key},
            timeout=3.0,
        )
        response.raise_for_status()
        videos = _Videos.model_validate_json(response.content)
    except (httpx.HTTPError, ValueError):
        return None
    return next((v.snippet.title for v in videos.items if v.id == video_id), None)
