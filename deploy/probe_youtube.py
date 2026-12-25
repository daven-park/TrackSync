"""Metadata-only diagnostic for one public video ID. Never print extractor output."""

import re
import subprocess
import sys


def probe(video_id: str) -> str:
    if not re.fullmatch(r"[a-zA-Z0-9_-]{11}", video_id):
        return "invalid"
    try:
        result = subprocess.run(
            [
                "yt-dlp",
                "--ignore-config",
                "--js-runtimes",
                "node",
                "-f",
                "bestaudio",
                "--dump-json",
                "--",
                f"https://www.youtube.com/watch?v={video_id}",
            ],
            timeout=30,
            capture_output=True,
            check=False,
        )
    except subprocess.TimeoutExpired:
        return "timeout"
    except OSError:
        return "missing"
    if result.returncode == 0:
        return "ok"
    for message, category in [
        (b"429", "rate"),
        (b"sign in", "access"),
        (b"403", "access"),
        (b"javascript runtime", "runtime"),
        (b"video is unavailable", "unavailable"),
        (b"requested format", "format"),
    ]:
        if message in result.stderr.lower():
            return category
    return "unknown"


if __name__ == "__main__":
    status = probe(sys.argv[1] if len(sys.argv) == 2 else "")
    print(status)
    sys.exit(0 if status == "ok" else 1)
