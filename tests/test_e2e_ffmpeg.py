"""e2e: drives the real ffmpeg/ffprobe binaries (tasks/01-ingestion.md ING-2)."""

from __future__ import annotations

import numpy as np
import pytest
import soundfile as sf

from setlister.ingest.ffmpeg import extract_and_chunk

pytestmark = pytest.mark.e2e


def test_extract_and_chunk_produces_real_chunk_files(tmp_path):
    sr = 22050
    duration_s = 130.0
    t = np.linspace(0, duration_s, int(sr * duration_s), endpoint=False)
    signal = np.sin(2 * np.pi * 440.0 * t)
    audio_path = tmp_path / "input.wav"
    sf.write(audio_path, signal, sr)

    out_dir = tmp_path / "chunks"
    chunks = extract_and_chunk(audio_path, out_dir, chunk_seconds=60, overlap_seconds=5)

    assert len(chunks) == 3  # ceil(130 / 60)
    for chunk in chunks:
        assert chunk.path.exists()
        assert chunk.path.stat().st_size > 0
        assert chunk.end_seconds > chunk.start_seconds
