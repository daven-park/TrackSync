from unittest.mock import MagicMock, patch

import pytest

from setlister.ingest.ffmpeg import extract_and_chunk, probe_duration

pytestmark = pytest.mark.unit


def test_probe_duration_parses_ffprobe_output():
    fake_result = MagicMock(returncode=0, stdout="123.45\n", stderr="")

    with patch("subprocess.run", return_value=fake_result) as mock_run:
        duration = probe_duration("video.mp4")

    assert duration == pytest.approx(123.45)
    assert "ffprobe" in mock_run.call_args[0][0]


def test_probe_duration_raises_on_ffprobe_failure():
    fake_result = MagicMock(returncode=1, stdout="", stderr="no such file")

    with (
        patch("subprocess.run", return_value=fake_result),
        pytest.raises(RuntimeError, match="ffprobe failed"),
    ):
        probe_duration("missing.mp4")


def test_extract_and_chunk_calls_ffmpeg_once_per_chunk_with_expected_args(tmp_path):
    fake_result = MagicMock(returncode=0, stdout="", stderr="")

    with (
        patch("setlister.ingest.ffmpeg.probe_duration", return_value=1500.0),
        patch("subprocess.run", return_value=fake_result) as mock_run,
    ):
        chunks = extract_and_chunk("video.mp4", tmp_path, chunk_seconds=600, overlap_seconds=15)

    assert len(chunks) == 3  # ceil(1500 / 600)
    assert mock_run.call_count == 3

    first_call_args = mock_run.call_args_list[0][0][0]
    assert "-vn" in first_call_args
    assert "-ac" in first_call_args
    assert "1" in first_call_args
    assert "-ar" in first_call_args
    assert "22050" in first_call_args
    assert "-ss" in first_call_args
    assert "-t" in first_call_args


def test_extract_and_chunk_reports_start_and_end_seconds_per_chunk(tmp_path):
    fake_result = MagicMock(returncode=0, stdout="", stderr="")

    with (
        patch("setlister.ingest.ffmpeg.probe_duration", return_value=1500.0),
        patch("subprocess.run", return_value=fake_result),
    ):
        chunks = extract_and_chunk("video.mp4", tmp_path, chunk_seconds=600, overlap_seconds=15)

    # chunk 0: [0, 615), chunk 1: [600, 1215), chunk 2: [1200, 1500) (clamped to total duration)
    assert chunks[0].start_seconds == 0
    assert chunks[0].end_seconds == 615
    assert chunks[1].start_seconds == 600
    assert chunks[1].end_seconds == 1215
    assert chunks[2].start_seconds == 1200
    assert chunks[2].end_seconds == 1500  # clamped, not 1515
    for chunk in chunks:
        assert chunk.path.parent == tmp_path


def test_extract_and_chunk_raises_clearly_on_ffmpeg_failure(tmp_path):
    fake_result = MagicMock(returncode=1, stdout="", stderr="invalid data found")

    with (
        patch("setlister.ingest.ffmpeg.probe_duration", return_value=100.0),
        patch("subprocess.run", return_value=fake_result),
        pytest.raises(RuntimeError, match="ffmpeg failed"),
    ):
        extract_and_chunk("video.mp4", tmp_path, chunk_seconds=600, overlap_seconds=15)
