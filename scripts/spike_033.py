"""Resumable cover-song embedding comparison (033); model code stays outside the application."""

from __future__ import annotations

import argparse
import hashlib
import importlib.metadata
import re
import shutil
import subprocess
import sys
import tempfile
import time
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

import httpx
import librosa
import numpy as np
import numpy.typing as npt
import soundfile as sf
from pydantic import BaseModel, ConfigDict

from setlister.catalog.itunes import USER_AGENT, default_client
from setlister.catalog.models import CatalogEntry
from setlister.catalog.seed_catalog import load_catalog
from setlister.pipeline.build_catalog_index import decode_to_wav, download
from setlister.pipeline.recognition_eval import Answer, AnswerKind, chunk_windows, load_answers

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data" / "spike-033"
AUDIO = ROOT / "data" / "spike-017" / "audio"
CATALOG = ROOT / "data" / "catalog.csv"
ANSWERS = ROOT / "data" / "spike-017" / "answers.csv"
MANIFEST = ROOT / "data" / "spike-017" / "manifest.json"
MODEL_NAMES = {"chroma": "chroma@0", "vinet": "discogs-vinet", "cqtnet": "cqtnet", "clews": "clews"}
Embed = Callable[[Path, list[tuple[float, float]]], npt.NDArray[np.float32]]


class Options(BaseModel):
    model: Literal["chroma", "vinet", "cqtnet", "clews"] = "chroma"
    device: Literal["cuda", "cpu", "mps"] = "cuda"
    window: float = 20.0
    hop: float = 10.0
    run_label: str | None = None
    phase: Literal["all", "references", "queries"] = "all"
    limit: int | None = None
    video: Literal["A", "B", "D"] | None = None
    cleanup_audio: bool = False


@dataclass(frozen=True)
class Adapter:
    name: str
    device: str
    gpu: str | None
    embed: Embed


class RunState(BaseModel):
    model_config = ConfigDict(extra="forbid")

    model: str
    device: str
    gpu: str | None
    window: float
    hop: float
    label: str
    catalog_sha256: str
    answers_sha256: str
    reference_seconds: dict[str, float] = {}
    query_seconds: dict[str, float] = {}
    missing: dict[str, str] = {}
    extra_packages: list[str] = []


class PreviewCache(BaseModel):
    catalog_sha256: str
    urls: dict[str, str]


class Video(BaseModel):
    model_config = ConfigDict(extra="ignore")
    id: str
    videoId: str


class Videos(BaseModel):
    model_config = ConfigDict(extra="ignore")
    videos: list[Video]


def fingerprint(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def save_state(path: Path, state: RunState) -> None:
    temporary = path.with_suffix(".tmp")
    temporary.write_text(state.model_dump_json(indent=2) + "\n", encoding="utf-8")
    temporary.replace(path)


def check_disk(*, clews: bool = False) -> None:
    minimum = (25 if clews else 5) * 1024**3
    for directory in (DATA / "work", DATA / "vectors", DATA / "models", AUDIO):
        directory.mkdir(parents=True, exist_ok=True)
        free = shutil.disk_usage(directory.resolve()).free
        if free < minimum:
            raise RuntimeError(f"STOPPED 033: {directory.resolve()}: {free / 1024**3:.1f} GiB free")


def normalized(vectors: npt.NDArray[np.float32]) -> npt.NDArray[np.float32]:
    vectors = np.asarray(vectors, dtype=np.float32)
    if vectors.ndim != 2 or not len(vectors) or not np.isfinite(vectors).all():
        raise ValueError("an embedder must return a finite, non-empty (chunks, dimensions) array")
    return np.asarray(
        vectors / np.maximum(np.linalg.norm(vectors, axis=1, keepdims=True), 1e-12), dtype=np.float32
    )


def chroma_embed(wav: Path, windows: list[tuple[float, float]]) -> npt.NDArray[np.float32]:
    audio, sr = librosa.load(wav, sr=22050, mono=True)
    vectors = [
        librosa.feature.chroma_cqt(y=audio[round(start * sr) : round(end * sr)], sr=sr).mean(axis=1)
        for start, end in windows
    ]
    return normalized(np.asarray(vectors, dtype=np.float32))


def load_adapter(options: Options) -> Adapter:
    if options.model == "chroma":
        return Adapter("chroma@0", "cpu", None, chroma_embed)
    raise RuntimeError(f"{options.model}: adapter not yet prepared")


def preview_urls(entries: list[CatalogEntry]) -> dict[str, str]:
    path = DATA / "cache" / "previews.json"
    checksum = fingerprint(CATALOG)
    if path.exists():
        cached = PreviewCache.model_validate_json(path.read_text(encoding="utf-8"))
        if cached.catalog_sha256 == checksum:
            return cached.urls
    itunes = default_client()
    ids = list(dict.fromkeys(entry.itunes_track_id for entry in entries))
    by_id = {track.trackId: track.previewUrl for track in itunes.lookup_tracks(ids) if track.previewUrl}
    left = [track_id for track_id in ids if track_id not in by_id]
    by_id |= {
        track.trackId: track.previewUrl
        for track in itunes.lookup_tracks(left, country="US")
        if track.previewUrl
    }
    urls = {
        entry.song_id: by_id[entry.itunes_track_id] for entry in entries if entry.itunes_track_id in by_id
    }
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        PreviewCache(catalog_sha256=checksum, urls=urls).model_dump_json(indent=2), encoding="utf-8"
    )
    return urls


