"""yt-dlp-based audio download (specs/001 ING-4)."""

from __future__ import annotations

import logging
import subprocess
from pathlib import Path

from setlister.ingest.retry import TransientError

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
