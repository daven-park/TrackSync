from __future__ import annotations

import math
import subprocess
from pathlib import Path

from setlister.ingest.ffmpeg import TARGET_SAMPLE_RATE

SILENCE_DBFS = -60.0
RMS_FILTER = (
    f"asetnsamples=n={TARGET_SAMPLE_RATE}:p=0,"
    "astats=metadata=1:reset=1,"
    "ametadata=mode=print:key=lavfi.astats.Overall.RMS_level:file=-"
)


def loudness_per_second(path: Path, offset_seconds: float, count: int) -> list[int]:
    """Return `count` per-second RMS dBFS values mapped to 0..100 (specs/082)."""
    result = subprocess.run(
        ["ffmpeg", "-hide_banner", "-nostats", "-i", str(path), "-af", RMS_FILTER, "-f", "null", "-"],
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode != 0:
        raise RuntimeError(f"ffmpeg loudness failed for {path!r}: {result.stderr.strip()}")
    values: list[int] = []
    for line in result.stdout.splitlines():
        if not line.startswith("lavfi.astats.Overall.RMS_level="):
            continue
        raw = line.split("=", 1)[1]
        dbfs = SILENCE_DBFS if raw in ("-inf", "nan") else float(raw)
        values.append(round(min(1, max(0, (dbfs - SILENCE_DBFS) / -SILENCE_DBFS)) * 100))
    start = math.floor(offset_seconds)
    selected = values[start : start + count]
    return selected + [0] * (count - len(selected))


def stitch_loudness(chunks: list[tuple[Path, float, float]]) -> list[int]:
    """Join timeline-ordered chunks, giving each overlap to the next chunk (specs/082)."""
    values: list[int] = []
    for i, (path, start, end) in enumerate(chunks):
        stop = chunks[i + 1][1] if i + 1 < len(chunks) else end
        count = math.ceil(stop) - math.floor(start)
        values.extend(loudness_per_second(path, 0, count))
    return values