def combine_parts(directory: Path, kind: Literal["refs", "queries"]) -> None:
    vectors: list[npt.NDArray[np.float32]] = []
    ids: list[str] = []
    chapter_indices: list[int] = []
    parts = directory / f"{kind}-parts"
    for path in sorted(parts.glob("*.npz")):
        with np.load(path, allow_pickle=False) as data:
            batch = np.asarray(data["vectors"], dtype=np.float32)
        vectors.append(batch)
        if kind == "refs":
            ids.extend([path.stem] * len(batch))
        else:
            chapter_indices.extend([int(path.stem)] * len(batch))
    if not vectors:
        return
    target = directory / f"{kind}.npz"
    temporary = directory / f"{kind}.tmp.npz"
    if kind == "refs":
        np.savez_compressed(temporary, vectors=np.concatenate(vectors), ids=np.asarray(ids, dtype=np.str_))
    else:
        np.savez_compressed(
            temporary,
            vectors=np.concatenate(vectors),
            chapter_index=np.asarray(chapter_indices, dtype=np.int64),
        )
    temporary.replace(target)


def embed_reference_batch(options: Options, adapter: Adapter, directory: Path, state: RunState) -> None:
    entries = load_catalog(CATALOG)
    urls = preview_urls(entries)
    parts = directory / "refs-parts"
    parts.mkdir(exist_ok=True)
    pending = [
        entry
        for entry in entries
        if entry.song_id not in state.reference_seconds and entry.song_id not in state.missing
    ]
    with httpx.Client(headers={"User-Agent": USER_AGENT}, timeout=30, follow_redirects=True) as http:
        for entry in pending[: options.limit]:
            check_disk()
            began = time.perf_counter()
            try:
                if entry.song_id not in urls:
                    raise ValueError("no iTunes preview in KR or US")
                with tempfile.TemporaryDirectory(dir=DATA / "work") as temp:
                    source, wav = Path(temp) / "preview", Path(temp) / "preview.wav"
                    download(urls[entry.song_id], source, http)
                    decode_to_wav(source, wav)
                    windows = chunk_windows(sf.info(wav).duration, window=state.window, hop=state.hop)
                    vectors = adapter.embed(wav, windows)
                np.savez_compressed(parts / f"{entry.song_id}.npz", vectors=vectors)
                state.reference_seconds[entry.song_id] = time.perf_counter() - began
                print(
                    f"reference {entry.song_id}: {vectors.shape}, "
                    f"{state.reference_seconds[entry.song_id]:.2f}s",
                    flush=True,
                )
            except Exception as error:
                state.missing[entry.song_id] = f"{type(error).__name__}: {error}"
                print(f"reference {entry.song_id}: missing: {error}", flush=True)
            save_state(directory / "state.json", state)
    combine_parts(directory, "refs")


def ensure_audio(video_id: str) -> Path:
    """The 017 cache/download pattern, using this interpreter and the shared ignored audio directory."""
    extensions = {".webm", ".m4a", ".mp3", ".mp4", ".opus", ".ogg", ".wav"}
    existing = [path for path in AUDIO.glob(f"{video_id}.*") if path.suffix in extensions]
    if existing:
        return existing[0]
    check_disk()
    runtime = ["--js-runtimes", "node"] if shutil.which("node") else []
    subprocess.run(
        [
            sys.executable,
            "-m",
            "yt_dlp",
            *runtime,
            "--no-progress",
            "--write-info-json",
            "-f",
            "bestaudio",
            "-o",
            str(AUDIO / "%(id)s.%(ext)s"),
            f"https://www.youtube.com/watch?v={video_id}",
        ],
        check=True,
    )
    existing = [path for path in AUDIO.glob(f"{video_id}.*") if path.suffix in extensions]
    if not existing:
        raise RuntimeError(f"yt-dlp left no audio for {video_id}")
    return existing[0]


