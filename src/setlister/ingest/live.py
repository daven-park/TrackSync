import json
import logging
import os
import subprocess
from dataclasses import dataclass
from pathlib import Path

from pydantic import JsonValue, TypeAdapter

from setlister.ingest.ffmpeg import TARGET_SAMPLE_RATE
from setlister.ingest.youtube import report_failure

MAX_RECORDING_SECONDS = 8 * 60 * 60
CHECK_SECONDS = 600
POLL_SECONDS = 5


class LiveProbeError(Exception):
    """The URL is not a YouTube live that is on air right now. The message is the 422 detail."""


@dataclass(frozen=True)
class LiveProbe:
    title: str | None
    channel_name: str | None
    thumbnail_url: str | None


def probe_live(url: str) -> LiveProbe:
    if os.environ.get("SETLISTER_FAKE_LIVE") == "1":
        return LiveProbe("E2E 라이브", "E2E 채널", None)
    try:
        result = subprocess.run(
            ["yt-dlp", "--dump-json", "--no-playlist", url],
            capture_output=True,
            text=True,
            check=False,
            timeout=60,
        )
    except subprocess.TimeoutExpired as exc:
        logging.getLogger(__name__).warning("YouTube live: timeout")
        raise LiveProbeError("could not read the stream") from exc
    except OSError as exc:
        logging.getLogger(__name__).warning("YouTube live: runtime")
        raise LiveProbeError("could not read the stream") from exc
    if result.returncode != 0:
        report_failure("live", result.stderr)
        raise LiveProbeError("could not read the stream")
    try:
        data: JsonValue = TypeAdapter(JsonValue).validate_python(json.loads(result.stdout))
    except json.JSONDecodeError as exc:
        raise LiveProbeError("could not read the stream") from exc
    if not isinstance(data, dict):
        raise LiveProbeError("not a live stream")
    if data.get("live_status") == "is_upcoming":
        raise LiveProbeError("the stream has not started yet")
    if data.get("live_status") != "is_live":
        raise LiveProbeError("not a live stream")
    title = data.get("title")
    channel = data.get("uploader")
    if not isinstance(channel, str):
        channel = data.get("channel")
    thumbnail = data.get("thumbnail")
    return LiveProbe(
        title if isinstance(title, str) else None,
        channel if isinstance(channel, str) else None,
        thumbnail if isinstance(thumbnail, str) and thumbnail.startswith("https://") else None,
    )


def recorder_command(url: str, out_path: Path) -> list[str]:
    if os.environ.get("SETLISTER_FAKE_LIVE") == "1":
        return [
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
            str(out_path),
        ]
    return ["yt-dlp", "-f", "bestaudio", "--hls-use-mpegts", "--no-part", "--quiet", "-o", str(out_path), url]


def extract_window(source: Path, start: float, length: float, out_path: Path) -> Path:
    subprocess.run(
        [
            "ffmpeg",
            "-nostdin",
            "-loglevel",
            "error",
            "-y",
            "-ss",
            f"{start:.3f}",
            "-t",
            f"{length:.3f}",
            "-i",
            str(source),
            "-ac",
            "1",
            "-ar",
            str(TARGET_SAMPLE_RATE),
            str(out_path),
        ],
        check=True,
        capture_output=True,
    )
    return out_path
