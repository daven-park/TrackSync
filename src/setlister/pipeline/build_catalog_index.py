"""
Build the reference embedding index from the catalog's iTunes previews (specs/019).

Each 30 second preview is downloaded, decoded and embedded inside a temporary directory that is removed before
the next song: only the vectors and the song ids are kept (DESIGN.md 10, "no original audio at rest").

    uv run python -m setlister.pipeline.build_catalog_index
"""

from __future__ import annotations

import argparse
import subprocess
import tempfile
from collections.abc import Callable, Mapping, Sequence
from datetime import UTC, datetime
from pathlib import Path

import httpx
from pydantic import BaseModel, ConfigDict

from setlister.catalog.itunes import USER_AGENT, ItunesClient, default_client
from setlister.catalog.models import CatalogEntry, Performance
from setlister.catalog.seed_catalog import load_catalog
from setlister.features.base import FeatureExtractor
from setlister.features.chroma import ChromaFeatureExtractor
from setlister.index.vector_store import VectorStore

INDEX_SAMPLE_RATE = 22050
SAVE_EVERY = 25  # songs between saves, so an interrupted build keeps its work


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


def download(url: str, target: Path, http: httpx.Client) -> None:
    """Stream `url` into `target` (the preview CDN has no request-rate limit to respect)."""
    with http.stream("GET", url) as response:
        response.raise_for_status()
        with target.open("wb") as file:
            for chunk in response.iter_bytes():
                file.write(chunk)


def _save(store: VectorStore | None, extractor: FeatureExtractor, out: Path, missing: list[str]) -> IndexMeta:
    out.parent.mkdir(parents=True, exist_ok=True)
    if store is not None:
        store.save(out)
    meta = IndexMeta(
        model=extractor.model,
        dim=store.dim if store else 0,
        builtAt=datetime.now(UTC).isoformat(timespec="seconds"),
        count=len(store) if store else 0,
        missing=list(missing),
    )
    out.with_suffix(".meta.json").write_text(meta.model_dump_json(indent=2) + "\n")
    return meta


def _existing_store(extractor: FeatureExtractor, out: Path) -> VectorStore | None:
    """The index at `out` when the same model built it; vectors of another model are not comparable."""
    meta_path = out.with_suffix(".meta.json")
    if (
        not meta_path.exists()
        or IndexMeta.model_validate_json(meta_path.read_text()).model != extractor.model
    ):
        return None
    return VectorStore.load(out) if out.with_suffix(".ids.json").exists() else None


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
    store = _existing_store(extractor, out)
    have = set(store.ids) if store else set()
    missing: list[str] = []
    for attempt, entry in enumerate((e for e in entries if e.song_id not in have), start=1):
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
        if attempt % SAVE_EVERY == 0:
            _save(store, extractor, out, missing)
    return _save(store, extractor, out, missing)


def main(
    argv: Sequence[str] | None = None, *, client: ItunesClient | None = None, http: httpx.Client | None = None
) -> None:
    """Build `data/reference_index.*` from `data/catalog.csv`; preview URLs come from a fresh lookup."""
    parser = argparse.ArgumentParser(description=main.__doc__)
    parser.add_argument("--catalog", type=Path, default=Path("data/catalog.csv"))
    parser.add_argument("--out", type=Path, default=Path("data/reference_index"))
    args = parser.parse_args(argv)
    entries = load_catalog(args.catalog)
    itunes = client or default_client()
    ids = list(dict.fromkeys(entry.itunes_track_id for entry in entries))
    preview_of = {t.trackId: t.previewUrl for t in itunes.lookup_tracks(ids) if t.previewUrl}
    # Songs the catalog found through the US search are not in the KR store: ask the US one for what is left.
    if left := [i for i in ids if i not in preview_of]:
        preview_of |= {
            t.trackId: t.previewUrl for t in itunes.lookup_tracks(left, country="US") if t.previewUrl
        }
    previews = {e.song_id: preview_of[e.itunes_track_id] for e in entries if e.itunes_track_id in preview_of}
    session = http or httpx.Client(headers={"User-Agent": USER_AGENT}, timeout=30, follow_redirects=True)
    meta = build_catalog_index(
        entries,
        previews,
        ChromaFeatureExtractor(),
        args.out,
        fetch=lambda url, target: download(url, target, session),
    )
    print(f"{meta.count} embedded ({meta.model}, dim {meta.dim}), {len(meta.missing)} missing -> {args.out}")


if __name__ == "__main__":
    main()
