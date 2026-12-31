from __future__ import annotations

import hashlib
import json
from dataclasses import replace
from pathlib import Path

import numpy as np
import numpy.typing as npt
import pytest
from pydantic import JsonValue, TypeAdapter

from setlister.catalog.itunes import song_key
from setlister.catalog.models import CatalogEntry
from setlister.catalog.resolve import ResolvedSong
from setlister.recognition.extend import build_bundle, preview_windows

pytestmark = pytest.mark.unit


@pytest.fixture
def bundle_base(tmp_path: Path) -> Path:
    base = tmp_path / "base"
    base.mkdir()
    catalog = {
        "version": "fixture",
        "metadata": {"preserved": True},
        "entries": [
            {
                "song_id": "seed1",
                "title": "기존1",
                "artist": "가수1",
                "itunes_track_id": 1,
                "duration_seconds": 180.0,
                "origin": "seed",
            },
            {
                "song_id": "it2",
                "title": "기존2",
                "artist": "가수2",
                "itunes_track_id": 2,
                "duration_seconds": 190.0,
                "origin": "stream",
            },
        ],
    }
    (base / "catalog.json").write_text(json.dumps(catalog, ensure_ascii=False), encoding="utf-8")
    raw = np.eye(8, dtype=np.float32)[:4]
    np.savez(
        base / "references.npz",
        raw=raw,
        norms=np.linalg.norm(raw, axis=1),
        ids=["seed1", "seed1", "it2", "it2"],
    )
    for relative in ["model/checkpoint.ckpt", "code/models/dummy.py", "catalog-search-aliases.json"]:
        path = base / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"unchanged fixture\x00\xff")
    (base / "bundle-hashes.json").write_text('{"stale": "hash"}', encoding="utf-8")
    return base


class FakeBundleIO:
    def __init__(self) -> None:
        self.vectors: dict[str, npt.NDArray[np.float32]] = {
            "base1": np.eye(8, dtype=np.float32)[:2],
            "base2": np.eye(8, dtype=np.float32)[2:4],
        }
        self.lengths: dict[str, float] = {}
        self.failures: dict[str, str] = {}
        self.fetched: list[str] = []
        self.windows: list[tuple[str, list[tuple[float, float]]]] = []

    def fetch(self, url: str, destination: Path) -> None:
        self.fetched.append(url)
        if self.failures.get(url) == "fetch":
            raise RuntimeError("fixture fetch failed")
        destination.write_text(url, encoding="utf-8")

    def decode(self, source: Path, destination: Path) -> float:
        url = source.read_text(encoding="utf-8")
        if self.failures.get(url) == "decode":
            raise RuntimeError("fixture decode failed")
        destination.write_text(url, encoding="utf-8")
        return self.lengths.get(url, 30.0)

    def embed(self, path: Path, windows: list[tuple[float, float]]) -> npt.NDArray[np.float32]:
        url = path.read_text(encoding="utf-8")
        self.windows.append((url, windows))
        if self.failures.get(url) == "embed":
            raise RuntimeError("fixture embed failed")
        return self.vectors.get(url, np.ones((len(windows), 8), dtype=np.float32))


def _resolved(track_id: int) -> ResolvedSong:
    return ResolvedSong(
        f"it{track_id}", f"새 곡{track_id}", "새 가수", track_id, 200.0, f"new{track_id}", "artist"
    )


def _catalog(path: Path) -> dict[str, JsonValue]:
    return TypeAdapter(dict[str, JsonValue]).validate_json((path / "catalog.json").read_bytes())


def _entries(path: Path) -> list[dict[str, JsonValue]]:
    return TypeAdapter(list[dict[str, JsonValue]]).validate_python(_catalog(path)["entries"])


def test_build_writes_each_song_origin(bundle_base: Path, tmp_path: Path) -> None:
    io = FakeBundleIO()
    output = tmp_path / "output"
    songs = [
        replace(_resolved(3), origin="chart"),
        _resolved(4),
        replace(_resolved(5), origin="artist"),
    ]
    report = build_bundle(
        bundle_base,
        output,
        songs,
        embed=io.embed,
        fetch=io.fetch,
        decode=io.decode,
        reference_previews={1: "base1"},
    )
    assert report.added == ["it3", "it4", "it5"]
    assert [(entry["song_id"], entry["origin"]) for entry in _entries(output)] == [
        ("seed1", "seed"),
        ("it2", "stream"),
        ("it3", "chart"),
        ("it4", "channel"),
        ("it5", "artist"),
    ]
    assert _entries(output)[:2] == _entries(bundle_base)
    assert songs[1].origin == "channel"


