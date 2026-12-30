from __future__ import annotations

import json
import wave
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
from setlister.ingest.channel import ChannelVideo
from setlister.recognition import history
from setlister.recognition.extend import Embed

pytestmark = pytest.mark.unit


def _json(path: Path) -> JsonValue:
    return TypeAdapter(JsonValue).validate_json(path.read_bytes())


def _wav(path: Path, duration: float) -> None:
    with wave.open(str(path), "wb") as stream:
        stream.setnchannels(1)
        stream.setsampwidth(2)
        stream.setframerate(100)
        stream.writeframes(b"\x00\x00" * round(duration * 100))


def _bundle(root: Path, title: str = "노래") -> Path:
    root.mkdir()
    (root / "catalog.json").write_text(
        json.dumps(
            {
                "entries": [
                    {
                        "song_id": "it1",
                        "title": title,
                        "artist": "가수",
                        "itunes_track_id": 1,
                        "duration_seconds": 180,
                        "origin": "seed",
                    },
                ]
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    np.savez(root / "references.npz", raw=np.array([[1, 0], [1, 0]], dtype=np.float32), ids=["it1", "it1"])
    (root / "model").mkdir()
    (root / "model/fixture").write_bytes(b"fixture model")
    return root


@pytest.mark.parametrize("filtering", [True, False])
def test_collect_cli_filters_titles_and_passes_tab(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], filtering: bool
) -> None:
    listing: list[tuple[str, int, str]] = []
    fetched: list[str] = []

    def recent(
        channel: str, limit: int, *, tab: Literal["streams", "videos"] = "streams"
    ) -> list[ChannelVideo]:
        listing.append((channel, limit, tab))
        return [
            ChannelVideo(video_id, title, "unused", None, None)
            for video_id, title in [
                ("sing", "노래 방송"),
                ("talk", "잡담"),
                ("missing", None),
                ("excluded", "노래 합방"),
            ]
        ]

    def run(args: list[str]) -> str:
        video_id = args[-1].split("=")[-1]
        fetched.append(video_id)
        return json.dumps(
            {"title": "영상 제목", "description": "\n".join(f"00:{i:02d} 노래{i}(가수)" for i in range(5))}
        )

    monkeypatch.setattr(history, "recent_streams", recent)
    monkeypatch.setattr(history, "run_yt_dlp", run)
    out = tmp_path / "collected"
    args = ["collect", "--channel", "https://www.youtube.com/@fixture", "--limit", "7", "--out", str(out)]
    if filtering:
        args += ["--tab", "videos", "--title", "노래", "--exclude", "excluded"]
    history.main(args)
    assert listing == [("https://www.youtube.com/@fixture", 7, "videos" if filtering else "streams")]
    assert fetched == (["sing"] if filtering else ["sing", "talk", "missing", "excluded"])
    rows = TypeAdapter(list[CollectedSetlist]).validate_json((out / "setlists.json").read_bytes())
    assert len(rows) == len(fetched)
    assert rows[0].entries[0].raw == "노래0(가수)"
    assert rows[0].source == "description"
    assert "영상 제목" in (out / "setlists.json").read_text(encoding="utf-8")
    assert json.loads(capsys.readouterr().out) == {"setlists": len(fetched)}


@pytest.mark.parametrize(
    "extra",
    [
        [],
        [
            "--channel",
            "https://www.youtube.com/@fixture",
            "--limit",
            "0",
            "--title",
            "일치하지않음",
            "--tab",
            "videos",
        ],
    ],
)
def test_collect_cli_takes_video_ids(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    extra: list[str],
) -> None:
    fetched: list[str] = []

    def recent(
        channel: str, limit: int, *, tab: Literal["streams", "videos"] = "streams"
    ) -> list[ChannelVideo]:
        raise AssertionError("영상 지정 수집은 채널 목록을 읽으면 안 됩니다")

    def run(args: list[str]) -> str:
        fetched.append(args[-1])
        return json.dumps(
            {
                "title": "직접 지정 영상",
                "description": "\n".join(f"00:{i:02d} 노래{i}(가수)" for i in range(5)),
            }
        )

    monkeypatch.setattr(history, "recent_streams", recent)
    monkeypatch.setattr(history, "run_yt_dlp", run)
    out = tmp_path / "collected"
    history.main(["collect", "--video", "a", "--video", "b", "--exclude", "b", "--out", str(out), *extra])
    rows = TypeAdapter(list[CollectedSetlist]).validate_json((out / "setlists.json").read_bytes())
    assert [row.video_id for row in rows] == ["a"]
    assert rows[0].title == "직접 지정 영상"
    assert len(rows[0].entries) == 5
    assert fetched == ["https://www.youtube.com/watch?v=a"]
    assert json.loads(capsys.readouterr().out) == {"setlists": 1}


@pytest.mark.parametrize(
    ("extra", "error"),
    [
        ([], "--channel 또는 --video 중 하나가 필요합니다"),
        (["--channel", "https://www.youtube.com/@fixture"], "--channel일 때 --limit이 필요합니다"),
    ],
)
def test_collect_cli_needs_a_channel_or_videos(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    extra: list[str],
    error: str,
) -> None:
    with pytest.raises(SystemExit, match="2"):
        history.main(["collect", "--out", str(tmp_path), *extra])
    assert error in capsys.readouterr().err
    assert not (tmp_path / "setlists.json").exists()


def test_resolve_cli_counts_raw_once_and_deduplicates_songs(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    calls: list[tuple[str, str]] = []
    clients: list[httpx.Client] = []
    track = ItunesTrack(
        trackId=12,
        trackName="Drama",
        artistName="IU",
        artistId=7,
        trackTimeMillis=185500,
        previewUrl="https://audio.example.test/preview",
    )

    class FakeItunesClient:
        def __init__(self, client: httpx.Client) -> None:
            clients.append(client)

        def search_tracks(self, term: str, country: str = "US") -> list[ItunesTrack]:
            calls.append((term, country))
            return [track] if term in ("IU Drama", "Drama") else []

        def lookup_tracks(self, ids: Sequence[int], country: str = "KR") -> list[ItunesTrack]:
            assert list(ids) == [12] and country == "KR"
            return [track]

    raw = "\n".join(
        [
            "00:01 Drama(IU) - 부른 사람",
            "00:02 Drama(IU) - 부른 사람",
            "00:03 Drama - 부른 사람",
            "00:04 미확인 B",
            "00:05 미확인 A",
            "00:06 미확인 A",
        ]
    )
    source = tmp_path / "setlists.json"
    source.write_text(
        json.dumps(
            [asdict(CollectedSetlist("video", None, "comment", parse_setlist(raw)))], ensure_ascii=False
        ),
        encoding="utf-8",
    )
    monkeypatch.setattr(history, "ItunesClient", FakeItunesClient)
    out = tmp_path / "resolved"
    history.main(["resolve", "--setlists", str(source), "--out", str(out)])
    assert _json(out / "resolved.json") == [
        {
            "song_id": "it12",
            "title": "Drama",
            "artist": "IU",
            "itunes_track_id": 12,
            "duration_seconds": 185.5,
            "preview_url": "https://audio.example.test/preview",
            "match": "title",
            "us_title": "Drama",
            "us_artist": "IU",
            "origin": "channel",
            "count": 3,
        }
    ]
    assert _json(out / "unresolved.json") == [
        {"raw": "미확인 A", "count": 2},
        {"raw": "미확인 B", "count": 1},
    ]
    assert calls.count(("부른 사람 IU", "US")) == 2
    assert calls.count(("미확인 A", "US")) == 1
    assert len(clients) == 1 and clients[0].is_closed
    assert json.loads(capsys.readouterr().out) == {
        "artist": 0,
        "title": 2,
        "not_song": 0,
        "resolved": 1,
        "unresolved": 2,
    }


def test_resolve_counts_not_song_lines_and_writes_store_names(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    calls: list[str] = []
    us = [
        ItunesTrack(
            trackId=track_id,
            trackName=title,
            artistName=artist,
            artistId=7,
            trackTimeMillis=180000,
            previewUrl=f"https://audio.example.test/{track_id}",
        )
        for track_id, title, artist in [
            (12, "On the Street", "Lee Moon Sae"),
            (13, "Only Song", "Other Artist"),
        ]
    ]
    korean = [
        ItunesTrack(trackId=track_id, trackName=title, artistName=artist, artistId=7)
        for track_id, title, artist in [(12, "거리에서", "이문세"), (13, "노래만", "다른이름")]
    ]

    class FakeItunesClient:
        def __init__(self, client: httpx.Client) -> None:
            pass

        def search_tracks(self, term: str, country: str = "US") -> list[ItunesTrack]:
            assert country == "US"
            calls.append(term)
            return {"이문세 거리에서": [us[0]], "노래만": [us[1]]}.get(term, [])

        def lookup_tracks(self, ids: Sequence[int], country: str = "KR") -> list[ItunesTrack]:
            assert country == "KR"
            return [track for track in korean if track.trackId in ids]

    raw = "00:01 드래곤볼z OP - 뇨롱이\n00:02 거리에서(이문세)\n00:03 노래만\n00:04 미확인"
    source = tmp_path / "setlists.json"
    source.write_text(
        json.dumps(
            [asdict(CollectedSetlist("video", None, "comment", parse_setlist(raw)))], ensure_ascii=False
        ),
        encoding="utf-8",
    )
    monkeypatch.setattr(history, "ItunesClient", FakeItunesClient)
    out = tmp_path / "resolved"
    history.main(["resolve", "--setlists", str(source), "--out", str(out)])
    assert json.loads(capsys.readouterr().out) == {
        "artist": 1,
        "title": 1,
        "not_song": 1,
        "unresolved": 1,
        "resolved": 2,
    }
    assert _json(out / "resolved.json") == [
        {
            "song_id": "it12",
            "title": "거리에서",
            "artist": "이문세",
            "itunes_track_id": 12,
            "duration_seconds": 180.0,
            "preview_url": "https://audio.example.test/12",
            "match": "artist",
            "us_title": "On the Street",
            "us_artist": "Lee Moon Sae",
            "origin": "channel",
            "count": 1,
        },
        {
            "song_id": "it13",
            "title": "노래만",
            "artist": "다른이름",
            "itunes_track_id": 13,
            "duration_seconds": 180.0,
            "preview_url": "https://audio.example.test/13",
            "match": "title",
            "us_title": "Only Song",
            "us_artist": "Other Artist",
            "origin": "channel",
            "count": 1,
        },
    ]
    assert _json(out / "unresolved.json") == [{"raw": "미확인", "count": 1}]
    assert calls == ["이문세 거리에서", "거리에서", "노래만", "미확인"]


@pytest.mark.parametrize("second_raw", ["못 찾음", "애니 OP"])
@pytest.mark.parametrize("repeated", [False, True])
def test_resolve_writes_lines_with_next_seconds(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, second_raw: str, repeated: bool
) -> None:
    calls: list[str] = []
    track = ItunesTrack(
        trackId=12,
        trackName="노래",
        artistName="가수",
        artistId=7,
        trackTimeMillis=180000,
        previewUrl="https://audio.example.test/12",
    )

    class FakeItunesClient:
        def __init__(self, client: httpx.Client) -> None:
            pass

        def search_tracks(self, term: str, country: str = "US") -> list[ItunesTrack]:
            calls.append(term)
            return [track] if term == "가수 노래" else []

        def lookup_tracks(self, ids: Sequence[int], country: str = "KR") -> list[ItunesTrack]:
            return [track]

    video_ids = ["video-b", "video-a"] if repeated else ["video-b"]
    entries = parse_setlist(f"00:10 노래(가수)\n00:20 {second_raw}")
    source = tmp_path / "setlists.json"
    source.write_text(
        json.dumps([asdict(CollectedSetlist(video, None, "comment", entries)) for video in video_ids]),
        encoding="utf-8",
    )
    monkeypatch.setattr(history, "ItunesClient", FakeItunesClient)
    out = tmp_path / "resolved"
    history.main(["resolve", "--setlists", str(source), "--out", str(out)])
    expected: list[dict[str, JsonValue]] = []
    for video in video_ids:
        expected.extend(
            [
                {
                    "video_id": video,
                    "seconds": 10,
                    "next_seconds": 20,
                    "raw": "노래(가수)",
                    "song_id": "it12",
                    "match": "artist",
                },
                {
                    "video_id": video,
                    "seconds": 20,
                    "next_seconds": None,
                    "raw": second_raw,
                    "song_id": None,
                    "match": None,
                },
            ]
        )
    assert _json(out / "lines.json") == expected
    assert calls == ["가수 노래", "노래"] + ([] if second_raw == "애니 OP" else [second_raw])


@pytest.mark.parametrize("reverse_majority", [False, True])
def test_resolve_cli_decides_title_side_per_setlist(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    reverse_majority: bool,
) -> None:
    calls: list[str] = []
    tracks = [
        ItunesTrack(
            trackId=i,
            trackName=title,
            artistName=artist,
            artistId=i,
            trackTimeMillis=180000,
            previewUrl=f"fixture-{i}",
        )
        for i, title, artist in [
            (1, "제목하나", "가수하나"),
            (2, "제목둘", "가수둘"),
            (3, "실패제목", "다른가수"),
            (4, "제목왼쪽", "다른가수"),
            (5, "실패가수", "엉뚱한가수"),
        ]
    ]

    class FakeItunesClient:
        def __init__(self, client: httpx.Client) -> None:
            pass

        def search_tracks(self, term: str, country: str = "US") -> list[ItunesTrack]:
            assert country == "US"
            calls.append(term)
            return [track for track in tracks if term == track.trackName]

        def lookup_tracks(self, ids: Sequence[int], country: str = "KR") -> list[ItunesTrack]:
            assert country == "KR"
            return []

    confirmed = (
        "00:01 제목하나 - 가수하나\n00:02 제목둘 - 가수둘"
        if reverse_majority
        else "00:01 가수하나 - 제목하나\n00:02 가수둘 - 제목둘"
    )
    failed = "실패제목 - 실패가수" if reverse_majority else "실패가수 - 실패제목"
    source = tmp_path / "setlists.json"
    source.write_text(
        json.dumps(
            [
                asdict(
                    CollectedSetlist(
                        "a", None, "comment", parse_setlist(f"{confirmed}\n00:03 {failed}\n00:04 애니 OP")
                    )
                ),
                asdict(
                    CollectedSetlist(
                        "b", None, "comment", parse_setlist(f"00:01 제목왼쪽 - 부른사람\n00:02 {failed}")
                    )
                ),
            ],
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    monkeypatch.setattr(history, "ItunesClient", FakeItunesClient)
    out = tmp_path / "resolved"
    history.main(["resolve", "--setlists", str(source), "--out", str(out)])
    rows = TypeAdapter(list[dict[str, JsonValue]]).validate_python(_json(out / "resolved.json"))
    assert [(row["song_id"], row["match"], row["count"]) for row in rows] == [
        ("it1", "artist", 1),
        ("it2", "artist", 1),
        ("it3", "title", 2),
        ("it4", "title", 1),
    ]
    assert _json(out / "unresolved.json") == []
    assert json.loads(capsys.readouterr().out) == {
        "artist": 2,
        "title": 2,
        "not_song": 1,
        "unresolved": 0,
        "resolved": 4,
    }
    assert all("애니 OP" not in term for term in calls)
    assert calls.count("실패제목") == 3
    assert calls.count("실패가수") == 2


def test_build_cli_writes_bundle_and_prints_report(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    base = _bundle(tmp_path / "base")
    resolved = tmp_path / "resolved.json"
    resolved.write_text(
        json.dumps(
            [
                {
                    **asdict(
                        ResolvedSong(
                            "it2", "新曲", "가수", 2, 200, "https://preview.example.test/new", "title"
                        )
                    ),
                    "count": 4,
                }
            ],
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    previews = tmp_path / "previews.json"
    previews.write_text('{"1": "https://preview.example.test/old"}', encoding="utf-8")
    fetched: list[str] = []
    decoded: dict[Path, str] = {}
    loaded: list[Path] = []
    windows_seen: list[list[tuple[float, float]]] = []
    real_client = httpx.Client

    def handler(request: httpx.Request) -> httpx.Response:
        fetched.append(str(request.url))
        return httpx.Response(200, content=request.url.path.lstrip("/").encode())

    def client_factory(*, headers: dict[str, str], timeout: float, follow_redirects: bool) -> httpx.Client:
        return real_client(
            transport=httpx.MockTransport(handler),
            headers=headers,
            timeout=timeout,
            follow_redirects=follow_redirects,
        )

    def ffmpeg(command: list[str]) -> None:
        assert command[:6] == ["ffmpeg", "-nostdin", "-v", "error", "-y", "-i"]
        assert command[7:-1] == ["-vn", "-ac", "1", "-ar", "22050"]
        destination = Path(command[-1])
        decoded[destination] = Path(command[6]).read_text(encoding="utf-8")
        _wav(destination, 30)

    def embed(path: Path, windows: list[tuple[float, float]]) -> npt.NDArray[np.float32]:
        windows_seen.append(windows)
        return np.tile(
            np.array([[1, 0] if decoded[path] == "old" else [0, 1]], dtype=np.float32), (len(windows), 1)
        )

    def load(bundle: Path) -> Embed:
        loaded.append(bundle)
        return embed

    monkeypatch.setattr(history.httpx, "Client", client_factory)
    monkeypatch.setattr(history, "run_ffmpeg", ffmpeg)
    monkeypatch.setattr(history, "load_embed", load)
    output = tmp_path / "extended"
    history.main(
        [
            "build",
            "--base",
            str(base),
            "--resolved",
            str(resolved),
            "--output",
            str(output),
            "--check-previews",
            str(previews),
        ]
    )
    report = json.loads(capsys.readouterr().out)
    assert report == {
        "added": ["it2"],
        "skipped_existing": [],
        "failed": [],
        "checked": 1,
        "min_check_cosine": 1.0,
        "skipped_same_song": [],
    }
    assert loaded == [base]
    assert fetched == ["https://preview.example.test/old", "https://preview.example.test/new"]
    assert windows_seen == [[(0, 20), (10, 30)]] * 2
    assert (output / "bundle-hashes.json").is_file()
    assert "新曲" in (output / "catalog.json").read_text(encoding="utf-8")
    with np.load(output / "references.npz", allow_pickle=False) as archive:
        assert archive["ids"].tolist() == ["it1", "it1", "it2", "it2"]


def test_build_cli_merges_resolved_files_in_order(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    base = _bundle(tmp_path / "base")
    first = ResolvedSong(
        "it2",
        "먼저 고른 곡",
        "가수",
        2,
        200.0,
        "https://preview.example.test/first",
        "artist",
        origin="chart",
    )
    later = ResolvedSong(
        "it4",
        "나중 파일의 새 곡",
        "다른 가수",
        4,
        190.0,
        "https://preview.example.test/later",
        "artist",
        origin="artist",
    )
    first_path, second_path = tmp_path / "z-first.json", tmp_path / "a-second.json"
    first_path.write_text(json.dumps([{**asdict(first), "count": 3}]), encoding="utf-8")
    second_path.write_text(
        json.dumps(
            [
                {
                    **asdict(first),
                    "title": "뒤 파일의 같은 번호",
                    "origin": "artist",
                    "preview_url": "https://preview.example.test/duplicate",
                    "count": 5,
                },
                {
                    **asdict(first),
                    "song_id": "it3",
                    "itunes_track_id": 3,
                    "preview_url": "https://preview.example.test/same-song",
                    "count": 8,
                },
                {**asdict(later), "count": 2},
            ]
        ),
        encoding="utf-8",
    )
    previews = tmp_path / "previews.json"
    previews.write_text('{"1":"https://preview.example.test/base"}', encoding="utf-8")
    fetched: list[str] = []

    def fetch(client: httpx.Client, url: str, destination: Path) -> None:
        fetched.append(url)
        destination.write_bytes(b"fixture")

    def decode(source: Path, destination: Path) -> float:
        destination.write_bytes(source.read_bytes())
        return 30.0

    def embed(path: Path, windows: list[tuple[float, float]]) -> npt.NDArray[np.float32]:
        assert path.is_file()
        return np.tile(np.array([[1, 0]], dtype=np.float32), (len(windows), 1))

    def load(bundle: Path) -> Embed:
        assert bundle == base
        return embed

    monkeypatch.setattr(history, "_download", fetch)
    monkeypatch.setattr(history, "_decode", decode)
    monkeypatch.setattr(history, "load_embed", load)
    output = tmp_path / "merged"
    history.main(
        [
            "build",
            "--base",
            str(base),
            "--resolved",
            str(first_path),
            "--resolved",
            str(second_path),
            "--output",
            str(output),
            "--check-previews",
            str(previews),
        ]
    )
    assert json.loads(capsys.readouterr().out) == {
        "added": ["it2", "it4"],
        "skipped_existing": ["it2"],
        "failed": [],
        "checked": 1,
        "min_check_cosine": 1.0,
        "skipped_same_song": ["it3"],
    }
    catalog = TypeAdapter(dict[str, JsonValue]).validate_python(_json(output / "catalog.json"))
    entries = TypeAdapter(list[dict[str, JsonValue]]).validate_python(catalog["entries"])
    assert [(entry["song_id"], entry["title"], entry["origin"]) for entry in entries] == [
        ("it1", "노래", "seed"),
        ("it2", first.title, "chart"),
        ("it4", later.title, "artist"),
    ]
    assert all("count" not in entry for entry in entries)
    assert fetched == ["https://preview.example.test/base", first.preview_url, later.preview_url]


def test_evaluate_cli_writes_scores_and_prints_tables(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    base = _bundle(tmp_path / "base")
    other = _bundle(tmp_path / "other", "목록 밖")
    tracks = tmp_path / "tracks.json"
    tracks.write_text('[{"track_id": 1, "start": 0}, {"track_id": 2, "start": 30}]', encoding="utf-8")
    truth = tmp_path / "truth.txt"
    truth.write_text("00:00 노래(가수)\n", encoding="utf-8")
    loaded: list[Path] = []
    embeddings: list[list[tuple[float, float]]] = []
    commands: list[list[str]] = []

    def ffmpeg(command: list[str]) -> None:
        commands.append(command)
        _wav(Path(command[-1]), 20)

    def embed(path: Path, windows: list[tuple[float, float]]) -> npt.NDArray[np.float32]:
        assert path.is_file()
        embeddings.append(windows)
        return np.array([[1, 0]], dtype=np.float32)

    def load(bundle: Path) -> Embed:
        loaded.append(bundle)
        return embed

    monkeypatch.setattr(history, "run_ffmpeg", ffmpeg)
    monkeypatch.setattr(history, "load_embed", load)
    output = tmp_path / "results/scores.json"
    history.main(
        [
            "evaluate",
            "--audio",
            str(tmp_path / "audio"),
            "--tracks",
            str(tracks),
            "--truth",
            str(truth),
            "--bundle",
            f"base={base}",
            f"other={other}",
            "--out",
            str(output),
        ]
    )
    scores = _json(output)
    assert isinstance(scores, dict)
    base_score, other_score = scores["base"], scores["other"]
    assert isinstance(base_score, dict) and isinstance(other_score, dict)
    assert base_score["artist_confirmed"] == 1
    assert other_score["artist_confirmed"] == 0
    assert "title_only" not in base_score and "title_only" not in other_score
    assert base_score["top1"] == 1
    assert base_score["wrong_max"] is None
    assert other_score["wrong_max"] == 1.0
    assert loaded == [base]
    assert embeddings == [[(0, 20)]] * 2
    assert len(commands) == 2
    assert commands[0][:-1] == [
        "ffmpeg",
        "-nostdin",
        "-v",
        "error",
        "-ss",
        "0.0",
        "-t",
        "20",
        "-i",
        str(tmp_path / "audio"),
        "-vn",
        "-ac",
        "1",
        "-ar",
        "22050",
    ]
    text = capsys.readouterr().out
    assert "bundle\tsongs\tin_catalog\tartist_confirmed\ttop1\ttop3\tno_track\twrong_max" in text
    assert "base\t1\t1\t1\t1\t1\t0\t-" in text
    assert "other\t1\t0\t0\t0\t0\t0\t1.0000" in text
    assert "bundle\tthreshold\taccepted_correct\taccepted_wrong" in text


@pytest.mark.parametrize("duration", [19.49, 19.5, 20.0, 20.05, 20.06])
def test_query_window_length_rule(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, duration: float) -> None:
    calls: list[Path] = []

    def ffmpeg(command: list[str]) -> None:
        _wav(Path(command[-1]), duration)

    def embed(path: Path, windows: list[tuple[float, float]]) -> npt.NDArray[np.float32]:
        calls.append(path)
        assert windows == [(0, 20)]
        return np.array([[1, 0]], dtype=np.float32)

    monkeypatch.setattr(history, "run_ffmpeg", ffmpeg)
    from setlister.recognition.history_eval import TrackWindow

    queries = history.query_windows(tmp_path / "audio", [TrackWindow(1, 10)], embed)
    assert list(queries) == ([1] if 19.5 <= duration <= 20.05 else [])
    assert len(calls) == len(queries)
    assert all(not path.exists() for path in calls)


def test_adapters_delegate_to_existing_clews(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    from setlister.recognition import clews

    loaded: list[Path] = []
    commands: list[list[str]] = []

    def embed(path: Path, windows: list[tuple[float, float]]) -> npt.NDArray[np.float32]:
        return np.ones((len(windows), 2), dtype=np.float32)

    def load(path: Path) -> Embed:
        loaded.append(path)
        return embed

    monkeypatch.setattr(clews, "load_embed", load)
    monkeypatch.setattr(clews, "run_ffmpeg", commands.append)
    assert history.load_embed(tmp_path) is embed
    history.run_ffmpeg(["ffmpeg", "fixture"])
    assert loaded == [tmp_path]
    assert commands == [["ffmpeg", "fixture"]]


@pytest.mark.parametrize("bundle", ["missing-equals", "=path", "name="])
def test_cli_rejects_malformed_bundle_arguments(bundle: str) -> None:
    with pytest.raises(SystemExit, match="2"):
        history.main(
            [
                "evaluate",
                "--audio",
                "audio",
                "--tracks",
                "tracks",
                "--truth",
                "truth",
                "--out",
                "out",
                "--bundle",
                bundle,
            ]
        )
