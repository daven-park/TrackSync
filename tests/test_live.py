import json
import subprocess
from pathlib import Path
from unittest.mock import patch

import pytest

from setlister.ingest.ffmpeg import TARGET_SAMPLE_RATE
from setlister.ingest.live import (
    CHECK_SECONDS,
    MAX_RECORDING_SECONDS,
    POLL_SECONDS,
    LiveProbe,
    LiveProbeError,
    extract_window,
    probe_live,
    recorder_command,
)

pytestmark = pytest.mark.unit

URL = "https://www.youtube.com/watch?v=liveStream1"


def test_probe_live_validates_metadata_and_reports_non_live_or_failed_probes(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("SETLISTER_FAKE_LIVE", raising=False)
    assert (MAX_RECORDING_SECONDS, CHECK_SECONDS, POLL_SECONDS) == (28800, 600, 5)
    for fields, expected in [
        (
            {"title": "방송", "uploader": "방송인", "channel": "채널", "thumbnail": "https://img/x"},
            LiveProbe("방송", "방송인", "https://img/x"),
        ),
        ({"channel": "채널", "thumbnail": "http://img/x"}, LiveProbe(None, "채널", None)),
        ({"title": 1, "uploader": None, "channel": 1, "thumbnail": 1}, LiveProbe(None, None, None)),
        ({}, LiveProbe(None, None, None)),
    ]:
        response = subprocess.CompletedProcess([], 0, stdout=json.dumps({"live_status": "is_live", **fields}))
        with patch("subprocess.run", return_value=response) as run:
            assert probe_live(URL) == expected
            run.assert_called_once_with(
                ["yt-dlp", "--dump-json", "--no-playlist", URL],
                capture_output=True,
                text=True,
                check=False,
                timeout=60,
            )
    for body, message in [
        ({"live_status": "is_upcoming"}, "the stream has not started yet"),
        ({"live_status": "was_live"}, "not a live stream"),
        ({}, "not a live stream"),
        ([], "not a live stream"),
    ]:
        with (
            patch("subprocess.run", return_value=subprocess.CompletedProcess([], 0, stdout=json.dumps(body))),
            pytest.raises(LiveProbeError, match=f"^{message}$"),
        ):
            probe_live(URL)
    for response in [
        subprocess.CompletedProcess([], 1, stdout=""),
        subprocess.CompletedProcess([], 0, stdout="not JSON"),
    ]:
        with (
            patch("subprocess.run", return_value=response),
            pytest.raises(LiveProbeError, match="^could not read the stream$"),
        ):
            probe_live(URL)
    with (
        patch("subprocess.run", side_effect=subprocess.TimeoutExpired("yt-dlp", 60)),
        pytest.raises(LiveProbeError, match="^could not read the stream$"),
    ):
        probe_live(URL)
    monkeypatch.setenv("SETLISTER_FAKE_LIVE", "1")
    with patch("subprocess.run") as run:
        assert probe_live(URL) == LiveProbe("E2E 라이브", "E2E 채널", None)
        run.assert_not_called()


def test_recorder_and_window_commands_match_the_contract(monkeypatch: pytest.MonkeyPatch) -> None:
    source, output = Path("recording/live.ts"), Path("recording/window.wav")
    monkeypatch.delenv("SETLISTER_FAKE_LIVE", raising=False)
    with patch("subprocess.run") as run:
        assert recorder_command(URL, source) == [
            "yt-dlp",
            "-f",
            "bestaudio",
            "--hls-use-mpegts",
            "--no-part",
            "--quiet",
            "-o",
            str(source),
            URL,
        ]
        monkeypatch.setenv("SETLISTER_FAKE_LIVE", "1")
        assert recorder_command(URL, source) == [
            "ffmpeg",
            "-nostdin",
            "-loglevel",
            "error",
            "-re",
            "-f",
            "lavfi",
            "-i",
            "anullsrc=r=16000:cl=mono",
            "-c:a",
            "aac",
            "-f",
            "mpegts",
            str(source),
        ]
        run.assert_not_called()
        assert extract_window(source, 600.1234, 599.8766, output) == output
        run.assert_called_once_with(
            [
                "ffmpeg",
                "-nostdin",
                "-loglevel",
                "error",
                "-y",
                "-ss",
                "600.123",
                "-t",
                "599.877",
                "-i",
                str(source),
                "-ac",
                "1",
                "-ar",
                str(TARGET_SAMPLE_RATE),
                str(output),
            ],
            check=True,
            capture_output=True,
        )
    with (
        patch("subprocess.run", side_effect=subprocess.CalledProcessError(1, "ffmpeg")),
        pytest.raises(subprocess.CalledProcessError),
    ):
        extract_window(source, 0, 600, output)


def test_probe_live_oserror_is_an_unreadable_stream(caplog: pytest.LogCaptureFixture) -> None:
    error = OSError("SECRET")
    with patch("subprocess.run", side_effect=error), pytest.raises(LiveProbeError) as exc:
        probe_live(URL)
    assert str(exc.value) == "could not read the stream"
    assert caplog.messages == ["YouTube live: runtime"]
    assert "SECRET" not in caplog.text
    assert "https://" not in caplog.text


def test_probe_live_reports_the_failure_category(caplog: pytest.LogCaptureFixture) -> None:
    result = subprocess.CompletedProcess(
        ["yt-dlp"], 1, stderr=b"HTTP Error 403 https://signed.example/media?token=SECRET"
    )
    with patch("subprocess.run", return_value=result), pytest.raises(LiveProbeError) as exc:
        probe_live(URL)
    assert str(exc.value) == "could not read the stream"
    assert caplog.messages == ["YouTube live: access"]
    assert "SECRET" not in caplog.text
    assert "https://" not in caplog.text
