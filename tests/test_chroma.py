import sys

import numpy as np
import pytest
import soundfile as sf

from setlister.catalog.models import Performance
from setlister.features.chroma import ChromaFeatureExtractor
from setlister.pipeline.compare_audio import compare, main

pytestmark = pytest.mark.unit


def _write_tone(path, freqs_hz, duration_s=2.0, sr=22050):
    t = np.linspace(0, duration_s, int(sr * duration_s), endpoint=False)
    signal = np.zeros_like(t)
    for freq in freqs_hz:
        signal += np.sin(2 * np.pi * freq * t)
    signal /= len(freqs_hz)
    sf.write(path, signal, sr)


def test_identical_audio_scores_near_one(tmp_path):
    path = tmp_path / "tone.wav"
    _write_tone(path, freqs_hz=[440.0])  # A4

    similarity = compare(path, path)

    assert similarity > 0.99


def test_same_pitch_class_different_octave_scores_high(tmp_path):
    # Chroma folds octaves together, so A4 and A5 should look like "the same note".
    path_a = tmp_path / "a4.wav"
    path_b = tmp_path / "a5.wav"
    _write_tone(path_a, freqs_hz=[440.0])
    _write_tone(path_b, freqs_hz=[880.0])

    similarity = compare(path_a, path_b)

    assert similarity > 0.9


def test_different_pitch_classes_score_lower_than_identical(tmp_path):
    path_a = tmp_path / "a.wav"
    path_b = tmp_path / "d_sharp.wav"
    _write_tone(path_a, freqs_hz=[440.0])  # A
    _write_tone(path_b, freqs_hz=[622.25])  # D#/Eb, a tritone away -- maximally distant on the chroma circle

    same = compare(path_a, path_a)
    different = compare(path_a, path_b)

    assert different < same


def test_silent_audio_yields_zero_vector_without_dividing_by_zero(tmp_path):
    path = tmp_path / "silence.wav"
    sf.write(path, np.zeros(22050 * 2), 22050)

    vec = ChromaFeatureExtractor().extract(
        Performance(performance_id="s", song_id="?", source_path=str(path))
    )

    assert np.linalg.norm(vec) == 0
    assert not np.isnan(vec).any()


def test_extract_without_source_path_raises_value_error():
    with pytest.raises(ValueError, match="no source_path"):
        ChromaFeatureExtractor().extract(Performance(performance_id="x", song_id="?"))


def test_main_prints_similarity(tmp_path, monkeypatch, capsys):
    path = tmp_path / "tone.wav"
    _write_tone(path, freqs_hz=[440.0])
    monkeypatch.setattr(sys, "argv", ["compare_audio", str(path), str(path)])

    main()

    assert "cosine similarity" in capsys.readouterr().out
