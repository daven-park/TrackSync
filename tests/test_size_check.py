import json
import logging
import subprocess
from unittest.mock import MagicMock, patch

import pytest

from setlister.ingest import size_check
from setlister.ingest.size_check import (
    YoutubeProbe,
    YoutubeProbeError,
    check_upload_size,
    probe_youtube,
)
from setlister.ingest.youtube import BotCheckCooldown

pytestmark = pytest.mark.unit


def _fake_ytdlp_result(payload: dict[str, str | int | None]) -> MagicMock:
    return MagicMock(returncode=0, stdout=json.dumps(payload, ensure_ascii=False).encode("utf-8"), stderr=b"")


@pytest.fixture(autouse=True)
def fresh_bot_check_cooldown(monkeypatch: pytest.MonkeyPatch) -> BotCheckCooldown:
    cooldown = BotCheckCooldown(clock=lambda: 0.0)
    monkeypatch.setattr(size_check, "BOT_CHECK_COOLDOWN", cooldown)
    return cooldown


def test_probe_retries_the_bot_check_then_succeeds(
    caplog: pytest.LogCaptureFixture, fresh_bot_check_cooldown: BotCheckCooldown
) -> None:
    blocked = MagicMock(returncode=1, stderr=b"Sign in to confirm https://signed.example/?token=SECRET")
    success = _fake_ytdlp_result({"title": "노래 방송", "duration": 120, "filesize": 1024})
    waits: list[float] = []
    with patch("subprocess.run", side_effect=[blocked, blocked, success]) as run:
        probe = probe_youtube("https://youtube.com/watch?v=abc", sleep=waits.append)
    assert run.call_count == 3
    assert waits == [5.0, 10.0]
    assert caplog.messages == [
        "YouTube lookup: access, retry 2/3 in 5s",
        "YouTube lookup: access, retry 3/3 in 10s",
    ]
    assert all(record.levelno == logging.WARNING for record in caplog.records)
    assert "SECRET" not in caplog.text
    assert "https://" not in caplog.text
    assert probe == YoutubeProbe(
        title="노래 방송", duration_seconds=120.0, estimated_bytes=1024, within_limit=True
    )
    assert fresh_bot_check_cooldown.retries_allowed() is True


def test_probe_gives_up_after_three_bot_checks(
    caplog: pytest.LogCaptureFixture, fresh_bot_check_cooldown: BotCheckCooldown
) -> None:
    blocked = MagicMock(returncode=1, stderr=b"ERROR: Sign in to confirm you're not a bot")
    waits: list[float] = []
    with patch("subprocess.run", return_value=blocked) as run, pytest.raises(YoutubeProbeError) as exc:
        probe_youtube("https://youtube.com/watch?v=abc", sleep=waits.append)
    assert run.call_count == 3
    assert waits == [5.0, 10.0]
    assert str(exc.value) == "could not read the YouTube video"
    assert caplog.messages == [
        "YouTube lookup: access, retry 2/3 in 5s",
        "YouTube lookup: access, retry 3/3 in 10s",
        "YouTube lookup: access",
    ]
    assert fresh_bot_check_cooldown.retries_allowed() is False


@pytest.mark.parametrize("stderr", ["HTTP Error 403", "HTTP Error 429", "video unavailable"])
def test_probe_does_not_retry_other_failures(stderr: str, fresh_bot_check_cooldown: BotCheckCooldown) -> None:
    waits: list[float] = []
    with (
        patch("subprocess.run", return_value=MagicMock(returncode=1, stderr=stderr)) as run,
        pytest.raises(YoutubeProbeError) as exc,
    ):
        probe_youtube("https://youtube.com/watch?v=abc", sleep=waits.append)
    run.assert_called_once()
    assert waits == []
    assert str(exc.value) == "could not read the YouTube video"
    assert fresh_bot_check_cooldown.retries_allowed() is True


