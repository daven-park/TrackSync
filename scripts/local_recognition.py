"""Run the local CLEWS recognition experiment with the usual TrackSync HTTP API."""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import tempfile
import wave
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from pathlib import Path
from threading import Lock
from typing import TYPE_CHECKING, Literal

import numpy as np
import numpy.typing as npt
from filelock import FileLock
from pydantic import TypeAdapter
from recognition_bundle import FILE_HASHES, MODEL_COMMIT, THRESHOLD, verify_bundle

from setlister.catalog.models import CatalogEntry, Song
from setlister.pipeline.recognition_eval import song_scores
from setlister.recognition.candidates import RankedSong, SongRanker

if TYPE_CHECKING:
    from setlister.ingest.pipeline import Recognizer

type Embed = Callable[[Path, list[tuple[float, float]]], npt.NDArray[np.float32]]
WORKSPACE_MARKER = ".tracksync-local-recognition"


@contextmanager
def experiment_directory(path: Path) -> Iterator[Path]:
    path = path.resolve()
    marker = path / WORKSPACE_MARKER
    if not path.exists():
        path.mkdir(parents=True)
        marker.touch(exist_ok=False)
    if not marker.is_file():
        raise ValueError("Choose a new directory or a dedicated local recognition workspace")
    with FileLock(path / "server.lock", timeout=0):
        yield path


def _make_ranker(bundle: Path, embed: Embed) -> Callable[[Path, float], list[tuple[Song, float]]]:
    from spike_033 import normalized

    from setlister.ingest.pipeline import RECOGNITION_WINDOW_SECONDS

    with np.load(bundle / "references.npz", allow_pickle=False) as archive:
        references = normalized(archive["raw"])
        ids: list[str] = archive["ids"].tolist()
    catalog = json.loads((bundle / "catalog.json").read_text(encoding="utf-8"))
    entries = TypeAdapter(list[CatalogEntry]).validate_python(catalog["entries"])
    songs = {
        entry.song_id: Song(song_id=entry.song_id, title=entry.title, artist=entry.artist)
        for entry in entries
    }
    inference_lock = Lock()

    def rank(audio: Path, start: float) -> list[tuple[Song, float]]:
        with tempfile.TemporaryDirectory(prefix="tracksync-recognition-") as scratch:
            clip = Path(scratch) / "window.wav"
            subprocess.run(
                [
                    "ffmpeg",
                    "-nostdin",
                    "-v",
                    "error",
                    "-ss",
                    str(start),
                    "-t",
                    str(RECOGNITION_WINDOW_SECONDS),
                    "-i",
                    str(audio),
                    "-vn",
                    "-ac",
                    "1",
                    "-ar",
                    "22050",
                    str(clip),
                ],
                capture_output=True,
                timeout=40,
                check=True,
            )
            with wave.open(str(clip), "rb") as decoded:
                duration = decoded.getnframes() / decoded.getframerate()
            if not 19.5 <= duration <= 20.05:
                return []
            with inference_lock:
                raw = embed(clip, [(0.0, min(duration, RECOGNITION_WINDOW_SECONDS))])

        if raw.shape != (1, references.shape[1]) or not np.isfinite(raw).all() or not np.any(raw):
            return []
        top = song_scores(normalized(raw), references, ids)[:3]
        return [(songs[song_id], score) for song_id, score in top]

    return rank


class BundleSongRanker:
    def __init__(self, bundle: Path, embed: Embed) -> None:
        self._rank = _make_ranker(bundle, embed)

    @property
    def model(self) -> str:
        return "clews_raw@045"

    def rank(self, audio: Path, start: float) -> list[RankedSong]:
        return [RankedSong(song=song, score=score) for song, score in self._rank(audio, start)]


def make_recognizer(bundle: Path, embed: Embed) -> Recognizer:
    rank = _make_ranker(bundle, embed)

    def recognize(audio: Path, start: float) -> tuple[str, str] | None:
        top = rank(audio, start)
        if not top:
            return None
        song, score = top[0]
        return (song.title, song.artist) if score >= THRESHOLD else None

    return recognize


def make_recommender(bundle: Path, embed: Embed) -> Callable[[Path, float], list[Song]]:
    rank = _make_ranker(bundle, embed)

    def recommend(audio: Path, start: float) -> list[Song]:
        return [song for song, _ in rank(audio, start)]

    return recommend


def load_embed(bundle: Path, device: Literal["cuda", "cpu"] = "cuda") -> Embed:
    from raw_045_adapter import raw_adapter

    plan = {
        "checkpoint": str(bundle / "model/checkpoint_best.ckpt"),
        "checkpoint_sha256": FILE_HASHES["model/checkpoint_best.ckpt"],
        "configuration": str(bundle / "model/configuration.yaml"),
        "configuration_sha256": FILE_HASHES["model/configuration.yaml"],
        "code": str(bundle / "code"),
        "code_commit": MODEL_COMMIT,
    }
    with tempfile.TemporaryDirectory(prefix="tracksync-model-plan-") as scratch:
        root = Path(scratch)
        (root / "model-plan.json").write_text(json.dumps(plan), encoding="utf-8")
        previous = sys.dont_write_bytecode
        sys.dont_write_bytecode = True
        try:
            return raw_adapter(root, device=device).embed
        finally:
            sys.dont_write_bytecode = previous


def load_suggest_ranker(bundle: Path) -> SongRanker:
    return BundleSongRanker(bundle, load_embed(bundle, device="cpu"))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundle", type=Path, required=True)
    parser.add_argument("--run-dir", type=Path, required=True)
    parser.add_argument("--panns-checkpoint", type=Path, required=True)
    parser.add_argument("--mode", choices=("autofill", "review"), default="autofill")
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()

    bundle = args.bundle.resolve()
    checkpoint = args.panns_checkpoint.resolve()
    if not checkpoint.is_file():
        parser.error(f"PANNs checkpoint not found: {checkpoint}")
    verify_bundle(bundle)
    with experiment_directory(args.run_dir) as root:
        os.environ.update(
            SETLISTER_DATABASE_URL=f"sqlite:///{(root / 'recognition.sqlite3').as_posix()}?timeout=60",
            SETLISTER_DATA_ROOT=str(root / "sources"),
            SETLISTER_PANNS_CHECKPOINT=str(checkpoint),
            SETLISTER_SEGMENT_CLASSIFIER="panns",
        )

        import uvicorn

        from setlister.api.auth import jwt_secret

        jwt_secret()
        from setlister.api.main import app
        from setlister.ingest import pipeline

        factory = make_recommender if args.mode == "review" else make_recognizer
        pipeline.LOCAL_RECOGNIZER = factory(bundle, load_embed(bundle))
        uvicorn.run(app, host="127.0.0.1", port=args.port, workers=1)


if __name__ == "__main__":
    main()
