import json
import shutil
import subprocess
from pathlib import Path
from types import SimpleNamespace

import httpx
import numpy as np
import pytest

from setlister.catalog.models import CatalogEntry, CatalogOrigin, ItunesTrack, Performance
from setlister.catalog.seed_catalog import write_catalog
from setlister.features.base import FeatureExtractor
from setlister.index.vector_store import VectorStore
from setlister.pipeline import build_catalog_index as module
from setlister.pipeline.build_catalog_index import build_catalog_index, decode_to_wav, main

pytestmark = pytest.mark.unit


def _entry(song_id: str) -> CatalogEntry:
    return CatalogEntry(
        song_id=song_id,
        title=f"Title {song_id}",
        artist="Artist",
        itunes_track_id=int(song_id[2:]),
        duration_seconds=200.0,
        origin=CatalogOrigin.CHART,
    )


class FakeExtractor(FeatureExtractor):
    """Embeds the decoded file: its first byte is the vector's first value. Fails for the song named `bad`."""

    model = "fake@1"

    def __init__(self, bad: str | None = None) -> None:
        self.bad = bad
        self.seen: list[str] = []

    def extract(self, performance: Performance):
        assert performance.is_original
        assert performance.performance_id == performance.song_id
        if performance.song_id == self.bad:
            raise RuntimeError("cannot embed")
        self.seen.append(performance.song_id)
        wav = Path(performance.source_path or "").read_bytes()
        return np.array([wav[0], 1.0, 0.0], dtype=np.float32)


def _fetch(url: str, target: Path) -> None:
    if url.endswith("/broken.m4a"):
        raise RuntimeError("HTTP 404")
    target.write_bytes(bytes([int(url.rsplit("/", 1)[1].split(".")[0])]))  # "https://x/7.m4a" -> byte 7


def _decode(source: Path, target: Path) -> None:
    target.write_bytes(source.read_bytes())


def test_build_catalog_index_embeds_each_preview_and_leaves_no_audio(tmp_path):
    entries = [_entry(f"it{n}") for n in (1, 2, 3, 4, 5)]
    previews = {
        "it1": "https://x/1.m4a",
        "it2": "https://x/2.m4a",
        "it3": "https://x/broken.m4a",  # the download fails
        "it4": "https://x/4.m4a",  # the extractor fails
        # it5 has no preview URL at all
    }
    work = tmp_path / "work"
    out = tmp_path / "index"

    meta = build_catalog_index(
        entries, previews, FakeExtractor(bad="it4"), out, fetch=_fetch, decode=_decode, work_dir=work
    )

    assert meta.model == "fake@1"
    assert (meta.dim, meta.count, meta.missing) == (3, 2, ["it3", "it4", "it5"])
    store = VectorStore.load(out)
    assert len(store) == 2
    assert [song for song, _ in store.search(np.array([2.0, 1.0, 0.0]), k=2)] == ["it2", "it1"]
    assert json.loads(out.with_suffix(".meta.json").read_text()) == meta.model_dump()
    assert meta.builtAt.endswith("+00:00")
    assert list(work.rglob("*")) == []  # no preview, no wav: only vectors were kept


def test_decode_to_wav_calls_ffmpeg_and_reports_failures(monkeypatch, tmp_path):
    calls = []
    outcome = SimpleNamespace(returncode=0, stderr="")

    def fake_run(command, **options):
        calls.append((command, options))
        return outcome

    monkeypatch.setattr(subprocess, "run", fake_run)

    decode_to_wav(tmp_path / "in.m4a", tmp_path / "out.wav")

    command, options = calls[0]
    assert command == [
        "ffmpeg", "-y", "-v", "error", "-i", str(tmp_path / "in.m4a"),
        "-ac", "1", "-ar", "22050", str(tmp_path / "out.wav"),
    ]  # fmt: skip
    assert options == {"capture_output": True, "text": True, "check": False}

    outcome.returncode, outcome.stderr = 1, "Invalid data found"
    with pytest.raises(RuntimeError, match="Invalid data found"):
        decode_to_wav(tmp_path / "in.m4a", tmp_path / "out.wav")


def test_build_catalog_index_without_any_embedding_writes_only_the_meta(tmp_path):
    out = tmp_path / "index"

    meta = build_catalog_index([_entry("it1")], {}, FakeExtractor(), out, fetch=_fetch, decode=_decode)

    assert (meta.dim, meta.count, meta.missing) == (0, 0, ["it1"])
    assert sorted(path.name for path in tmp_path.iterdir()) == ["index.meta.json"]


class ModelB(FakeExtractor):
    model = "other@2"


