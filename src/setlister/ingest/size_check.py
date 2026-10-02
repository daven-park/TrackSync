"""
Free-tier size gate (tasks/01-ingestion.md ING-3). Checks expected size *before*
downloading/accepting, so an oversized submission is rejected without
wasting bandwidth or disk. Payment to bypass this cap is out of scope --
deferred to the very end per the user's own prioritization.
"""

from __future__ import annotations

import json
import subprocess

FREE_TIER_MAX_BYTES = 500 * 1024 * 1024  # 500MB

# Audio-only extraction is small even for long streams (see DESIGN.md 7);
# used only when yt-dlp reports neither filesize nor filesize_approx.
ESTIMATED_AUDIO_BYTES_PER_SECOND = 16 * 1024  # ~128kbps


def check_youtube_size(url: str) -> bool:
    """True if the estimated audio-only size for `url` is within the free tier."""
    result = subprocess.run(
        ["yt-dlp", "-f", "bestaudio", "--dump-json", url],
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode != 0:
        raise RuntimeError(f"yt-dlp failed to fetch metadata for {url!r}: {result.stderr.strip()}")

    info = json.loads(result.stdout)
    size_bytes = info.get("filesize") or info.get("filesize_approx")
    if size_bytes is None:
        duration = info.get("duration")
        if duration is None:
            raise RuntimeError(f"could not determine size or duration for {url!r}")
        size_bytes = duration * ESTIMATED_AUDIO_BYTES_PER_SECOND

    return bool(size_bytes <= FREE_TIER_MAX_BYTES)


def check_upload_size(content_length: int | None) -> bool:
    """
    True if `content_length` (from the request's Content-Length header) is
    within the free tier. A missing header can't be checked here -- the
    real limit for that case is enforced by counting bytes as they stream
    in (Task 5), so this returns True rather than guessing.
    """
    if content_length is None:
        return True
    return content_length <= FREE_TIER_MAX_BYTES