def test_build_skips_the_same_song_by_id_key_or_title_and_artist(bundle_base: Path, tmp_path: Path) -> None:
    catalog = _catalog(bundle_base)
    entries = _entries(bundle_base)
    entries[0].update(title="Drowning", artist="WOODZ")
    entries[1].update(title="땡벌", artist="진성")
    catalog["entries"] = [*entries]
    (bundle_base / "catalog.json").write_text(json.dumps(catalog), encoding="utf-8")
    songs = [
        _resolved(1),
        replace(_resolved(3), title="drowning", artist="WOODZ(조승연)"),
        replace(_resolved(4), title="Drowning (feat. 누군가)", artist="WOODZ 조승연"),
        replace(_resolved(5), us_title="Drowning", us_artist="WOODZ"),
        replace(_resolved(6), us_title="Drowning (feat. 누군가)", us_artist="WOODZ 조승연"),
        replace(_resolved(7), title="땡벌", artist="강진"),
    ]
    io = FakeBundleIO()
    output = tmp_path / "output"
    report = build_bundle(
        bundle_base,
        output,
        songs,
        embed=io.embed,
        fetch=io.fetch,
        decode=io.decode,
        reference_previews={1: "base1"},
    )
    assert report.skipped_existing == ["it1"]
    assert report.skipped_same_song == ["it3", "it4", "it5", "it6"]
    assert report.added == ["it7"]
    assert report.failed == []
    assert io.fetched == ["base1", "new7"]
    assert _entries(output)[:2] == entries


def test_build_keeps_one_copy_of_a_song_from_two_sources(bundle_base: Path, tmp_path: Path) -> None:
    io = FakeBundleIO()
    output = tmp_path / "output"
    report = build_bundle(
        bundle_base,
        output,
        [_resolved(3), replace(_resolved(4), title="새 곡3")],
        embed=io.embed,
        fetch=io.fetch,
        decode=io.decode,
        reference_previews={1: "base1"},
    )
    assert report.added == ["it3"]
    assert report.skipped_same_song == ["it4"]
    assert report.skipped_existing == []
    assert io.fetched == ["base1", "new3"]
    entries = TypeAdapter(list[CatalogEntry]).validate_python(_entries(output))
    keys = [song_key(entry.artist, entry.title) for entry in entries]
    assert len(keys) == len(set(keys))
    with np.load(output / "references.npz", allow_pickle=False) as archive:
        assert archive["ids"].tolist() == ["seed1", "seed1", "it2", "it2", "it3", "it3"]


def test_build_keeps_a_remake_by_another_artist(bundle_base: Path, tmp_path: Path) -> None:
    io = FakeBundleIO()
    output = tmp_path / "output"
    report = build_bundle(
        bundle_base,
        output,
        [replace(_resolved(3), title="기존1", artist="다른이름")],
        embed=io.embed,
        fetch=io.fetch,
        decode=io.decode,
        reference_previews={1: "base1"},
    )
    assert report.added == ["it3"]
    assert report.skipped_same_song == []
    assert _entries(output)[-1]["artist"] == "다른이름"


@pytest.mark.parametrize(
    ("duration", "expected"),
    [
        (0, [(0, 0)]),
        (12, [(0, 12)]),
        (12.5, [(0, 12.5)]),
        (20, [(0, 20)]),
        (29, [(0, 20), (9, 29)]),
        (29.98, [(0, 20), (9.98, 29.98)]),
        (30, [(0, 20), (10, 30)]),
        (40.5, [(0, 20), (10, 30), (20, 40), (20.5, 40.5)]),
    ],
)
def test_preview_windows_match_069(duration: float, expected: list[tuple[float, float]]) -> None:
    assert preview_windows(duration) == expected


def test_adds_new_songs_after_existing_ones(bundle_base: Path, tmp_path: Path) -> None:
    io = FakeBundleIO()
    io.lengths["new4"] = 12.5
    io.vectors["new3"] = np.full((2, 8), 3.0, dtype=np.float32)
    output = tmp_path / "output"
    report = build_bundle(
        bundle_base,
        output,
        [_resolved(3), _resolved(4)],
        embed=io.embed,
        fetch=io.fetch,
        decode=io.decode,
        reference_previews={1: "base1", 2: "base2"},
    )
    assert report.added == ["it3", "it4"]
    assert report.skipped_existing == []
    assert report.failed == []
    assert report.checked == 2
    assert report.min_check_cosine == pytest.approx(1.0)
    assert _catalog(output)["version"] == _catalog(bundle_base)["version"]
    assert _catalog(output)["metadata"] == _catalog(bundle_base)["metadata"]
    assert _entries(output)[:2] == _entries(bundle_base)
    assert _entries(output)[2:] == [
        {
            "song_id": song.song_id,
            "title": song.title,
            "artist": song.artist,
            "itunes_track_id": song.itunes_track_id,
            "duration_seconds": song.duration_seconds,
            "origin": "channel",
        }
        for song in [_resolved(3), _resolved(4)]
    ]
    with np.load(output / "references.npz", allow_pickle=False) as archive:
        raw = archive["raw"]
        np.testing.assert_array_equal(raw[:4], np.eye(8, dtype=np.float32)[:4])
        np.testing.assert_array_equal(raw[4:6], np.full((2, 8), 3, dtype=np.float32))
        np.testing.assert_array_equal(raw[6:], np.ones((1, 8), dtype=np.float32))
        np.testing.assert_array_equal(archive["norms"], np.linalg.norm(raw, axis=1))
        assert raw.dtype == np.float32
        assert archive["ids"].tolist() == ["seed1", "seed1", "it2", "it2", "it3", "it3", "it4"]
    assert io.windows == [
        ("base1", [(0, 20), (10, 30)]),
        ("base2", [(0, 20), (10, 30)]),
        ("new3", [(0, 20), (10, 30)]),
        ("new4", [(0, 12.5)]),
    ]


