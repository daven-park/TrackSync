from __future__ import annotations

import json
import subprocess
import sys
import wave
from collections.abc import Iterator
from pathlib import Path
from unittest.mock import Mock

import numpy as np
import pytest
import soundfile as sf
import torch

from setlister.recognition import clews
from setlister.recognition.bundle import MODEL_ID
from setlister.recognition.candidates import RankedSong

pytestmark = pytest.mark.unit

MODEL_CODE = """import torch

class Model(torch.nn.Module):
    def __init__(self, conf, sr):
        super().__init__()
        assert sr == 16000
        self.scale = torch.nn.Parameter(torch.tensor(0.0))
        self.dim = conf.dim
        self.result = conf.get("result", "tensor")

    def forward(self, x, shingle_len, shingle_hop):
        assert x.device.type == "cpu" and x.dtype == torch.float32
        assert not self.training and not torch.is_grad_enabled()
        assert x.shape[0] == 1
        assert shingle_len == shingle_hop == (x.shape[1] + 0.5) / 16000
        if self.result == "list":
            return []
        values = torch.rand((1, self.dim)) * self.scale
        if self.result == "nan":
            values[:] = float("nan")
        return values
"""


@pytest.fixture
def fake_bundle(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Path]:
    monkeypatch.setattr(sys, "path", list(sys.path))
    monkeypatch.delitem(sys.modules, "models.clews", raising=False)
    monkeypatch.delitem(sys.modules, "models", raising=False)
    (tmp_path / "model").mkdir()
    (tmp_path / "model/configuration.yaml").write_text(
        "data: {samplerate: 16000}\nmodel: {dim: 1024}\n", encoding="utf-8"
    )
    code = tmp_path / "code/models"
    code.mkdir(parents=True)
    (code / "clews.py").write_text(MODEL_CODE, encoding="utf-8")
    model = torch.nn.Module()
    model.register_parameter("scale", torch.nn.Parameter(torch.tensor(2.0)))
    torch.save({"model": model.state_dict()}, tmp_path / "model/checkpoint_best.ckpt")
    references = np.zeros((4, 1024), dtype=np.float32)
    references[0, 0] = references[1, 0] = 1
    references[2, 1] = 1
    references[3, 0] = -1
    np.savez(tmp_path / "references.npz", raw=references, ids=["a", "a", "b", "c"])
    entries = [
        dict(
            song_id=key,
            title=f"Song {key}",
            artist="Artist",
            itunes_track_id=i,
            duration_seconds=180,
            origin="seed",
        )
        for i, key in enumerate("abc")
    ]
    (tmp_path / "catalog.json").write_text(json.dumps({"entries": entries}), encoding="utf-8")
    yield tmp_path
    sys.modules.pop("models.clews", None)
    sys.modules.pop("models", None)


@pytest.fixture
def audio(tmp_path: Path) -> Path:
    path = tmp_path / "sine.wav"
    samples = np.sin(2 * np.pi * 440 * np.arange(16000) / 16000).astype(np.float32)
    sf.write(path, samples, 16000)
    return path


def write_window(command: list[str], duration: float = 20.0) -> None:
    with wave.open(command[-1], "wb") as wav:
        wav.setparams((1, 2, 22050, 0, "NONE", "not compressed"))
        wav.writeframes(bytes(round(duration * 22050) * 2))


def test_normalized_scales_rows_and_rejects_bad_input() -> None:
    values = clews.normalized(np.array([[3, 4], [0, 0]], dtype=np.float32))
    assert values.dtype == np.float32
    np.testing.assert_allclose(values, [[0.6, 0.8], [0, 0]])
    for invalid in (
        np.ones(2, dtype=np.float32),
        np.empty((0, 2), dtype=np.float32),
        np.empty((1, 0), dtype=np.float32),
        np.array([[np.nan]], dtype=np.float32),
    ):
        with pytest.raises(ValueError, match="an embedder must return a finite, non-empty"):
            clews.normalized(invalid)