def decode_chapter(source: Path, answer: Answer, wav: Path) -> None:
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-v",
            "error",
            "-ss",
            str(answer.start),
            "-t",
            str(answer.end - answer.start),
            "-i",
            str(source),
            "-ac",
            "1",
            "-ar",
            "22050",
            str(wav),
        ],
        check=True,
    )


def embed_query_batch(options: Options, adapter: Adapter, directory: Path, state: RunState) -> None:
    videos = Videos.model_validate_json(MANIFEST.read_text(encoding="utf-8")).videos
    selected = {
        video.videoId
        for video in videos
        if video.id in ("A", "B", "D") and (options.video is None or video.id == options.video)
    }
    answers = load_answers(ANSWERS)
    parts = directory / "queries-parts"
    parts.mkdir(exist_ok=True)
    pending = [
        (index, answer)
        for index, answer in enumerate(answers)
        if answer.kind != AnswerKind.SKIP
        and answer.video_id in selected
        and str(index) not in state.query_seconds
    ]
    for index, answer in pending[: options.limit]:
        source = ensure_audio(answer.video_id)
        began = time.perf_counter()
        with tempfile.TemporaryDirectory(dir=DATA / "work") as temp:
            wav = Path(temp) / "chapter.wav"
            decode_chapter(source, answer, wav)
            windows = chunk_windows(sf.info(wav).duration, window=state.window, hop=state.hop)
            vectors = adapter.embed(wav, windows)
        np.savez_compressed(parts / f"{index:04d}.npz", vectors=vectors)
        state.query_seconds[str(index)] = time.perf_counter() - began
        save_state(directory / "state.json", state)
        print(f"query {index}: {vectors.shape}, {state.query_seconds[str(index)]:.2f}s", flush=True)
    combine_parts(directory, "queries")


def cleanup_audio() -> None:
    for path in AUDIO.iterdir():
        if path.is_file() and path.suffix in {
            ".webm",
            ".m4a",
            ".mp3",
            ".mp4",
            ".opus",
            ".ogg",
            ".wav",
            ".part",
        }:
            path.unlink()
            print(f"removed audio {path.name}", flush=True)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", choices=MODEL_NAMES, default="chroma")
    parser.add_argument("--device", choices=["cuda", "cpu", "mps"], default="cuda")
    parser.add_argument("--window", type=float, default=20)
    parser.add_argument("--hop", type=float, default=10)
    parser.add_argument("--run-label")
    parser.add_argument("--phase", choices=["all", "references", "queries"], default="all")
    parser.add_argument("--limit", type=int)
    parser.add_argument("--video", choices=["A", "B", "D"])
    parser.add_argument("--cleanup-audio", action="store_true")
    options = Options.model_validate(vars(parser.parse_args()))
    if options.cleanup_audio:
        cleanup_audio()
        return
    if options.window <= 0 or options.hop <= 0 or (options.limit is not None and options.limit <= 0):
        parser.error("window, hop and limit must be positive")
    label = options.run_label or f"w{options.window:g}h{options.hop:g}"
    if not re.fullmatch(r"[A-Za-z0-9_.-]+", label) or label in (".", ".."):
        parser.error("run label must be a safe directory name")
    check_disk(clews=options.model == "clews")
    adapter = load_adapter(options)
    directory = DATA / "vectors" / adapter.name / label
    directory.mkdir(parents=True, exist_ok=True)
    state_path = directory / "state.json"
    state = RunState(
        model=adapter.name,
        device=adapter.device,
        gpu=adapter.gpu,
        window=options.window,
        hop=options.hop,
        label=label,
        catalog_sha256=fingerprint(CATALOG),
        answers_sha256=fingerprint(ANSWERS),
        extra_packages=sorted(
            f"{item.metadata['Name']}=={item.version}" for item in importlib.metadata.distributions()
        ),
    )
    if state_path.exists():
        cached = RunState.model_validate_json(state_path.read_text(encoding="utf-8"))
        if (cached.catalog_sha256, cached.answers_sha256, cached.window, cached.hop, cached.device) != (
            state.catalog_sha256,
            state.answers_sha256,
            state.window,
            state.hop,
            state.device,
        ):
            raise RuntimeError("cached inputs/settings differ; use a new run label")
        state = cached
    save_state(state_path, state)
    print(f"{adapter.name} {adapter.device}: {directory.resolve()}", flush=True)
    if options.phase in ("all", "references"):
        embed_reference_batch(options, adapter, directory, state)
    if options.phase in ("all", "queries"):
        embed_query_batch(options, adapter, directory, state)
    print(
        f"cached: {len(state.reference_seconds)} references, "
        f"{len(state.missing)} missing, {len(state.query_seconds)} queries",
        flush=True,
    )


if __name__ == "__main__":
    main()
