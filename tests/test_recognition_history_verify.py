from __future__ import annotations

import json
from collections.abc import Sequence
from dataclasses import asdict
from pathlib import Path
from typing import Literal

import httpx
import numpy as np
import numpy.typing as npt
import pytest
from pydantic import JsonValue, TypeAdapter

from setlister.catalog.collect import CollectedSetlist
from setlister.catalog.models import ItunesTrack
from setlister.catalog.resolve import ResolvedSong
from setlister.catalog.setlist import parse_setlist
from setlister.recognition import history
from setlister.recognition.extend import Embed

pytestmark = pytest.mark.unit


def _read(path: Path) -> JsonValue:
    return TypeAdapter(JsonValue).validate_json(path.read_bytes())


def _song(index: int, match: Literal["artist", "title"] = "title") -> ResolvedSong:
    return ResolvedSong(
        f"it{index}",
        f"곡{index}",
        f"가수{index}",
        index,
        180.0,
        f"https://fixture.test/{index}",
        match,
        f"Song{index}",
        f"Artist{index}",
    )


class VerificationFixture:
    def __init__(self, root: Path, songs: list[ResolvedSong], videos: list[str]) -> None:
        self.root = root
        self.audio = root / "audio"
        self.out = root / "out"
        self.commands: list[list[str]] = []
        self.ffmpeg_calls: list[list[str]] = []
        self.fetched: list[str] = []
        self.embedded: list[tuple[str, list[tuple[float, float]]]] = []
        self.searches: list[tuple[str, str]] = []
        self.lookups: list[tuple[list[int], str]] = []
        self.failures: set[str] = set()
        self.preview_scores = {1: 0.9, 2: 0.6, 3: 0.2, 4: 0.1, 5: 0.95, 30: 0.85, 40: 0.79}
        self.decoded: dict[Path, str] = {}
        rows: list[dict[str, JsonValue]] = [{**asdict(song), "count": 7} for song in songs]
        self.rows = rows
        (root / "resolved.json").write_text(json.dumps(rows), encoding="utf-8")
        lines: list[dict[str, JsonValue]] = [
            {
                "video_id": video,
                "seconds": 30 + i * 40,
                "next_seconds": 65 + i * 40,
                "raw": song.title,
                "song_id": song.song_id,
                "match": song.match,
            }
            for i, (song, video) in enumerate(zip(songs, videos, strict=True))
        ]
        lines.append(
            {
                "video_id": "unused",
                "seconds": 0,
                "next_seconds": None,
                "raw": "곡 아님",
                "song_id": None,
                "match": None,
            }
        )
        self.write_lines(lines)
        (root / "setlists.json").write_text(
            json.dumps(
                [
                    asdict(CollectedSetlist(video, None, "comment", parse_setlist("00:30 노래(가수)")))
                    for video in dict.fromkeys(videos)
                ]
            ),
            encoding="utf-8",
        )

    def write_lines(self, lines: list[dict[str, JsonValue]]) -> None:
        (self.root / "lines.json").write_text(json.dumps(lines), encoding="utf-8")

    def argv(self, *extra: str) -> list[str]:
        return [
            "verify",
            "--setlists",
            str(self.root / "setlists.json"),
            "--lines",
            str(self.root / "lines.json"),
            "--resolved",
            str(self.root / "resolved.json"),
            "--base",
            str(self.root / "base"),
            "--audio-dir",
            str(self.audio),
            "--out",
            str(self.out),
            "--yt-dlp-arg=--js-runtimes",
            "--yt-dlp-arg=node",
            *extra,
        ]

    def run(self, command: list[str]) -> str:
        self.commands.append(command)
        video = command[-1].split("=")[-1]
        if video in self.failures:
            raise OSError("가짜 다운로드 실패")
        destination = Path(command[command.index("-o") + 1].replace("%(ext)s", "m4a"))
        destination.write_text(video, encoding="utf-8")
        return ""

    def ffmpeg(self, command: list[str]) -> None:
        self.ffmpeg_calls.append(command)
        destination = Path(command[-1])
        self.decoded[destination] = Path(command[command.index("-i") + 1]).read_text(encoding="utf-8")
        destination.write_bytes(b"fixture")

    def fetch(self, url: str, destination: Path) -> None:
        self.fetched.append(url)
        destination.write_text(url.rsplit("/", 1)[-1], encoding="utf-8")

    def decode(self, source: Path, destination: Path) -> float:
        self.decoded[destination] = source.read_text(encoding="utf-8")
        destination.write_bytes(b"fixture")
        return 30.0

    def embed(self, path: Path, windows: list[tuple[float, float]]) -> npt.NDArray[np.float32]:
        assert path.is_file()
        name = self.decoded[path]
        self.embedded.append((name, windows))
        score = self.preview_scores[int(name)] if name.isdecimal() else 1.0
        return np.tile(np.array([[score, np.sqrt(1 - score**2)]], dtype=np.float32), (len(windows), 1))

    def search_tracks(self, term: str, country: str = "US") -> list[ItunesTrack]:
        self.searches.append((term, country))
        index = {"곡3": 30, "Song3": 30, "곡4": 40, "Song4": 40}.get(term)
        if index is None:
            return []
        return [
            ItunesTrack(
                trackId=index,
                trackName=f"곡{index // 10}",
                artistName="대체 가수",
                artistId=index,
                previewUrl=f"https://fixture.test/{index}",
                trackTimeMillis=180000,
            )
        ]

    def lookup_tracks(self, ids: Sequence[int], country: str = "KR") -> list[ItunesTrack]:
        self.lookups.append((list(ids), country))
        return []

    def invoke(self, *extra: str) -> None:
        history.main(
            self.argv(*extra),
            run=self.run,
            ffmpeg=self.ffmpeg,
            embed=self.embed,
            client=self,
            fetch=self.fetch,
            decode=self.decode,
        )


