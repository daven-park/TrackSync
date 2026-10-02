from unittest.mock import MagicMock, patch

import pytest

from setlister.ingest.retry import TransientError
from setlister.ingest.youtube import download_youtube_audio

pytestmark = pytest.mark.unit


def test_download_youtube_audio_returns_the_downloaded_file_path(tmp_path):
    fake_result = MagicMock(returncode=0, stdout="", stderr="")

    def fake_run(cmd, **kwargs):
        # Simulate yt-dlp writing its output template file.
        (tmp_path / "source.m4a").write_bytes(b"fake audio")
        return fake_result

    with patch("subprocess.run", side_effect=fake_run) as mock_run:
        path = download_youtube_audio("https://youtube.com/watch?v=abc", tmp_path)

    assert path == tmp_path / "source.m4a"
    assert "yt-dlp" in mock_run.call_args[0][0]


def test_download_youtube_audio_raises_clearly_on_yt_dlp_failure(tmp_path):
    fake_result = MagicMock(returncode=1, stdout="", stderr="video unavailable")

    with (
        patch("subprocess.run", return_value=fake_result),
        pytest.raises(RuntimeError, match="yt-dlp failed"),
    ):
        download_youtube_audio("https://youtube.com/watch?v=bad", tmp_path)


def test_download_youtube_audio_raises_transient_error_on_network_failure(tmp_path):
    fake_result = MagicMock(returncode=1, stdout="", stderr="Connection timed out, retrying")

    with (
        patch("subprocess.run", return_value=fake_result),
        pytest.raises(TransientError, match="yt-dlp failed"),
    ):
        download_youtube_audio("https://youtube.com/watch?v=flaky", tmp_path)


def test_download_youtube_audio_raises_when_no_output_file_found(tmp_path):
    fake_result = MagicMock(returncode=0, stdout="", stderr="")

    with (
        patch("subprocess.run", return_value=fake_result),
        pytest.raises(RuntimeError, match="no output file"),
    ):
        download_youtube_audio("https://youtube.com/watch?v=weird", tmp_path)
