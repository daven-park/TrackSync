import json
import subprocess
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

from setlister.catalog.models import CatalogEntry, CatalogOrigin, Performance
from setlister.features.base import FeatureExtractor
from setlister.index.vector_store import VectorStore
from setlister.pipeline.build_catalog_index import build_catalog_index, decode_to_wav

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