def test_load_embed_returns_one_vector_per_window_on_cpu(fake_bundle: Path, audio: Path) -> None:
    previous = sys.dont_write_bytecode
    embed = clews.load_embed(fake_bundle)
    assert sys.dont_write_bytecode is previous
    assert sys.path[0] == str(fake_bundle / "code")
    clews.load_embed(fake_bundle)
    assert sys.path.count(str(fake_bundle / "code")) == 1
    assert sys.dont_write_bytecode is previous
    one = embed(audio, [(0.0, 1.0)])
    two = embed(audio, [(0.0, 0.5), (0.5, 1.0)])
    assert one.shape == (1, 1024) and one.dtype == np.float32
    assert two.shape == (2, 1024) and two.dtype == np.float32
    torch.manual_seed(33)
    expected = torch.rand((1, 1024)).numpy() * 2
    np.testing.assert_array_equal(one, expected)
    np.testing.assert_array_equal(two, np.repeat(expected, 2, axis=0))
    assert not list((fake_bundle / "code").rglob("*.pyc"))


@pytest.mark.parametrize("failure", ["checkpoint", "weights", "missing", "list", "shape", "nan", "empty"])
def test_load_embed_rejects_bad_checkpoint_and_output(fake_bundle: Path, audio: Path, failure: str) -> None:
    if failure in ("checkpoint", "weights", "missing"):
        state = {"model": []} if failure == "checkpoint" else {"model": {"scale": "bad"}}
        torch.save({} if failure == "missing" else state, fake_bundle / "model/checkpoint_best.ckpt")
        with pytest.raises(TypeError, match="^CLEWS checkpoint has no model weights$"):
            clews.load_embed(fake_bundle)
        return
    dim = 8 if failure == "shape" else 1024
    result = failure if failure in ("list", "nan") else "tensor"
    (fake_bundle / "model/configuration.yaml").write_text(
        f"data: {{samplerate: 16000}}\nmodel: {{dim: {dim}, result: {result}}}\n", encoding="utf-8"
    )
    embed = clews.load_embed(fake_bundle)
    if failure == "list":
        with pytest.raises(TypeError, match="^official CLEWS did not return a tensor$"):
            embed(audio, [(0.0, 1.0)])
    elif failure == "empty":
        with pytest.raises(ValueError, match="^empty CLEWS window$"):
            embed(audio, [(1.0, 1.0)])
    else:
        with pytest.raises(ValueError, match="^CLEWS returned an unexpected embedding$"):
            embed(audio, [(0.0, 1.0)])


def test_load_embed_restores_bytecode_on_import_failure(fake_bundle: Path) -> None:
    (fake_bundle / "code/models/clews.py").write_text(
        "raise RuntimeError('broken model')\n", encoding="utf-8"
    )
    previous = sys.dont_write_bytecode
    with pytest.raises(RuntimeError, match="broken model"):
        clews.load_embed(fake_bundle)
    assert sys.dont_write_bytecode is previous


def test_load_embed_rejects_noncallable_model(fake_bundle: Path) -> None:
    (fake_bundle / "code/models/clews.py").write_text("Model = 0\n", encoding="utf-8")
    with pytest.raises(TypeError, match="CLEWS model factory is not callable"):
        clews.load_embed(fake_bundle)


def test_rank_returns_top3_scores_descending(fake_bundle: Path) -> None:
    run = Mock(side_effect=write_window)
    raw = np.zeros((1, 1024), dtype=np.float32)
    raw[0, 0] = 1
    embed = Mock(return_value=raw)
    ranker = clews.ClewsSongRanker(fake_bundle, embed, run=run)
    source = fake_bundle / "source.wav"
    ranked = ranker.rank(source, 4.5)
    assert all(isinstance(item, RankedSong) for item in ranked)
    assert [item.song.song_id for item in ranked] == ["a", "b", "c"]
    assert [item.score for item in ranked] == pytest.approx([1, 0, -1])
    assert [item.song.title for item in ranked] == ["Song a", "Song b", "Song c"]
    command = run.call_args.args[0]
    clip = Path(command[-1])
    assert clip.name == "window.wav" and not clip.exists()
    assert command == [
        "ffmpeg",
        "-nostdin",
        "-v",
        "error",
        "-ss",
        "4.5",
        "-t",
        "20.0",
        "-i",
        str(source),
        "-vn",
        "-ac",
        "1",
        "-ar",
        "22050",
        str(clip),
    ]
    embed.assert_called_once_with(clip, [(0.0, 20.0)])


