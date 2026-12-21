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


@pytest.mark.parametrize(
    ("error", "code"),
    [
        ("HTTP Error 429", "rate"),
        ("HTTP Error 403 connection", "access"),
        ("Sign in to confirm", "access"),
        ("Video is unavailable", "unavailable"),
        ("Requested format is not available", "format"),
        ("No supported JavaScript runtime", "runtime"),
        ("network failure", "network"),
        ("unrecognized", "unknown"),
    ],
)
def test_safe_youtube_diagnostics(error, code, tmp_path, caplog):
    from setlister.ingest.live import LiveProbeError, probe_live
    from setlister.ingest.size_check import YoutubeProbeError, probe_youtube

    url = "https://www.youtube.com/watch?v=privateTest"
    stderr = error + " privateTest"
    with (
        patch("subprocess.run", return_value=MagicMock(returncode=1, stderr=stderr.encode())),
        pytest.raises(YoutubeProbeError),
    ):
        probe_youtube(url)
    with (
        patch("subprocess.run", return_value=MagicMock(returncode=1, stderr=stderr)),
        pytest.raises(LiveProbeError),
    ):
        probe_live(url)
    with (
        patch("subprocess.run", return_value=MagicMock(returncode=1, stderr=stderr)),
        pytest.raises(TransientError if code == "network" else RuntimeError) as exc,
    ):
        download_youtube_audio(url, tmp_path)
    assert str(exc.value) == f"yt-dlp failed to download: {code}"
    assert f"lookup: {code}" in caplog.text and f"live: {code}" in caplog.text
    assert "privateTest" not in caplog.text


def test_timeout_and_partial_file(tmp_path):
    import subprocess

    with (
        patch("subprocess.run", side_effect=subprocess.TimeoutExpired("yt-dlp", 300)) as run,
        pytest.raises(TransientError, match="timeout"),
    ):
        download_youtube_audio("https://youtu.be/privateTest", tmp_path)
    assert run.call_args.kwargs["timeout"] == 300
    (tmp_path / "source.webm.part").touch()
    with (
        patch("subprocess.run", return_value=MagicMock(returncode=0)),
        pytest.raises(RuntimeError, match="no output file"),
    ):
        download_youtube_audio("https://youtu.be/privateTest", tmp_path)


def test_download_missing_executable(tmp_path):
    with (
        patch("subprocess.run", side_effect=FileNotFoundError()),
        pytest.raises(RuntimeError, match="runtime"),
    ):
        download_youtube_audio("https://youtu.be/privateTest", tmp_path)


def test_live_missing_executable(caplog):
    from setlister.ingest.live import LiveProbeError, probe_live

    with patch("subprocess.run", side_effect=FileNotFoundError()), pytest.raises(LiveProbeError):
        probe_live("https://youtu.be/privateTest")
    assert "live: runtime" in caplog.text
