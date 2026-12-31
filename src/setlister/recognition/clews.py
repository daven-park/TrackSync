from __future__ import annotations

import importlib
import json
import subprocess
import sys
import tempfile
import wave
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path
from threading import Lock

import numpy as np
import numpy.typing as npt
from pydantic import BaseModel, ConfigDict, JsonValue, TypeAdapter, ValidationError

from setlister.catalog.models import CatalogEntry, Song
from setlister.recognition.bundle import MODEL_ID
from setlister.recognition.candidates import RECOGNITION_WINDOW_SECONDS, RankedSong, SongRanker

type Embed = Callable[[Path, list[tuple[float, float]]], npt.NDArray[np.float32]]
type RunCommand = Callable[[list[str]], None]


class _SonyData(BaseModel):
    model_config = ConfigDict(frozen=True)

    samplerate: int


class _SonyConfig(BaseModel):
    model_config = ConfigDict(frozen=True)

    data: _SonyData
    model: dict[str, JsonValue]


def normalized(vectors: npt.NDArray[np.float32]) -> npt.NDArray[np.float32]:
    vectors = np.asarray(vectors, dtype=np.float32)
    if vectors.ndim != 2 or not vectors.size or not np.isfinite(vectors).all():
        raise ValueError("an embedder must return a finite, non-empty (chunks, dimensions) array")
    return np.asarray(
        vectors / np.maximum(np.linalg.norm(vectors, axis=1, keepdims=True), 1e-12), dtype=np.float32
    )


def song_scores(
    query: npt.NDArray[np.float32],
    references: npt.NDArray[np.float32],
    reference_ids: Sequence[str],
) -> list[tuple[str, float]]:
    chunk_scores = (query @ references.T).max(axis=0)
    best: dict[str, float] = {}
    for song_id, score in zip(reference_ids, chunk_scores, strict=True):
        best[song_id] = max(best.get(song_id, float("-inf")), float(score))
    return sorted(best.items(), key=lambda item: (-item[1], item[0]))


@dataclass(frozen=True)
class SongIndex:
    """참조 벡터를 곡 id 순으로 정렬해 둔 것. ClewsSongRanker가 초기화 때 한 번 만든다."""

    references: npt.NDArray[np.float32]
    song_ids: tuple[str, ...]
    starts: npt.NDArray[np.intp]


def song_index(references: npt.NDArray[np.float32], reference_ids: Sequence[str]) -> SongIndex:
    order = np.argsort(reference_ids, kind="stable")
    ids = np.asarray(reference_ids)[order]
    starts = np.flatnonzero(np.concatenate(([True], ids[1:] != ids[:-1])))
    return SongIndex(references=references[order], song_ids=tuple(ids[starts].tolist()), starts=starts)


def indexed_song_scores(query: npt.NDArray[np.float32], index: SongIndex) -> list[tuple[str, float]]:
    """song_scores와 같은 결과: 곡마다 (query @ ref.T)의 최댓값, (-점수, 곡 id) 순."""
    chunk = (query @ index.references.T).max(axis=0)
    best = np.maximum.reduceat(chunk, index.starts)
    ids_array = np.asarray(index.song_ids)
    order = np.lexsort((ids_array, -best))
    return [(index.song_ids[i], float(best[i])) for i in order]


def run_ffmpeg(command: list[str]) -> None:
    subprocess.run(command, capture_output=True, timeout=40, check=True)


def load_embed(bundle: Path) -> Embed:
    import librosa
    import torch
    from omegaconf import OmegaConf

    configuration = _SonyConfig.model_validate(
        OmegaConf.to_container(OmegaConf.load(bundle / "model/configuration.yaml"), resolve=True)
    )
    samplerate = configuration.data.samplerate
    previous = sys.dont_write_bytecode
    sys.dont_write_bytecode = True
    try:
        code = str(bundle / "code")
        if code not in sys.path:
            sys.path.insert(0, code)
        module = importlib.import_module("models.clews")
    finally:
        sys.dont_write_bytecode = previous
    factory = getattr(module, "Model", None)
    if not callable(factory):
        raise TypeError("CLEWS model factory is not callable")
    model_factory: Callable[..., torch.nn.Module] = factory
    model = model_factory(OmegaConf.create(configuration.model), sr=samplerate)
    state = torch.load(
        bundle / "model/checkpoint_best.ckpt", map_location="cpu", weights_only=False, mmap=True
    )
    try:
        weights = TypeAdapter(
            dict[str, torch.Tensor], config=ConfigDict(arbitrary_types_allowed=True)
        ).validate_python(state["model"])
    except (KeyError, TypeError, ValidationError) as error:
        raise TypeError("CLEWS checkpoint has no model weights") from error
    model.load_state_dict(weights)
    torch.set_num_threads(2)
    model.float().eval()

    def embed(wav: Path, windows: list[tuple[float, float]]) -> npt.NDArray[np.float32]:
        audio, sr = librosa.load(wav, sr=samplerate, mono=True)
        vectors: list[npt.NDArray[np.float32]] = []
        with torch.inference_mode():
            for start, end in windows:
                torch.manual_seed(33)
                clip = np.asarray(audio[round(start * sr) : round(end * sr)], dtype=np.float32)
                if not len(clip):
                    raise ValueError("empty CLEWS window")
                length = (len(clip) + 0.5) / sr
                output = model(torch.from_numpy(clip).unsqueeze(0), shingle_len=length, shingle_hop=length)
                if not isinstance(output, torch.Tensor):
                    raise TypeError("official CLEWS did not return a tensor")
                values = np.asarray(output.cpu().numpy(), dtype=np.float32).reshape(-1, output.shape[-1])
                if values.shape != (1, 1024) or not np.isfinite(values).all():
                    raise ValueError("CLEWS returned an unexpected embedding")
                vectors.append(values[0])
        return np.stack(vectors).astype(np.float32)

    return embed


class ClewsSongRanker:
    def __init__(self, bundle: Path, embed: Embed, *, run: RunCommand = run_ffmpeg) -> None:
        with np.load(bundle / "references.npz", allow_pickle=False) as archive:
            ids: list[str] = archive["ids"].tolist()
            self._index = song_index(normalized(archive["raw"]), ids)
        catalog = json.loads((bundle / "catalog.json").read_text(encoding="utf-8"))
        entries = TypeAdapter(list[CatalogEntry]).validate_python(catalog["entries"])
        self._songs = {
            entry.song_id: Song(song_id=entry.song_id, title=entry.title, artist=entry.artist)
            for entry in entries
        }
        self._lock = Lock()
        self._embed = embed
        self._run = run

    @property
    def model(self) -> str:
        return MODEL_ID

    def rank(self, audio: Path, start: float) -> list[RankedSong]:
        with tempfile.TemporaryDirectory(prefix="tracksync-recognition-") as scratch:
            clip = Path(scratch) / "window.wav"
            self._run(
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
                ]
            )
            with wave.open(str(clip), "rb") as decoded:
                duration = decoded.getnframes() / decoded.getframerate()
            if not 19.5 <= duration <= 20.05:
                return []
            with self._lock:
                raw = self._embed(clip, [(0.0, min(duration, RECOGNITION_WINDOW_SECONDS))])
        if raw.shape != (1, self._index.references.shape[1]) or not np.isfinite(raw).all() or not np.any(raw):
            return []
        top = indexed_song_scores(normalized(raw), self._index)[:3]
        return [RankedSong(song=self._songs[song_id], score=score) for song_id, score in top]


def load_suggest_ranker(bundle: Path) -> SongRanker:
    return ClewsSongRanker(bundle, load_embed(bundle))
