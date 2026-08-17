"""
Quick real-audio sanity check for the chroma baseline: does it score two
recordings of the same song higher than two recordings of different songs?

You don't need the karaoke video for this -- any two short clips work
(e.g. hum the same few bars twice into your phone, save as wav/m4a/mp3).

Usage:
    uv run python -m setlister.pipeline.compare_audio clip_a.wav clip_b.wav
"""

from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np

from setlister.catalog.models import Performance
from setlister.features.chroma import ChromaFeatureExtractor


def compare(audio_a: Path, audio_b: Path) -> float:
    extractor = ChromaFeatureExtractor()
    vec_a = extractor.extract(Performance(performance_id="a", song_id="?", source_path=str(audio_a)))
    vec_b = extractor.extract(Performance(performance_id="b", song_id="?", source_path=str(audio_b)))
    return float(np.dot(vec_a, vec_b))


def main() -> None:
    parser = argparse.ArgumentParser(description="Compare two audio clips with the chroma baseline extractor")
    parser.add_argument("audio_a", type=Path)
    parser.add_argument("audio_b", type=Path)
    args = parser.parse_args()

    similarity = compare(args.audio_a, args.audio_b)
    print(f"cosine similarity: {similarity:.3f}")


if __name__ == "__main__":
    main()
