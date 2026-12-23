import json
import wave
from math import hypot
from pathlib import Path
from types import ModuleType, SimpleNamespace
from typing import Literal
from unittest.mock import Mock

import numpy as np
import pytest

from setlister.recognition.candidates import RankedSong

pytestmark = pytest.mark.unit


@pytest.fixture
def local_module(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[1] / "scripts"))
    import local_recognition

    return local_recognition


def test_frozen_recognizer(local_module, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    np.savez(
        tmp_path / "references.npz",
        raw=np.array([[0.0, -1.0], [2.0, 0.0], [1.0, 0.0]], dtype=np.float32),
        ids=["a", "b", "a"],
    )
    entries = [
        {
            "song_id": key,
            "title": f"Song {key}",
            "artist": "Artist",
            "itunes_track_id": index,
            "duration_seconds": 180,
            "origin": "seed",
        }
        for index, key in enumerate(("a", "b"))
    ]
    (tmp_path / "catalog.json").write_text(json.dumps({"entries": entries}), encoding="utf-8")

    def ffmpeg(command: list[str], **options: object) -> None:
        assert options["check"] is True
        assert options["timeout"] == 40
        assert command[command.index("-ss") + 1] == "4.5"
        assert command[command.index("-t") + 1] == "20.0"
        with wave.open(command[-1], "wb") as audio:
            audio.setparams((1, 2, 22050, 0, "NONE", "not compressed"))
            audio.writeframes(bytes(20 * 22050 * 2))

    monkeypatch.setattr(local_module.subprocess, "run", ffmpeg)
    vectors = [np.array([vector], dtype=np.float32) for vector in ([1, 0], [0, 1], [0, 0], [np.nan, 1])]
    embed = Mock(side_effect=vectors)
    recognize = local_module.make_recognizer(tmp_path, embed)

    assert recognize(tmp_path / "source.wav", 4.5) == ("Song a", "Artist")
    assert [recognize(tmp_path / "source.wav", 4.5) for _ in range(3)] == [None, None, None]
    assert all(call.args[1] == [(0.0, 20.0)] and not call.args[0].exists() for call in embed.call_args_list)


def test_experiment_directory(local_module, tmp_path: Path) -> None:
    from filelock import Timeout

    with pytest.raises(ValueError, match="dedicated"), local_module.experiment_directory(tmp_path):
        pytest.fail("Existing unrelated directory was opened")
    run_dir = tmp_path / "experiment"
    with local_module.experiment_directory(run_dir) as actual:
        assert actual == run_dir
        with pytest.raises(Timeout), local_module.experiment_directory(run_dir):
            pytest.fail("A second process could use the same workspace")
    with local_module.experiment_directory(run_dir) as actual:
        assert actual == run_dir


def test_frozen_recommender(local_module, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    entries = [
        {
            "song_id": f"song-{index}",
            "title": f"곡 {index}",
            "artist": "Performer",
            "itunes_track_id": index,
            "duration_seconds": 180,
            "origin": "seed",
        }
        for index in range(4)
    ]
    (tmp_path / "catalog.json").write_text(json.dumps({"entries": entries}), encoding="utf-8")
    np.savez(
        tmp_path / "references.npz",
        ids=["song-3", "song-2", "song-1", "song-0", "song-0"],
        raw=np.array([[0, -1], [0, 1], [0.1, 1], [0.2, 1], [-1, 0]], dtype=np.float32),
    )

    def ffmpeg(command: list[str], **options: object) -> None:
        with wave.open(command[-1], "wb") as audio:
            audio.setparams((1, 2, 22050, 0, "NONE", "not compressed"))
            audio.writeframes(bytes(20 * 22050 * 2))

    monkeypatch.setattr(local_module.subprocess, "run", ffmpeg)
    embed = Mock(return_value=np.array([[1, 0]], dtype=np.float32))
    recommend = local_module.make_recommender(tmp_path, embed)
    audio = tmp_path / "source.wav"
    assert [song.song_id for song in recommend(audio, 0)] == ["song-0", "song-1", "song-2"]
    assert local_module.make_recognizer(tmp_path, embed)(audio, 0) is None


@pytest.fixture
def suggestion_bundle(tmp_path: Path) -> Path:
    entries = [
        {
            "song_id": f"song-{index}",
            "title": f"곡 {index}",
            "artist": "Performer",
            "itunes_track_id": index,
            "duration_seconds": 180,
            "origin": "seed",
        }
        for index in range(4)
    ]
    (tmp_path / "catalog.json").write_text(json.dumps({"entries": entries}), encoding="utf-8")
    np.savez(
        tmp_path / "references.npz",
        ids=["song-3", "song-2", "song-1", "song-0", "song-0"],
        raw=np.array([[0, -1], [0, 1], [0.1, 1], [0.2, 1], [-1, 0]], dtype=np.float32),
    )
    return tmp_path


def test_bundle_song_ranker_returns_ranked_songs(
    local_module: ModuleType, suggestion_bundle: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    durations = iter((20, 19, 21))

    def ffmpeg(command: list[str], **options: object) -> None:
        with wave.open(command[-1], "wb") as audio:
            audio.setparams((1, 2, 22050, 0, "NONE", "not compressed"))
            audio.writeframes(bytes(next(durations) * 22050 * 2))

    monkeypatch.setattr(local_module.subprocess, "run", ffmpeg)
    embed = Mock(return_value=np.array([[1, 0]], dtype=np.float32))
    ranker = local_module.BundleSongRanker(suggestion_bundle, embed)
    audio = suggestion_bundle / "source.wav"

    assert ranker.model == "clews_raw@045"
    ranked = ranker.rank(audio, 0)
    assert all(isinstance(result, RankedSong) for result in ranked)
    assert [result.song.song_id for result in ranked] == ["song-0", "song-1", "song-2"]
    expected_scores = [0.2 / hypot(0.2, 1), 0.1 / hypot(0.1, 1), 0.0]
    assert [result.score for result in ranked] == pytest.approx(expected_scores)
    assert ranker.rank(audio, 0) == []
    assert ranker.rank(audio, 0) == []
    assert embed.call_count == 1


def test_load_suggest_ranker_requests_cpu_embed(
    local_module: ModuleType, suggestion_bundle: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    load_embed = Mock(return_value=Mock())
    monkeypatch.setattr(local_module, "load_embed", load_embed)

    assert isinstance(local_module.load_suggest_ranker(suggestion_bundle), local_module.BundleSongRanker)
    load_embed.assert_called_once_with(suggestion_bundle, device="cpu")


@pytest.mark.parametrize("requested_device", [None, "cpu"])
def test_load_embed_forwards_device_to_raw_adapter(
    local_module: ModuleType,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    requested_device: Literal["cpu"] | None,
) -> None:
    import raw_045_adapter

    embed = Mock()
    raw_adapter = Mock(return_value=SimpleNamespace(embed=embed))
    monkeypatch.setattr(raw_045_adapter, "raw_adapter", raw_adapter)

    if requested_device is None:
        assert local_module.load_embed(tmp_path) is embed
    else:
        assert local_module.load_embed(tmp_path, device=requested_device) is embed

    raw_adapter.assert_called_once()
    assert raw_adapter.call_args.kwargs == {"device": requested_device or "cuda"}
