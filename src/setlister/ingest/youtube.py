"""yt-dlp-based audio download (specs/001 ING-4)."""

from __future__ import annotations

import logging
import subprocess
import threading
import time
from collections.abc import Callable
from pathlib import Path

from setlister.ingest.retry import TransientError

BOT_CHECK_HINTS = ("sign in to confirm",)
BOT_CHECK_COOLDOWN_SECONDS = 600.0


class BotCheckError(TransientError):
    """YouTube asked to confirm we are not a bot. Often clears within seconds to minutes."""


class BotCheckCooldown:
    """재시도를 다 쓴 봇 확인 뒤 10분은 재시도하지 않는다."""

    def __init__(self, clock: Callable[[], float] = time.monotonic) -> None:
        self._clock = clock
        self._last_exhausted: float | None = None
        self._lock = threading.Lock()

    def exhausted(self) -> None:
        with self._lock:
            self._last_exhausted = self._clock()

    def retries_allowed(self) -> bool:
        with self._lock:
            return (
                self._last_exhausted is None
                or self._clock() - self._last_exhausted >= BOT_CHECK_COOLDOWN_SECONDS
            )


BOT_CHECK_COOLDOWN = BotCheckCooldown()


def is_bot_check(stderr: str | bytes | None) -> bool:
    text = (stderr.decode(errors="replace") if isinstance(stderr, bytes) else stderr or "").lower()
    return any(hint in text for hint in BOT_CHECK_HINTS)


# Substrings in yt-dlp's stderr that suggest a network blip worth retrying,
# as opposed to something retrying won't fix (unavailable video, unsupported
# format, private/removed content, etc.). A heuristic, not exhaustive --
# refine as real failures reveal gaps (specs/001 ING-8).
_TRANSIENT_STDERR_HINTS = (
    "timed out",
    "timeout",
    "connection",
    "network",
    "temporary failure",
    "reset by peer",
)


def download_youtube_audio(url: str, out_dir: str | Path) -> Path:
    """Download only the best available audio stream for `url` into `out_dir`."""
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    output_template = str(out_dir / "source.%(ext)s")

    try:
        result = subprocess.run(
            ["yt-dlp", "-f", "bestaudio", "-o", output_template, "--", url],
            capture_output=True,
            text=True,
            check=False,
            timeout=300,
        )
    except subprocess.TimeoutExpired:
        raise TransientError("yt-dlp failed to download: timeout") from None
    except OSError:
        raise RuntimeError("yt-dlp failed to download: runtime") from None
    if result.returncode != 0:
        category = failure_category(result.stderr)
        message = f"yt-dlp failed to download: {category}"
        if is_bot_check(result.stderr):
            raise BotCheckError(message)
        if category == "network":
            raise TransientError(message)
        raise RuntimeError(message)

    matches = sorted(
        path
        for path in out_dir.glob("source.*")
        if path.suffix not in {".part", ".ytdl"} and path.is_file() and path.stat().st_size
    )
    if not matches:
        raise RuntimeError("yt-dlp reported success but no output file found")
    return matches[0]


def failure_category(stderr: str | bytes | None) -> str:
    """Never interpolate extractor diagnostics, which may contain signed media URLs."""
    text = (stderr.decode(errors="replace") if isinstance(stderr, bytes) else stderr or "").lower()
    for category, hints in (
        ("rate", ("http error 429", "too many requests")),
        ("access", ("http error 403", "sign in", "private video", "age-restricted")),
        ("unavailable", ("video unavailable", "video is unavailable", "removed by")),
        ("format", ("requested format", "no video formats")),
        ("network", _TRANSIENT_STDERR_HINTS),
        ("runtime", ("javascript runtime", "yt-dlp-ejs")),
    ):
        if any(hint in text for hint in hints):
            return category
    return "unknown"


def report_failure(stage: str, stderr: str | bytes | None) -> None:
    logging.getLogger(__name__).warning("YouTube %s: %s", stage, failure_category(stderr))
