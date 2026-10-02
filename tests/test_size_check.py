import json
from unittest.mock import MagicMock, patch

import pytest

from setlister.ingest.size_check import check_upload_size, check_youtube_size

pytestmark = pytest.mark.unit


def _fake_ytdlp_result(payload: dict) -> MagicMock:
    return MagicMock(returncode=0, stdout=json.dumps(payload), stderr="")


def test_check_youtube_size_passes_when_under_cap():
    fake = _fake_ytdlp_result({"filesize": 100 * 1024 * 1024})
    with patch("subprocess.run", return_value=fake):
        assert check_youtube_size("https://youtube.com/watch?v=abc") is True


def test_check_youtube_size_rejects_when_over_cap():
    fake = _fake_ytdlp_result({"filesize": 600 * 1024 * 1024})
    with patch("subprocess.run", return_value=fake):
        assert check_youtube_size("https://youtube.com/watch?v=abc") is False


def test_check_youtube_size_falls_back_to_filesize_approx():
    fake = _fake_ytdlp_result({"filesize": None, "filesize_approx": 400 * 1024 * 1024})
    with patch("subprocess.run", return_value=fake):
        assert check_youtube_size("https://youtube.com/watch?v=abc") is True


def test_check_youtube_size_estimates_from_duration_when_filesize_missing():
    # 10 hours * ~16KB/s (128kbps audio estimate) ~= 562.5MB > 500MB cap
    fake = _fake_ytdlp_result({"duration": 10 * 3600})
    with patch("subprocess.run", return_value=fake):
        assert check_youtube_size("https://youtube.com/watch?v=abc") is False


def test_check_youtube_size_raises_when_ytdlp_fails():
    fake = MagicMock(returncode=1, stdout="", stderr="video unavailable")
    with patch("subprocess.run", return_value=fake), pytest.raises(RuntimeError, match="yt-dlp failed"):
        check_youtube_size("https://youtube.com/watch?v=bad")


def test_check_youtube_size_raises_when_no_size_or_duration_available():
    fake = _fake_ytdlp_result({})
    with (
        patch("subprocess.run", return_value=fake),
        pytest.raises(RuntimeError, match="could not determine"),
    ):
        check_youtube_size("https://youtube.com/watch?v=weird")


def test_check_upload_size_passes_when_under_cap():
    assert check_upload_size(100 * 1024 * 1024) is True


def test_check_upload_size_rejects_when_over_cap():
    assert check_upload_size(600 * 1024 * 1024) is False


def test_check_upload_size_allows_through_when_header_missing():
    # Content-Length can be absent; the real enforcement for that case is the
    # streaming byte-count check added when the upload endpoint is built (Task 5).
    assert check_upload_size(None) is True
