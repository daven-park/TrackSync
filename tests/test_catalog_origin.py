from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import numpy.typing as npt
import pytest
from pydantic import JsonValue, TypeAdapter

from setlister.catalog.models import CatalogEntry, CatalogOrigin
from setlister.catalog.resolve import ResolvedSong
from setlister.recognition.extend import build_bundle

pytestmark = pytest.mark.unit


def test_catalog_entry_accepts_channel_origin() -> None:
    entry = CatalogEntry.model_validate(
        {
            "song_id": "it2",
            "title": "새 곡",
            "artist": "새 가수",
            "itunes_track_id": 2,
            "duration_seconds": 200.0,
            "origin": "channel",
        }
    )
    assert entry.origin is CatalogOrigin.CHANNEL
    assert entry.model_dump(mode="json")["origin"] == "channel"
    assert list(CatalogOrigin) == [
        CatalogOrigin.STREAM,
        CatalogOrigin.SEED,
        CatalogOrigin.CHART,
        CatalogOrigin.ARTIST,
        CatalogOrigin.CHANNEL,
    ]


def test_extend_writes_a_known_origin(tmp_path: Path) -> None:
    base = tmp_path / "base"
    base.mkdir()
    original = CatalogEntry(
        song_id="seed1",
        title="기존 곡",
        artist="기존 가수",
        itunes_track_id=1,
        duration_seconds=180.0,
        origin=CatalogOrigin.SEED,
    )
    (base / "catalog.json").write_text(
        json.dumps({"entries": [original.model_dump(mode="json")]}), encoding="utf-8"
    )
    raw = np.asarray([[1, 0], [1, 0]], dtype=np.float32)
    np.savez(base / "references.npz", raw=raw, norms=np.linalg.norm(raw, axis=1), ids=["seed1", "seed1"])

    def fetch(url: str, destination: Path) -> None:
        destination.write_text(url, encoding="utf-8")

    def decode(source: Path, destination: Path) -> float:
        destination.write_bytes(source.read_bytes())
        return 30.0

    def embed(path: Path, windows: list[tuple[float, float]]) -> npt.NDArray[np.float32]:
        assert path.read_text(encoding="utf-8") in {"base-preview", "new-preview"}
        return np.tile(np.asarray([[1, 0]], dtype=np.float32), (len(windows), 1))

    output = tmp_path / "output"
    report = build_bundle(
        base,
        output,
        [ResolvedSong("it2", "새 곡", "새 가수", 2, 200.0, "new-preview", "artist")],
        embed=embed,
        fetch=fetch,
        decode=decode,
        reference_previews={1: "base-preview"},
    )
    assert report.added == ["it2"]
    catalog = TypeAdapter(dict[str, JsonValue]).validate_json((output / "catalog.json").read_bytes())
    entries = TypeAdapter(list[CatalogEntry]).validate_python(catalog["entries"])
    assert entries[0] == original
    assert entries[1].song_id == "it2"
    assert entries[1].origin is CatalogOrigin.CHANNEL
