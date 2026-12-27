from __future__ import annotations

import json
import subprocess

import pytest

from setlister.catalog.collect import (
    CollectedSetlist,
    CollectError,
    collect,
    pick_setlist,
    run_yt_dlp,
    video_texts,
)
from setlister.catalog.setlist import SetlistEntry, parse_setlist
from setlister.ingest.channel import ChannelVideo

pytestmark = pytest.mark.unit


def _text(count: int, prefix: str = "곡") -> str:
    return "\n".join(f"00:{index:02d} {prefix}{index}(가수)" for index in range(count))


def _entries(count: int, prefix: str = "곡") -> list[SetlistEntry]:
    return [
        SetlistEntry(index, f"{prefix}{index}", "가수", f"{prefix}{index}(가수)") for index in range(count)
    ]


def test_video_texts_runs_the_exact_command() -> None:
    calls: list[list[str]] = []

    def run(args: list[str]) -> str:
        calls.append(args)
        return json.dumps(
            {
                "title": "방송 제목",
                "description": "설명",
                "comments": [
                    {"text": "첫 댓글"},
                    None,
                    "bad",
                    {},
                    {"text": 1},
                    {"text": ""},
                    {"text": "끝 댓글"},
                ],
            }
        )

    assert video_texts(run, "fixture") == ("방송 제목", ["설명", "첫 댓글", "", "끝 댓글"])
    assert calls == [
        [
            "yt-dlp",
            "--skip-download",
            "--write-comments",
            "--no-warnings",
            "--extractor-args",
            "youtube:max_comments=200,all,0,0;comment_sort=top",
            "-J",
            "--",
            "https://www.youtube.com/watch?v=fixture",
        ]
    ]
    for raw in ["{}", '{"title": 1, "description": null, "comments": {}}', '{"comments": null}']:
        assert video_texts(lambda args, raw=raw: raw, "fixture") == (None, [""])
    for raw in ["not JSON", "[]", "null"]:
        with pytest.raises(CollectError):
            video_texts(lambda args, raw=raw: raw, "fixture")


def test_picks_the_text_with_most_entries() -> None:
    assert pick_setlist([_text(5, "설명"), _text(7, "댓글"), _text(6, "다음")]) == (1, _entries(7, "댓글"))
    assert pick_setlist([_text(6, "먼저"), _text(6, "나중")]) == (0, _entries(6, "먼저"))


def test_picks_the_text_with_most_songlike_entries() -> None:
    highlights = "\n".join(f"01:{index:02d} 재미있는 장면{index}" for index in range(20))
    mixed = _text(5) + "\n" + highlights
    assert pick_setlist([highlights, mixed]) == (1, parse_setlist(mixed))
    assert pick_setlist([mixed, _text(6)]) == (1, _entries(6))
    assert pick_setlist([_text(5), mixed]) == (0, _entries(5))
    assert pick_setlist([highlights + "\n" + _text(4)]) is None


@pytest.mark.parametrize("count", [0, 1, 4, 5])
def test_needs_five_entries(count: int) -> None:
    assert pick_setlist(["인사말", _text(count)]) == ((1, _entries(count)) if count >= 5 else None)
    assert pick_setlist([]) is None


def test_collect_skips_excluded_and_failed_videos() -> None:
    ids = ["excluded", "failed", "bad-json", "empty", "description", "comment"]
    videos = [
        ChannelVideo(video_id, "목록 제목", f"https://www.youtube.com/watch?v={video_id}", None, None)
        for video_id in ids
    ]
    calls: list[str] = []

    def run(args: list[str]) -> str:
        video_id = args[-1].split("=")[-1]
        calls.append(video_id)
        if video_id == "failed":
            raise CollectError("fixture failure")
        if video_id == "bad-json":
            return "not JSON"
        if video_id == "description":
            return json.dumps(
                {"title": "본문 방송", "description": _text(5), "comments": [{"text": _text(4)}]}
            )
        if video_id == "comment":
            return json.dumps({"description": _text(4), "comments": [{"text": _text(6)}]})
        assert video_id == "empty"
        return "{}"

    assert collect(run, videos, {"excluded"}) == [
        CollectedSetlist("description", "본문 방송", "description", _entries(5)),
        CollectedSetlist("comment", None, "comment", _entries(6)),
    ]
    assert calls == ids[1:]


@pytest.mark.parametrize("outcome", ["success", "failure", "timeout"])
def test_run_yt_dlp_raises_on_failure_and_timeout(monkeypatch: pytest.MonkeyPatch, outcome: str) -> None:
    calls: list[list[str]] = []

    def run(
        args: list[str], *, capture_output: bool, text: bool, encoding: str, timeout: int, check: bool
    ) -> subprocess.CompletedProcess[str]:
        calls.append(args)
        assert capture_output is True
        assert text is True
        assert encoding == "utf-8"
        assert timeout == 300
        assert check is False
        if outcome == "timeout":
            raise subprocess.TimeoutExpired(args, timeout)
        return subprocess.CompletedProcess(
            args, 1 if outcome == "failure" else 0, stdout="출력", stderr="오류"
        )

    monkeypatch.setattr(subprocess, "run", run)
    args = ["yt-dlp", "--skip-download", "fixture"]
    if outcome == "success":
        assert run_yt_dlp(args) == "출력"
    else:
        with pytest.raises(CollectError):
            run_yt_dlp(args)
    assert calls == [args]
