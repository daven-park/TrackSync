"""
ffmpeg/ffprobe-based audio extraction and chunking (tasks/01-ingestion.md ING-2).

Each chunk is produced by its own `ffmpeg -ss <start> -t <duration>` call
rather than ffmpeg's single-pass segment muxer, because the segment muxer
cannot produce *overlapping* segments -- and DESIGN.md's ingestion design
needs a few seconds of overlap between adjacent chunks so a song that
straddles a chunk boundary isn't split into two unrecognizable halves.
`-ss` before `-i` seeks before decoding, so this is still cheap per chunk.
"""

from __future__ import annotations

import math
import subprocess
from pathlib import Path
from typing import NamedTuple

TARGET_SAMPLE_RATE = 22050


class Chunk(NamedTuple):
    """One chunk's audio file plus where it falls in the original timeline."""

    path: Path
    start_seconds: float
    end_seconds: float


def probe_duration(path: str | Path) -> float:
    """Total duration in seconds of the audio/video file at `path`, via ffprobe."""
    result = subprocess.run(
        ["ffprobe", "-v", "quiet", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode != 0:
        raise RuntimeError(f"ffprobe failed for {path!r}: {result.stderr.strip()}")
    return float(result.stdout.strip())


def extract_and_chunk(
    video_path: str | Path,
    out_dir: str | Path,
    chunk_seconds: int = 600,
    overlap_seconds: int = 15,
) -> list[Chunk]:
    """
    Extract the audio track from `video_path` (mono, 22050Hz) and split it
    into chunks of `chunk_seconds`, each extended by `overlap_seconds` past
    its nominal end so it shares that trailing window with the next chunk.
    Each returned `Chunk` carries its position in the original timeline --
    needed to build a real timeline later (tasks/01-ingestion.md ING-9), not just a
    bag of audio files.
    """
    video_path = Path(video_path)
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    total_duration = probe_duration(video_path)
    num_chunks = max(1, math.ceil(total_duration / chunk_seconds))

    chunks: list[Chunk] = []
    for index in range(num_chunks):
        start = index * chunk_seconds
        end = min(total_duration, start + chunk_seconds + overlap_seconds)
        chunk_path = out_dir / f"chunk_{index:04d}.wav"

        result = subprocess.run(
            [
                "ffmpeg",
                "-y",
                "-ss",
                str(start),
                "-i",
                str(video_path),
                "-t",
                str(end - start),
                "-vn",
                "-ac",
                "1",
                "-ar",
                str(TARGET_SAMPLE_RATE),
                str(chunk_path),
            ],
            capture_output=True,
            text=True,
            check=False,
        )
        if result.returncode != 0:
            raise RuntimeError(f"ffmpeg failed on chunk {index} of {video_path!r}: {result.stderr.strip()}")
        chunks.append(Chunk(path=chunk_path, start_seconds=start, end_seconds=end))

    return chunks
