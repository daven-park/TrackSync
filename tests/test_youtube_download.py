import subprocess
from pathlib import Path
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


SIGNED_URL = "https://signed.example/media?token=SECRET"


def test_download_passes_the_url_after_a_double_dash_with_a_timeout(tmp_path: Path) -> None:
    (tmp_path / "source.m4a").write_bytes(b"audio")
    with patch("subprocess.run", return_value=MagicMock(returncode=0)) as run:
        download_youtube_audio(SIGNED_URL, tmp_path)
    template = str(tmp_path / "source.%(ext)s")
    assert run.call_args.args == (["yt-dlp", "-f", "bestaudio", "-o", template, "--", SIGNED_URL],)
    assert run.call_args.kwargs["timeout"] == 300


def test_download_timeout_is_transient_without_the_url(tmp_path: Path) -> None:
    with (
        patch("subprocess.run", side_effect=subprocess.TimeoutExpired(SIGNED_URL, 300)),
        pytest.raises(TransientError) as exc,
    ):
        download_youtube_audio(SIGNED_URL, tmp_path)
    assert str(exc.value) == "yt-dlp failed to download: timeout"


def test_download_oserror_is_a_runtime_failure(tmp_path: Path) -> None:
    with patch("subprocess.run", side_effect=OSError(SIGNED_URL)), pytest.raises(RuntimeError) as exc:
        download_youtube_audio(SIGNED_URL, tmp_path)
    assert str(exc.value) == "yt-dlp failed to download: runtime"


@pytest.mark.parametrize(
    ("hint", "category", "error"),
    [
        ("HTTP Error 429", "rate", RuntimeError),
        ("Connection timed out", "network", TransientError),
    ],
)
def test_download_failure_names_the_category_not_stderr(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, hint: str, category: str, error: type[Exception]
) -> None:
    result = MagicMock(returncode=1, stderr=f"{hint} {SIGNED_URL}")
    with patch("subprocess.run", return_value=result), pytest.raises(error) as exc:
        download_youtube_audio(SIGNED_URL, tmp_path)
    assert str(exc.value) == f"yt-dlp failed to download: {category}"
    assert "SECRET" not in caplog.text
    assert "https://" not in caplog.text


def test_download_ignores_partial_and_empty_files(tmp_path: Path) -> None:
    (tmp_path / "source.part").write_bytes(b"partial")
    (tmp_path / "source.ytdl").write_bytes(b"metadata")
    (tmp_path / "source.m4a").touch()
    (tmp_path / "source.dir").mkdir()
    with patch("subprocess.run", return_value=MagicMock(returncode=0)), pytest.raises(RuntimeError) as exc:
        download_youtube_audio(SIGNED_URL, tmp_path)
    assert str(exc.value) == "yt-dlp reported success but no output file found"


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
