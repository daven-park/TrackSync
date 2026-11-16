"""
Build the reference embedding index from the catalog's iTunes previews (specs/019).

Each 30 second preview is downloaded, decoded and embedded inside a temporary directory that is removed before
the next song: only the vectors and the song ids are kept (DESIGN.md 10, "no original audio at rest").

    uv run python -m setlister.pipeline.build_catalog_index
"""

from __future__ import annotations

import subprocess
import tempfile
from collections.abc import Callable, Mapping, Sequence
from datetime import UTC, datetime
from pathlib import Path

from pydantic import BaseModel, ConfigDict

from setlister.catalog.models import CatalogEntry, Performance
from setlister.features.base import FeatureExtractor
from setlister.index.vector_store import VectorStore

INDEX_SAMPLE_RATE = 22050


def decode_to_wav(source: Path, target: Path) -> None:
    """ffmpeg: any audio file -> mono 22050 Hz wav."""
    result = subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-v",
            "error",
            "-i",
            str(source),
            "-ac",
            "1",
            "-ar",
            str(INDEX_SAMPLE_RATE),
            str(target),
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode != 0:
        raise RuntimeError(f"ffmpeg failed on {source}: {result.stderr.strip()}")


class IndexMeta(BaseModel):
    """`<index>.meta.json`: which model made the vectors and which catalog songs have none."""

    model_config = ConfigDict(frozen=True)

    model: str
    dim: int
    builtAt: str
    count: int
    missing: list[
        str
    ]  # catalog song ids without a vector: no preview, or the download/decode/embedding failed


def build_catalog_index(
    entries: Sequence[CatalogEntry],
    previews: Mapping[str, str],
    extractor: FeatureExtractor,
    out: Path,
    *,
    fetch: Callable[[str, Path], None],
    decode: Callable[[Path, Path], None] = decode_to_wav,
    work_dir: Path | None = None,
) -> IndexMeta:
    """
    Embed every catalog song's preview (`previews`: song id -> URL) and write the index files next to `out`
    (`.vectors.npy`, `.ids.json`, `.meta.json`). A song that fails at any step goes to `missing` and the build
    goes on. `work_dir` holds the temporary audio (default: the system temp directory).
    """
    if work_dir is not None:
        work_dir.mkdir(parents=True, exist_ok=True)
    store: VectorStore | None = None
    missing: list[str] = []
    for entry in entries:
        song_id = entry.song_id
        try:
            with tempfile.TemporaryDirectory(dir=work_dir) as temp:
                source, wav = Path(temp) / "preview", Path(temp) / "preview.wav"
                fetch(previews[song_id], source)
                decode(source, wav)
                performance = Performance(
                    performance_id=song_id, song_id=song_id, is_original=True, source_path=str(wav)
                )
                vector = extractor.extract(performance)
            store = store or VectorStore(dim=len(vector))
            store.add(song_id, vector)
        except Exception:
            missing.append(song_id)
    out.parent.mkdir(parents=True, exist_ok=True)
    if store is not None:
        store.save(out)
    meta = IndexMeta(
        model=extractor.model,
        dim=store.dim if store else 0,
        builtAt=datetime.now(UTC).isoformat(timespec="seconds"),
        count=len(store) if store else 0,
        missing=missing,
    )
    out.with_suffix(".meta.json").write_text(meta.model_dump_json(indent=2) + "\n")
    return meta