def test_build_catalog_index_resumes_for_the_same_model_and_restarts_for_another(tmp_path):
    out = tmp_path / "index"
    fetched: list[str] = []

    def spy_fetch(url: str, target: Path) -> None:
        fetched.append(url)
        _fetch(url, target)

    def previews_of(*ids: int) -> dict[str, str]:
        return {f"it{n}": f"https://x/{n}.m4a" for n in ids}

    build_catalog_index(
        [_entry(f"it{n}") for n in (1, 2, 3)],
        previews_of(1, 2, 3),
        FakeExtractor(),
        out,
        fetch=_fetch,
        decode=_decode,
    )

    more = [_entry(f"it{n}") for n in (1, 2, 3, 4, 5)]
    resumed = build_catalog_index(
        more, previews_of(1, 2, 3, 4, 5), FakeExtractor(), out, fetch=spy_fetch, decode=_decode
    )

    assert fetched == [
        "https://x/4.m4a",
        "https://x/5.m4a",
    ]  # the songs already in the index are not downloaded
    assert (resumed.model, resumed.dim, resumed.count, resumed.missing) == ("fake@1", 3, 5, [])
    assert sorted(VectorStore.load(out).ids) == ["it1", "it2", "it3", "it4", "it5"]

    fetched.clear()
    restarted = build_catalog_index(
        more, previews_of(1, 2, 3, 4, 5), ModelB(), out, fetch=spy_fetch, decode=_decode
    )

    assert len(fetched) == 5  # another model's vectors are not comparable: everything is rebuilt
    assert (restarted.model, restarted.count) == ("other@2", 5)
    assert json.loads(out.with_suffix(".meta.json").read_text())["model"] == "other@2"


def test_build_catalog_index_saves_as_it_goes_so_an_interrupted_build_resumes(tmp_path, monkeypatch):
    monkeypatch.setattr(module, "SAVE_EVERY", 2)
    out = tmp_path / "index"
    entries = [_entry(f"it{n}") for n in (1, 2, 3, 4)]
    previews = {f"it{n}": f"https://x/{n}.m4a" for n in (1, 2, 3, 4)}

    def interrupted(url: str, target: Path) -> None:
        if url.endswith("/3.m4a"):
            raise KeyboardInterrupt  # not an Exception: it ends the build, as Ctrl-C would
        _fetch(url, target)

    with pytest.raises(KeyboardInterrupt):
        build_catalog_index(entries, previews, FakeExtractor(), out, fetch=interrupted, decode=_decode)

    assert VectorStore.load(out).ids == ["it1", "it2"]  # saved after the second song
    fetched: list[str] = []
    resumed = build_catalog_index(
        entries,
        previews,
        FakeExtractor(),
        out,
        fetch=lambda url, target: (fetched.append(url), _fetch(url, target)),
        decode=_decode,
    )

    assert fetched == ["https://x/3.m4a", "https://x/4.m4a"]
    assert resumed.count == 4


class FakeClient:
    """The KR store knows `kr` tracks, the US store `us` ones; every lookup is recorded as (ids, country)."""

    def __init__(self, kr, us):
        self.stores = {"KR": {t.trackId: t for t in kr}, "US": {t.trackId: t for t in us}}
        self.looked_up = []

    def lookup_tracks(self, ids, country="KR"):
        self.looked_up.append((list(ids), country))
        return [self.stores[country][i] for i in ids if i in self.stores[country]]


def _fake_ffmpeg_and_extractor(monkeypatch):
    """`ffmpeg -i in out` copies in to out; the index is built with FakeExtractor instead of chroma."""

    def fake_run(command, **options):
        shutil.copy(command[command.index("-i") + 1], command[-1])
        return SimpleNamespace(returncode=0, stderr="")

    monkeypatch.setattr(subprocess, "run", fake_run)
    monkeypatch.setattr(module, "ChromaFeatureExtractor", FakeExtractor)


def _track(track_id, preview):
    return ItunesTrack(trackId=track_id, trackName="T", artistName="X", artistId=1, previewUrl=preview)


def _http():
    return httpx.Client(
        transport=httpx.MockTransport(lambda request: httpx.Response(200, content=b"\x01" * 10))
    )


def test_main_looks_up_previews_downloads_them_and_builds_the_index(tmp_path, monkeypatch):
    catalog = tmp_path / "catalog.csv"
    write_catalog(catalog, [_entry("it1"), _entry("s001"), _entry("it3"), _entry("it4"), _entry("it5")])
    # the itunes ids are 1, 1, 3, 4 and 5: s001 and it1 share track 1
    client = FakeClient(
        kr=[_track(1, "https://cdn.example/1.m4a"), _track(5, None)],  # 5: no preview any more
        us=[_track(3, "https://cdn.example/3.m4a")],  # a song the search found in the US store; 4 is nowhere
    )
    _fake_ffmpeg_and_extractor(monkeypatch)

    main(["--catalog", str(catalog), "--out", str(tmp_path / "index")], client=client, http=_http())

    assert client.looked_up == [
        ([1, 3, 4, 5], "KR"),
        ([3, 4, 5], "US"),
    ]  # what KR lacks is asked of the US store
    meta = json.loads((tmp_path / "index.meta.json").read_text())
    assert (meta["model"], meta["count"], meta["missing"]) == ("fake@1", 3, ["it4", "it5"])
    assert VectorStore.load(tmp_path / "index").ids == ["it1", "s001", "it3"]


def test_main_skips_the_us_lookup_when_the_kr_store_has_every_preview(tmp_path, monkeypatch):
    catalog = tmp_path / "catalog.csv"
    write_catalog(catalog, [_entry("it1")])
    client = FakeClient(kr=[_track(1, "https://cdn.example/1.m4a")], us=[])
    _fake_ffmpeg_and_extractor(monkeypatch)

    main(["--catalog", str(catalog), "--out", str(tmp_path / "index")], client=client, http=_http())

    assert client.looked_up == [([1], "KR")]
