"""yt-dlp-based audio download (tasks/01-ingestion.md ING-4)."""

from __future__ import annotations

import subprocess
from pathlib import Path

from setlister.ingest.retry import TransientError

# Substrings in yt-dlp's stderr that suggest a network blip worth retrying,
# as opposed to something retrying won't fix (unavailable video, unsupported
# format, private/removed content, etc.). A heuristic, not exhaustive --
# refine as real failures reveal gaps (tasks/01-ingestion.md ING-8).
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

    result = subprocess.run(
        ["yt-dlp", "-f", "bestaudio", "-o", output_template, url],
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode != 0:
        message = f"yt-dlp failed to download {url!r}: {result.stderr.strip()}"
        if any(hint in result.stderr.lower() for hint in _TRANSIENT_STDERR_HINTS):
            raise TransientError(message)
        raise RuntimeError(message)

    matches = sorted(out_dir.glob("source.*"))
    if not matches:
        raise RuntimeError(f"yt-dlp reported success but no output file found for {url!r}")
    return matches[0]
