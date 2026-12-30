from __future__ import annotations

import json
from collections.abc import Sequence
from dataclasses import asdict
from pathlib import Path
from typing import Literal

import httpx
import pytest
from pydantic import TypeAdapter

from setlister.catalog.itunes import USER_AGENT
from setlister.catalog.models import ItunesTrack
from setlister.catalog.resolve import ResolvedSong
from setlister.recognition import history

pytestmark = pytest.mark.unit


def _track(
    track_id: int,
    artist_id: int,
    *,
    title: str | None = None,
    artist: str | None = None,
    preview: str | None = "fixture",
    duration: int = 180500,
) -> ItunesTrack:
    return ItunesTrack(
        trackId=track_id,
        trackName=f"한국 곡{track_id}" if title is None else title,
        artistName=f"한국 가수{artist_id}" if artist is None else artist,
        artistId=artist_id,
        trackTimeMillis=duration,
        previewUrl=preview,
    )


def _input(path: Path, rows: list[tuple[int, Literal["artist", "title", "audio"]]]) -> Path:
    songs = [ResolvedSong(f"it{i}", "곡", "가수", i, 180.0, "fixture", match) for i, match in rows]
    path.write_text(json.dumps([{**asdict(song), "count": 2} for song in songs]), encoding="utf-8")
    return path


class ArtistFixture:
    def __init__(self, monkeypatch: pytest.MonkeyPatch) -> None:
        self.confirmed: list[ItunesTrack] = []
        self.us: list[ItunesTrack] = []
        self.tracks: dict[int, list[ItunesTrack]] = {}
        self.lookups: list[tuple[list[int], str]] = []
        self.artists: list[int] = []
        self.clients: list[httpx.Client] = []
        fixture = self

        class FakeItunesClient:
            def __init__(self, http: httpx.Client) -> None:
                assert http.headers["User-Agent"] == USER_AGENT
                fixture.clients.append(http)

            def lookup_tracks(self, ids: Sequence[int], country: str = "KR") -> list[ItunesTrack]:
                fixture.lookups.append((list(ids), country))
                return fixture.confirmed if len(fixture.lookups) == 1 else fixture.us

            def artist_tracks(self, artist_id: int) -> list[ItunesTrack]:
                fixture.artists.append(artist_id)
                return fixture.tracks[artist_id]

        monkeypatch.setattr(history, "ItunesClient", FakeItunesClient)


def _read(out: Path) -> list[ResolvedSong]:
    return TypeAdapter(list[ResolvedSong]).validate_json((out / "resolved.json").read_bytes())


def test_artists_cli_takes_confirmed_artists_only(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    fixture = ArtistFixture(monkeypatch)
    first = _input(tmp_path / "first.json", [(1, "artist"), (2, "title"), (3, "artist")])
    second = _input(tmp_path / "second.json", [(4, "artist"), (5, "audio")])
    fixture.confirmed = [_track(1, 20), _track(3, 10), _track(4, 20)]
    fixture.tracks = {
        20: [
            _track(200, 99),
            _track(201, 20, preview=None),
            _track(202, 20, title="곡 Remix"),
            _track(203, 20, duration=1000),
            _track(204, 20),
        ],
        10: [_track(104, 10)],
    }
    fixture.us = [
        _track(204, 20, title="American Song", artist="American Artist"),
        _track(104, 10, title="Another Song", artist="Another Artist"),
    ]
    out = tmp_path / "artists"
    history.main(["artists", "--resolved", str(first), "--resolved", str(second), "--out", str(out)])
    assert _read(out) == [
        ResolvedSong(
            "it204",
            "한국 곡204",
            "한국 가수20",
            204,
            180.5,
            "fixture",
            "artist",
            "American Song",
            "American Artist",
            origin="artist",
        ),
        ResolvedSong(
            "it104",
            "한국 곡104",
            "한국 가수10",
            104,
            180.5,
            "fixture",
            "artist",
            "Another Song",
            "Another Artist",
            origin="artist",
        ),
    ]
    assert fixture.lookups == [([1, 3, 4], "US"), ([204, 104], "US")]
    assert fixture.artists == [20, 10]
    assert len(fixture.clients) == 1 and fixture.clients[0].is_closed
    assert json.loads(capsys.readouterr().out) == {"artists": 2, "songs": 2}


@pytest.mark.parametrize("per_artist", [None, 3])
def test_artists_cli_caps_each_artist(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    per_artist: int | None,
) -> None:
    fixture = ArtistFixture(monkeypatch)
    source = _input(tmp_path / "source.json", [(1, "artist")])
    fixture.confirmed = [_track(1, 7)]
    fixture.tracks = {7: [_track(i, 7) for i in range(100, 130)]}
    out = tmp_path / "artists"
    args = ["artists", "--resolved", str(source), "--out", str(out)]
    if per_artist is not None:
        args += ["--per-artist", str(per_artist)]
    history.main(args)
    expected_count = 25 if per_artist is None else per_artist
    assert [song.itunes_track_id for song in _read(out)] == list(range(100, 100 + expected_count))
    assert fixture.lookups[-1] == (list(range(100, 100 + expected_count)), "US")
    assert fixture.artists == [7]
    assert json.loads(capsys.readouterr().out) == {"artists": 1, "songs": expected_count}


@pytest.mark.parametrize("us", [[], [_track(20, 7, title="", artist="")]])
def test_artists_cli_falls_back_to_korean_names(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    us: list[ItunesTrack],
) -> None:
    fixture = ArtistFixture(monkeypatch)
    source = _input(tmp_path / "source.json", [(1, "artist")])
    fixture.confirmed = [_track(1, 7)]
    fixture.tracks = {7: [_track(20, 7)]}
    fixture.us = us
    out = tmp_path / "artists"
    history.main(["artists", "--resolved", str(source), "--out", str(out)])
    assert _read(out) == [
        ResolvedSong(
            "it20",
            "한국 곡20",
            "한국 가수7",
            20,
            180.5,
            "fixture",
            "artist",
            "한국 곡20",
            "한국 가수7",
            origin="artist",
        )
    ]
    assert json.loads(capsys.readouterr().out) == {"artists": 1, "songs": 1}


def test_artists_cli_without_confirmed_artists_writes_empty_list(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    fixture = ArtistFixture(monkeypatch)
    source = _input(tmp_path / "source.json", [(1, "title"), (2, "audio")])
    out = tmp_path / "artists"
    history.main(["artists", "--resolved", str(source), "--out", str(out)])
    assert _read(out) == []
    assert fixture.artists == []
    assert fixture.lookups == [([], "US"), ([], "US")]
    assert json.loads(capsys.readouterr().out) == {"artists": 0, "songs": 0}