def test_verify_keeps_replaces_and_drops_by_audio(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    fixture = VerificationFixture(tmp_path, [_song(i) for i in range(1, 5)], ["a", "b", "c", "d"])
    fixture.invoke()
    result = TypeAdapter(list[dict[str, JsonValue]]).validate_python(_read(fixture.out / "verified.json"))
    assert result[:2] == fixture.rows[:2]
    assert [(row["song_id"], row["match"], row["count"]) for row in result] == [
        ("it1", "title", 7),
        ("it2", "title", 7),
        ("it30", "audio", 7),
    ]
    report = TypeAdapter(list[dict[str, JsonValue]]).validate_python(
        _read(fixture.out / "verify-report.json")
    )
    assert [row["verdict"] for row in report] == ["verified", "unclear", "wrong", "wrong"]
    for row, score in zip(report, [0.9, 0.6, 0.2, 0.1], strict=True):
        assert row["scores"] == pytest.approx([score])
        assert list(row) == [
            "song_id",
            "title",
            "artist",
            "verdict",
            "scores",
            "replacement",
            "replacement_score",
        ]
    assert [row["replacement"] for row in report] == [None, None, "it30", None]
    assert report[2]["replacement_score"] == pytest.approx(0.85)
    assert report[3]["replacement_score"] is None
    summary = json.loads(capsys.readouterr().out)
    assert summary == {"verified": 1, "unclear": 1, "replaced": 1, "dropped": 1, "skipped": 0}
    assert list(summary) == ["verified", "unclear", "replaced", "dropped", "skipped"]
    assert fixture.commands[0] == [
        "yt-dlp",
        "-f",
        "bestaudio[ext=m4a]/bestaudio",
        "-o",
        str(fixture.audio / "a.%(ext)s"),
        "--js-runtimes",
        "node",
        "--",
        "https://www.youtube.com/watch?v=a",
    ]
    assert fixture.ffmpeg_calls[0][:-1] == [
        "ffmpeg",
        "-nostdin",
        "-v",
        "error",
        "-y",
        "-ss",
        "15.0",
        "-t",
        "50.0",
        "-i",
        str(fixture.audio / "a.m4a"),
        "-vn",
        "-ac",
        "1",
        "-ar",
        "22050",
    ]
    assert fixture.embedded[0] == ("a", [(0, 20), (10, 30), (20, 40), (30, 50)])
    assert ("1", [(0, 20), (10, 30)]) in fixture.embedded
    assert fixture.lookups == [([30], "KR"), ([40], "KR")]


@pytest.mark.parametrize("cached", [False, True])
def test_verify_downloads_each_video_once_and_skips_failed_downloads(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    caplog: pytest.LogCaptureFixture,
    cached: bool,
) -> None:
    fixture = VerificationFixture(
        tmp_path, [_song(1), _song(2), _song(3), _song(4)], ["a", "a", "bad", "bad"]
    )
    fixture.failures.add("bad")
    fixture.audio.mkdir()
    if cached:
        (fixture.audio / "a.webm").write_text("a", encoding="utf-8")
    fixture.invoke()
    assert len(fixture.commands) == (1 if cached else 2)
    assert sum(command[-1].endswith("=bad") for command in fixture.commands) == 1
    assert "bad" in caplog.text
    assert _read(fixture.out / "verified.json") == fixture.rows
    report = TypeAdapter(list[dict[str, JsonValue]]).validate_python(
        _read(fixture.out / "verify-report.json")
    )
    assert [row["verdict"] for row in report] == ["verified", "unclear", "skipped", "skipped"]
    assert report[2]["scores"] == []
    assert fixture.fetched == ["https://fixture.test/1", "https://fixture.test/2"]
    assert json.loads(capsys.readouterr().out) == {
        "verified": 1,
        "unclear": 1,
        "replaced": 0,
        "dropped": 0,
        "skipped": 2,
    }


@pytest.mark.parametrize("all_songs", [False, True])
def test_verify_all_checks_artist_matches_too(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    all_songs: bool,
) -> None:
    fixture = VerificationFixture(tmp_path, [_song(5, "artist")], ["a"])
    fixture.invoke(*(["--all"] if all_songs else []))
    assert _read(fixture.out / "verified.json") == fixture.rows
    report = TypeAdapter(list[dict[str, JsonValue]]).validate_python(
        _read(fixture.out / "verify-report.json")
    )
    assert len(report) == int(all_songs)
    assert len(fixture.commands) == int(all_songs)
    assert json.loads(capsys.readouterr().out) == {
        "verified": int(all_songs),
        "unclear": 0,
        "replaced": 0,
        "dropped": 0,
        "skipped": 0,
    }


def test_verify_without_lines_keeps_the_song(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    fixture = VerificationFixture(tmp_path, [_song(1)], ["a"])
    fixture.write_lines([])
    fixture.invoke()
    assert _read(fixture.out / "verified.json") == fixture.rows
    assert fixture.commands == [] and fixture.fetched == []
    assert json.loads(capsys.readouterr().out)["skipped"] == 1


def test_verify_default_dependencies_are_connected(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    fixture = VerificationFixture(tmp_path, [_song(1)], ["a"])
    loaded: list[Path] = []

    def load(path: Path) -> Embed:
        loaded.append(path)
        return fixture.embed

    def client(http: httpx.Client) -> VerificationFixture:
        assert http.headers["User-Agent"]
        return fixture

    def fetch(http: httpx.Client, url: str, destination: Path) -> None:
        fixture.fetch(url, destination)

    monkeypatch.setattr(history, "run_yt_dlp", fixture.run)
    monkeypatch.setattr(history, "run_ffmpeg", fixture.ffmpeg)
    monkeypatch.setattr(history, "load_embed", load)
    monkeypatch.setattr(history, "ItunesClient", client)
    monkeypatch.setattr(history, "_download", fetch)
    monkeypatch.setattr(history, "_decode", fixture.decode)
    history.main(fixture.argv())
    assert _read(fixture.out / "verified.json") == fixture.rows
    assert loaded == [tmp_path / "base"]
    assert json.loads(capsys.readouterr().out)["verified"] == 1


def test_verify_scores_remaining_lines_when_one_video_fails(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    fixture = VerificationFixture(tmp_path, [_song(1)], ["a"])
    fixture.failures.add("bad")
    fixture.write_lines(
        [
            {
                "video_id": video,
                "seconds": 5,
                "next_seconds": end,
                "raw": "곡1",
                "song_id": "it1",
                "match": "title",
            }
            for video, end in [("bad", 12), ("a", 12), ("a", None)]
        ]
    )
    fixture.invoke()
    report = TypeAdapter(list[dict[str, JsonValue]]).validate_python(
        _read(fixture.out / "verify-report.json")
    )
    assert report[0]["scores"] == pytest.approx([0.9, 0.9])
    assert _read(fixture.out / "verified.json") == fixture.rows
    assert len(fixture.commands) == 2
    assert fixture.fetched == ["https://fixture.test/1"]
    assert fixture.embedded[0] == ("a", [(0, 12)])
    assert len(fixture.embedded[1][1]) == 29
    assert json.loads(capsys.readouterr().out)["verified"] == 1


def test_verify_skips_a_download_that_produces_no_file(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    caplog: pytest.LogCaptureFixture,
) -> None:
    fixture = VerificationFixture(tmp_path, [_song(1)], ["a"])
    fixture.audio.mkdir()
    (fixture.audio / "a.directory").mkdir()
    history.main(
        fixture.argv(),
        run=lambda command: "",
        ffmpeg=fixture.ffmpeg,
        embed=fixture.embed,
        client=fixture,
        fetch=fixture.fetch,
        decode=fixture.decode,
    )
    assert _read(fixture.out / "verified.json") == fixture.rows
    assert "a" in caplog.text
    assert json.loads(capsys.readouterr().out)["skipped"] == 1


def test_verify_drops_a_wrong_song_with_no_alternatives(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    fixture = VerificationFixture(tmp_path, [_song(6)], ["a"])
    fixture.preview_scores[6] = 0.1
    fixture.invoke()
    assert _read(fixture.out / "verified.json") == []
    assert fixture.searches == [("곡6", "US"), ("Song6", "US")]
    assert json.loads(capsys.readouterr().out)["dropped"] == 1
