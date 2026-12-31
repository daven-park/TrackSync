"""
Free-tier size gate (specs/001 ING-3). Checks expected size *before*
downloading/accepting, so an oversized submission is rejected without
wasting bandwidth or disk. Payment to bypass this cap is out of scope --
deferred to the very end per the user's own prioritization.
"""

from __future__ import annotations

import json
import logging
import subprocess
import time
from collections.abc import Callable

from pydantic import BaseModel, ConfigDict

from setlister.ingest.youtube import BOT_CHECK_COOLDOWN, is_bot_check, report_failure

LOOKUP_MAX_ATTEMPTS = 3
LOOKUP_BACKOFF_SECONDS = (5.0, 10.0)
FREE_TIER_MAX_BYTES = 500 * 1024 * 1024  # 500MB
_YOUTUBE_PROBE_TIMEOUT_SECONDS = 30
_YOUTUBE_VIDEO_UNREADABLE = "could not read the YouTube video"

# Audio-only extraction is small even for long streams (see DESIGN.md 7);
# used only when yt-dlp reports neither filesize nor filesize_approx.
ESTIMATED_AUDIO_BYTES_PER_SECOND = 16 * 1024  # ~128kbps


class YoutubeProbe(BaseModel):
    """What one yt-dlp metadata call tells us about a video (specs/005)."""

    model_config = ConfigDict(frozen=True)

    title: str | None
    duration_seconds: float | None
    estimated_bytes: int
    within_limit: bool
    # specs/028, defaulted so existing direct constructors (tests) don't all need updating in the same step.
    thumbnail_url: str | None = None  # yt-dlp `thumbnail`
    channel_name: str | None = None  # yt-dlp `uploader`, falling back to `channel`


class YoutubeProbeError(Exception):
    """yt-dlp couldn't describe the video. The message is the client-facing 422 detail."""


def probe_youtube(url: str, *, sleep: Callable[[float], None] = time.sleep) -> YoutubeProbe:
    """영상 메타데이터와 용량을 조회하고 봇 확인일 때만 재시도한다."""
    max_attempts = LOOKUP_MAX_ATTEMPTS if BOT_CHECK_COOLDOWN.retries_allowed() else 1
    attempt = 1
    try:
        while True:
            result = subprocess.run(
                ["yt-dlp", "-f", "bestaudio", "--dump-json", "--", url],
                capture_output=True,
                check=False,
                timeout=_YOUTUBE_PROBE_TIMEOUT_SECONDS,
            )
            if result.returncode == 0:
                break
            if is_bot_check(result.stderr):
                if attempt < max_attempts:
                    wait = LOOKUP_BACKOFF_SECONDS[attempt - 1]
                    logging.getLogger(__name__).warning(
                        "YouTube lookup: access, retry %d/%d in %.0fs", attempt + 1, LOOKUP_MAX_ATTEMPTS, wait
                    )
                    sleep(wait)
                    attempt += 1
                    continue
                if max_attempts > 1:
                    BOT_CHECK_COOLDOWN.exhausted()
            report_failure("lookup", result.stderr)
            raise YoutubeProbeError(_YOUTUBE_VIDEO_UNREADABLE)

        info = json.loads(result.stdout)
    except subprocess.TimeoutExpired as error:
        logging.getLogger(__name__).warning("YouTube lookup: timeout")
        raise YoutubeProbeError("YouTube video lookup timed out") from error
    except OSError as error:
        logging.getLogger(__name__).warning("YouTube lookup: runtime")
        raise YoutubeProbeError(_YOUTUBE_VIDEO_UNREADABLE) from error
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise YoutubeProbeError(_YOUTUBE_VIDEO_UNREADABLE) from error
    if not isinstance(info, dict):
        raise YoutubeProbeError(_YOUTUBE_VIDEO_UNREADABLE)

    duration = info.get("duration")
    size_bytes = info.get("filesize") or info.get("filesize_approx")
    if size_bytes is None:
        if duration is None:
            raise YoutubeProbeError("could not determine the video size")
        size_bytes = duration * ESTIMATED_AUDIO_BYTES_PER_SECOND

    return YoutubeProbe(
        title=info.get("title"),
        duration_seconds=None if duration is None else float(duration),
        estimated_bytes=int(size_bytes),
        within_limit=size_bytes <= FREE_TIER_MAX_BYTES,
        thumbnail_url=info.get("thumbnail"),
        channel_name=info.get("uploader") or info.get("channel"),
    )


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
