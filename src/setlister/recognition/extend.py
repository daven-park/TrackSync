from __future__ import annotations

import hashlib
import json
import shutil
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
import numpy.typing as npt
from pydantic import JsonValue, TypeAdapter

from setlister.catalog.itunes import song_key
from setlister.catalog.resolve import ResolvedSong
from setlister.catalog.text import core_title, same_artist

Embed = Callable[[Path, list[tuple[float, float]]], npt.NDArray[np.float32]]
Fetch = Callable[[str, Path], None]
Decode = Callable[[Path, Path], float]


@dataclass(frozen=True)
class BuildReport:
    added: list[str]
    skipped_existing: list[str]
    failed: list[str]
    checked: int
    min_check_cosine: float
    skipped_same_song: list[str]


@dataclass(frozen=True)
class _ReferenceSong:
    song_id: str
    itunes_track_id: int
    title: str
    artist: str


def preview_windows(duration: float) -> list[tuple[float, float]]:
    if duration < 20:
        return [(0.0, duration)]
    windows = [(float(start), float(start + 20)) for start in range(0, int(duration - 20) + 1, 10)]
    if windows[-1][1] < duration:
        windows.append((duration - 20, duration))
    return windows


def _preview_vectors(
    url: str, work: Path, dimensions: int, *, embed: Embed, fetch: Fetch, decode: Decode
) -> npt.NDArray[np.float32]:
    source, wav = work / "preview", work / "preview.wav"
    fetch(url, source)
    windows = preview_windows(decode(source, wav))
    vectors = np.asarray(embed(wav, windows), dtype=np.float32)
    if vectors.shape != (len(windows), dimensions) or not np.isfinite(vectors).all():
        raise ValueError("invalid preview embeddings")
    return vectors


def _reference_cosine(expected: npt.NDArray[np.float32], actual: npt.NDArray[np.float32]) -> float:
    if expected.shape != actual.shape:
        raise ValueError("reference method does not reproduce")
    denominator = np.linalg.norm(expected, axis=1) * np.linalg.norm(actual, axis=1)
    scores = np.sum(expected * actual, axis=1) / np.maximum(denominator, 1e-12)
    if not np.all(scores >= 0.999):
        raise ValueError("reference method does not reproduce")
    return float(np.min(scores))


def build_bundle(
    base: Path,
    output: Path,
    songs: Sequence[ResolvedSong],
    *,
    embed: Embed,
    fetch: Fetch,
    decode: Decode,
    reference_previews: Mapping[int, str],
    check_songs: int = 3,
) -> BuildReport:
    if output.exists():
        raise FileExistsError(output)
    catalog = TypeAdapter(dict[str, JsonValue]).validate_json((base / "catalog.json").read_bytes())
    entries = TypeAdapter(list[dict[str, JsonValue]]).validate_python(catalog["entries"])
    originals = TypeAdapter(list[_ReferenceSong]).validate_python(entries)
    with np.load(base / "references.npz", allow_pickle=False) as archive:
        raw = np.asarray(archive["raw"], dtype=np.float32)
        ids = TypeAdapter(list[str]).validate_python(archive["ids"].tolist())
    dimensions = raw.shape[1]
    added: list[str] = []
    skipped: list[str] = []
    skipped_same_song: list[str] = []
    failed: list[str] = []
    seen = {song.itunes_track_id for song in originals}
    keys: set[str] = set()
    artists_by_title: dict[str, set[str]] = {}

    def remember(title: str, artist: str) -> None:
        keys.add(song_key(artist, title))
        artists_by_title.setdefault(core_title(title), set()).add(artist)

    for original in originals:
        remember(original.title, original.artist)
    checked = 0
    minimum = float("inf")
    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=".catalog-bundle-", dir=output.parent) as temporary:
        work = Path(temporary)
        for reference in originals:
            if checked >= check_songs:
                break
            url = reference_previews.get(reference.itunes_track_id)
            if url is None:
                continue
            try:
                vectors = _preview_vectors(url, work, dimensions, embed=embed, fetch=fetch, decode=decode)
                expected = raw[[index for index, song_id in enumerate(ids) if song_id == reference.song_id]]
                minimum = min(minimum, _reference_cosine(expected, vectors))
            except ValueError as exc:
                raise ValueError("reference method does not reproduce") from exc
            checked += 1
        if checked == 0:
            raise ValueError("no reference previews to check")

        parts = [raw]
        for song in songs:
            if song.itunes_track_id in seen:
                skipped.append(song.song_id)
                continue
            names = [(song.title, song.artist)]
            if song.us_title and song.us_artist:
                names.append((song.us_title, song.us_artist))
            if any(song_key(artist, title) in keys for title, artist in names) or any(
                same_artist(artist, known)
                for title, artist in names
                for known in artists_by_title.get(core_title(title), ())
            ):
                skipped_same_song.append(song.song_id)
                continue
            try:
                vectors = _preview_vectors(
                    song.preview_url, work, dimensions, embed=embed, fetch=fetch, decode=decode
                )
            except Exception:
                failed.append(song.song_id)
                continue
            parts.append(vectors)
            ids.extend([song.song_id] * len(vectors))
            entries.append(
                {
                    "song_id": song.song_id,
                    "title": song.title,
                    "artist": song.artist,
                    "itunes_track_id": song.itunes_track_id,
                    "duration_seconds": song.duration_seconds,
                    "origin": song.origin,
                }
            )
            added.append(song.song_id)
            seen.add(song.itunes_track_id)
            for title, artist in names:
                remember(title, artist)

        stage = work / "bundle"
        shutil.copytree(base, stage, ignore=shutil.ignore_patterns(work.name))
        catalog["entries"] = [*entries]
        (stage / "catalog.json").write_text(
            json.dumps(catalog, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        combined = np.asarray(np.concatenate(parts, axis=0), dtype=np.float32)
        np.savez(stage / "references.npz", raw=combined, norms=np.linalg.norm(combined, axis=1), ids=ids)
        hashes: dict[str, str] = {}
        for path in sorted(stage.rglob("*")):
            relative = path.relative_to(stage).as_posix()
            if path.is_file() and relative != "bundle-hashes.json":
                with path.open("rb") as stream:
                    hashes[relative] = hashlib.file_digest(stream, "sha256").hexdigest()
        (stage / "bundle-hashes.json").write_text(
            json.dumps(hashes, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8"
        )
        stage.rename(output)
    return BuildReport(added, skipped, failed, checked, minimum, skipped_same_song)