@pytest.mark.parametrize("failure", ["short", "long", "shape", "nan", "zero"])
def test_rank_returns_empty_for_bad_window_or_vector(fake_bundle: Path, failure: str) -> None:
    duration = {"short": 19.0, "long": 21.0}.get(failure, 20.0)
    run = Mock(side_effect=lambda command: write_window(command, duration))
    raw = np.zeros((1, 8 if failure == "shape" else 1024), dtype=np.float32)
    if failure == "nan":
        raw[0, 0] = np.nan
    embed = Mock(return_value=raw)
    ranker = clews.ClewsSongRanker(fake_bundle, embed, run=run)
    assert ranker.rank(fake_bundle / "source.wav", 0) == []
    assert embed.call_count == (0 if failure in ("short", "long") else 1)


def test_rank_embeds_shorter_valid_window(fake_bundle: Path) -> None:
    embed = Mock(return_value=np.ones((1, 1024), dtype=np.float32))
    ranker = clews.ClewsSongRanker(fake_bundle, embed, run=lambda command: write_window(command, 19.75))
    assert len(ranker.rank(fake_bundle / "source.wav", 0)) == 3
    assert embed.call_args.args[1] == [(0.0, round(19.75 * 22050) / 22050)]


def test_model_id_and_load_suggest_ranker(fake_bundle: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    fake = Mock(return_value=Mock())
    monkeypatch.setattr(clews, "load_embed", fake)
    ranker = clews.load_suggest_ranker(fake_bundle)
    assert isinstance(ranker, clews.ClewsSongRanker)
    assert ranker.model == MODEL_ID
    fake.assert_called_once_with(fake_bundle)


def test_run_ffmpeg_raises_on_failure() -> None:
    with pytest.raises(subprocess.CalledProcessError) as failure:
        clews.run_ffmpeg([sys.executable, "-c", "import sys; sys.exit(3)"])
    assert failure.value.returncode == 3


def test_song_scores_takes_best_reference_per_song() -> None:
    query = np.array([[1, 0], [0, 1]], dtype=np.float32)
    references = np.array([[0.2, 0], [0.9, 0], [0, 0.9], [0.4, 0]], dtype=np.float32)
    ranked = clews.song_scores(query, references, ["b", "b", "a", "c"])
    assert [song_id for song_id, _ in ranked] == ["a", "b", "c"]
    assert [score for _, score in ranked] == pytest.approx([0.9, 0.9, 0.4])


def test_indexed_song_scores_matches_song_scores() -> None:
    rng = np.random.default_rng(140)
    query = clews.normalized(rng.standard_normal((3, 8)).astype(np.float32))
    references = clews.normalized(rng.standard_normal((40, 8)).astype(np.float32))
    ids = np.array(list("abcdefg") * 5 + list("abcde"))
    rng.shuffle(ids)
    references[(ids == "a") | (ids == "b")] = references[0]
    reference_ids = ids.tolist()

    expected = clews.song_scores(query, references, reference_ids)
    assert clews.indexed_song_scores(query, clews.song_index(references, reference_ids)) == expected
    tied_ids = [song_id for song_id, _ in expected if song_id in ("a", "b")]
    assert tied_ids == ["a", "b"]


def test_song_index_sorts_once_by_song_id() -> None:
    references = np.arange(40, dtype=np.float32).reshape(5, 8)
    index = clews.song_index(references, ["c", "a", "b", "a", "c"])

    assert index.song_ids == ("a", "b", "c")
    np.testing.assert_array_equal(index.starts, [0, 2, 3])
    assert index.starts.dtype == np.intp
    np.testing.assert_array_equal(index.references, references[[1, 3, 2, 0, 4]])