def test_probe_skips_retries_during_the_cooldown(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    now = 0.0
    cooldown = BotCheckCooldown(clock=lambda: now)
    monkeypatch.setattr(size_check, "BOT_CHECK_COOLDOWN", cooldown)
    blocked = MagicMock(returncode=1, stderr=b"Sign in to confirm")
    waits: list[float] = []
    with patch("subprocess.run", return_value=blocked) as run:
        with pytest.raises(YoutubeProbeError):
            probe_youtube("https://youtube.com/watch?v=abc", sleep=waits.append)
        assert run.call_count == 3
        assert waits == [5.0, 10.0]
        waits.clear()
        caplog.clear()
        now = 599.0
        with pytest.raises(YoutubeProbeError):
            probe_youtube("https://youtube.com/watch?v=abc", sleep=waits.append)
        assert run.call_count == 4
        assert waits == []
        assert caplog.messages == ["YouTube lookup: access"]
        now = 600.0
        assert cooldown.retries_allowed() is True
        with pytest.raises(YoutubeProbeError):
            probe_youtube("https://youtube.com/watch?v=abc", sleep=waits.append)
        assert run.call_count == 7
        assert waits == [5.0, 10.0]


def test_probe_youtube_returns_title_duration_and_size_verdict():
    fake = _fake_ytdlp_result(
        {"title": "240518 노래방송 다시보기", "duration": 15158, "filesize": 100 * 1024 * 1024}
    )
    with patch("subprocess.run", return_value=fake) as mock_run:
        probe = probe_youtube("https://youtube.com/watch?v=abc")

    assert probe == YoutubeProbe(
        title="240518 노래방송 다시보기",
        duration_seconds=15158.0,
        estimated_bytes=100 * 1024 * 1024,
        within_limit=True,
        thumbnail_url=None,
        channel_name=None,
    )
    mock_run.assert_called_once()
    assert mock_run.call_args.args[0] == [
        "yt-dlp",
        "-f",
        "bestaudio",
        "--dump-json",
        "--",
        "https://youtube.com/watch?v=abc",
    ]
    assert mock_run.call_args.kwargs["timeout"] == 30


def test_probe_youtube_leaves_title_and_duration_none_when_missing():
    fake = _fake_ytdlp_result({"filesize": 100 * 1024 * 1024})
    with patch("subprocess.run", return_value=fake):
        probe = probe_youtube("https://youtube.com/watch?v=abc")

    assert probe.title is None
    assert probe.duration_seconds is None


def test_probe_youtube_returns_thumbnail_and_channel_name():
    fake = _fake_ytdlp_result(
        {
            "filesize": 100 * 1024 * 1024,
            "thumbnail": "https://i.ytimg.com/vi/abc/hqdefault.jpg",
            "uploader": "모던 아이돌 채널",
        }
    )
    with patch("subprocess.run", return_value=fake):
        probe = probe_youtube("https://youtube.com/watch?v=abc")

    assert probe.thumbnail_url == "https://i.ytimg.com/vi/abc/hqdefault.jpg"
    assert probe.channel_name == "모던 아이돌 채널"


def test_probe_youtube_falls_back_to_channel_when_uploader_missing():
    fake = _fake_ytdlp_result({"filesize": 100 * 1024 * 1024, "channel": "모던 아이돌 채널"})
    with patch("subprocess.run", return_value=fake):
        probe = probe_youtube("https://youtube.com/watch?v=abc")

    assert probe.channel_name == "모던 아이돌 채널"


def test_probe_youtube_leaves_thumbnail_and_channel_name_none_when_missing():
    fake = _fake_ytdlp_result({"filesize": 100 * 1024 * 1024})
    with patch("subprocess.run", return_value=fake):
        probe = probe_youtube("https://youtube.com/watch?v=abc")

    assert probe.thumbnail_url is None
    assert probe.channel_name is None


def test_probe_youtube_rejects_when_over_cap():
    fake = _fake_ytdlp_result({"filesize": 600 * 1024 * 1024})
    with patch("subprocess.run", return_value=fake):
        assert probe_youtube("https://youtube.com/watch?v=abc").within_limit is False


def test_probe_youtube_falls_back_to_filesize_approx():
    fake = _fake_ytdlp_result({"filesize": None, "filesize_approx": 400 * 1024 * 1024})
    with patch("subprocess.run", return_value=fake):
        probe = probe_youtube("https://youtube.com/watch?v=abc")

    assert probe.estimated_bytes == 400 * 1024 * 1024
    assert probe.within_limit is True


def test_probe_youtube_estimates_from_duration_when_filesize_missing():
    # 10 hours * ~16KB/s (128kbps audio estimate) ~= 562.5MB > 500MB cap
    fake = _fake_ytdlp_result({"duration": 10 * 3600})
    with patch("subprocess.run", return_value=fake):
        probe = probe_youtube("https://youtube.com/watch?v=abc")

    assert probe.estimated_bytes == 10 * 3600 * 16 * 1024
    assert probe.within_limit is False


def test_probe_youtube_raises_when_ytdlp_fails():
    fake = MagicMock(returncode=1, stdout="", stderr="video unavailable")
    with (
        patch("subprocess.run", return_value=fake),
        pytest.raises(YoutubeProbeError, match="^could not read the YouTube video$"),
    ):
        probe_youtube("https://youtube.com/watch?v=bad")


def test_probe_youtube_reports_timeout():
    with (
        patch("subprocess.run", side_effect=subprocess.TimeoutExpired("yt-dlp", 30)),
        pytest.raises(YoutubeProbeError, match="^YouTube video lookup timed out$"),
    ):
        probe_youtube("https://youtube.com/watch?v=YXcQtsZGdYc")


def test_probe_youtube_handles_failure_to_start():
    with (
        patch("subprocess.run", side_effect=FileNotFoundError("yt-dlp")),
        pytest.raises(YoutubeProbeError, match="^could not read the YouTube video$"),
    ):
        probe_youtube("https://youtube.com/watch?v=YXcQtsZGdYc")


@pytest.mark.parametrize("stdout", [b"incomplete JSON", b"[]", b"\xff"])
def test_probe_youtube_rejects_unreadable_metadata(stdout: bytes):
    with (
        patch("subprocess.run", return_value=MagicMock(returncode=0, stdout=stdout)),
        pytest.raises(YoutubeProbeError, match="^could not read the YouTube video$"),
    ):
        probe_youtube("https://youtube.com/watch?v=YXcQtsZGdYc")


def test_probe_youtube_raises_when_no_size_or_duration_available():
    fake = _fake_ytdlp_result({})
    with (
        patch("subprocess.run", return_value=fake),
        pytest.raises(YoutubeProbeError, match="^could not determine the video size$"),
    ):
        probe_youtube("https://youtube.com/watch?v=weird")


def test_check_upload_size_passes_when_under_cap():
    assert check_upload_size(100 * 1024 * 1024) is True


def test_check_upload_size_rejects_when_over_cap():
    assert check_upload_size(600 * 1024 * 1024) is False


def test_check_upload_size_allows_through_when_header_missing():
    # Content-Length can be absent; the real enforcement for that case is the
    # streaming byte-count check added when the upload endpoint is built (Task 5).
    assert check_upload_size(None) is True


def test_probe_reports_the_failed_lookup_category(caplog: pytest.LogCaptureFixture) -> None:
    result = subprocess.CompletedProcess(
        ["yt-dlp"], 1, stderr=b"HTTP Error 403 https://signed.example/media?token=SECRET"
    )
    with patch("subprocess.run", return_value=result), pytest.raises(YoutubeProbeError) as exc:
        probe_youtube("https://www.youtube.com/watch?v=abc")
    assert str(exc.value) == "could not read the YouTube video"
    assert caplog.messages == ["YouTube lookup: access"]
    assert "SECRET" not in caplog.text
    assert "https://" not in caplog.text


def test_probe_timeout_logs_and_raises(caplog: pytest.LogCaptureFixture) -> None:
    error = subprocess.TimeoutExpired("yt-dlp", 30)
    with patch("subprocess.run", side_effect=error), pytest.raises(YoutubeProbeError) as exc:
        probe_youtube("https://www.youtube.com/watch?v=abc")
    assert str(exc.value) == "YouTube video lookup timed out"
    assert caplog.messages == ["YouTube lookup: timeout"]
    assert "SECRET" not in caplog.text
    assert "https://" not in caplog.text


def test_probe_oserror_logs_a_runtime_failure(caplog: pytest.LogCaptureFixture) -> None:
    error = OSError("SECRET")
    with patch("subprocess.run", side_effect=error), pytest.raises(YoutubeProbeError) as exc:
        probe_youtube("https://www.youtube.com/watch?v=abc")
    assert str(exc.value) == "could not read the YouTube video"
    assert caplog.messages == ["YouTube lookup: runtime"]
    assert "SECRET" not in caplog.text
    assert "https://" not in caplog.text