def test_skips_songs_already_in_the_catalog(bundle_base: Path, tmp_path: Path) -> None:
    io = FakeBundleIO()
    report = build_bundle(
        bundle_base,
        tmp_path / "output",
        [_resolved(1), _resolved(3), _resolved(3)],
        embed=io.embed,
        fetch=io.fetch,
        decode=io.decode,
        reference_previews={2: "base2"},
        check_songs=1,
    )
    assert report.added == ["it3"]
    assert report.skipped_existing == ["it1", "it3"]
    assert io.fetched == ["base2", "new3"]
    assert report.checked == 1


@pytest.mark.parametrize("nested", [False, True])
def test_copies_other_files_and_writes_hashes(bundle_base: Path, tmp_path: Path, nested: bool) -> None:
    io = FakeBundleIO()
    output = (bundle_base if nested else tmp_path) / "output"
    build_bundle(
        bundle_base,
        output,
        [],
        embed=io.embed,
        fetch=io.fetch,
        decode=io.decode,
        reference_previews={1: "base1", 2: "base2"},
        check_songs=1,
    )
    assert io.fetched == ["base1"]
    for relative in ["model/checkpoint.ckpt", "code/models/dummy.py", "catalog-search-aliases.json"]:
        assert (output / relative).read_bytes() == (bundle_base / relative).read_bytes()
    hashes = TypeAdapter(dict[str, str]).validate_json((output / "bundle-hashes.json").read_bytes())
    expected = {
        path.relative_to(output).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest()
        for path in output.rglob("*")
        if path.is_file() and path.name != "bundle-hashes.json"
    }
    assert hashes == expected
    assert list(hashes) == sorted(expected)
    assert set(path.name for path in tmp_path.iterdir()) == ({"base"} if nested else {"base", "output"})
    assert not any(path.name.startswith(".catalog-bundle-") for path in output.parent.iterdir())


@pytest.mark.parametrize("problem", ["cosine", "shape", "no-previews"])
def test_stops_when_the_method_does_not_reproduce(bundle_base: Path, tmp_path: Path, problem: str) -> None:
    io = FakeBundleIO()
    previews = {1: "base1", 2: "base2"}
    message = "reference method does not reproduce"
    if problem == "cosine":
        io.vectors["base1"] *= -1
    elif problem == "shape":
        io.lengths["base1"] = 12.0
        io.vectors["base1"] = np.ones((1, 8), dtype=np.float32)
    else:
        previews = {}
        message = "no reference previews to check"
    with pytest.raises(ValueError, match=message):
        build_bundle(
            bundle_base,
            tmp_path / "output",
            [_resolved(3)],
            embed=io.embed,
            fetch=io.fetch,
            decode=io.decode,
            reference_previews=previews,
        )
    assert not (tmp_path / "output").exists()
    assert set(path.name for path in tmp_path.iterdir()) == {"base"}


@pytest.mark.parametrize("failure", ["fetch", "decode", "embed", "shape", "nonfinite"])
def test_records_failed_songs_and_continues(bundle_base: Path, tmp_path: Path, failure: str) -> None:
    io = FakeBundleIO()
    io.failures["new3"] = failure
    if failure == "shape":
        io.vectors["new3"] = np.ones((1, 4), dtype=np.float32)
    elif failure == "nonfinite":
        io.vectors["new3"] = np.full((2, 8), np.nan, dtype=np.float32)
    report = build_bundle(
        bundle_base,
        tmp_path / "output",
        [_resolved(3), _resolved(4)],
        embed=io.embed,
        fetch=io.fetch,
        decode=io.decode,
        reference_previews={1: "base1"},
    )
    assert report.failed == ["it3"]
    assert report.added == ["it4"]
    assert [entry["song_id"] for entry in _entries(tmp_path / "output")] == ["seed1", "it2", "it4"]


@pytest.mark.parametrize("is_directory", [True, False])
def test_refuses_an_existing_output(bundle_base: Path, tmp_path: Path, is_directory: bool) -> None:
    output = tmp_path / "output"
    if is_directory:
        output.mkdir()
    else:
        output.write_bytes(b"keep")
    io = FakeBundleIO()
    with pytest.raises(FileExistsError):
        build_bundle(
            bundle_base,
            output,
            [],
            embed=io.embed,
            fetch=io.fetch,
            decode=io.decode,
            reference_previews={1: "base1"},
        )
    assert io.fetched == []
