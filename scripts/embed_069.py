"""Bounded fresh-query inference with terminal failures and private immutable predictions."""

from __future__ import annotations

import argparse
import hashlib
import importlib.metadata
import json
import shutil
import subprocess
import sys
import tempfile
import time
import uuid
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import numpy.typing as npt
from audit_049 import Document, read, write_once
from prepare_058 import sha
from prepare_069 import ROOT, verify
from raw_045_adapter import raw_adapter
from spike_033 import normalized

from setlister.pipeline.recognition_eval import song_scores


def key(identity: str) -> str:
    return hashlib.sha256(identity.encode()).hexdigest()[:24]


def score(
    query: npt.NDArray[np.float32],
    reference: npt.NDArray[np.float32],
    ids: list[str],
    threshold: float,
) -> Document:
    assert query.shape == (1, reference.shape[1]) and np.isfinite(query).all()
    ranked = song_scores(normalized(query), normalized(reference), ids)
    assert ranked
    return {
        "predicted_song_id": ranked[0][0],
        "score": ranked[0][1],
        "accepted": ranked[0][1] >= threshold,
        "ranking": [list(row) for row in ranked],
        "threshold": threshold,
    }


def pending_items(root: Path, frame: list[Document]) -> list[Document]:
    pending = []
    for item in frame:
        path = root / "private/results" / (key(item["identity"]) + ".json")
        part = root / "private/parts" / (key(item["identity"]) + ".npz")
        if not path.exists():
            assert not part.exists(), "orphan vector must not be silently retried"
            pending.append(item)
            continue
        result = read(path)
        assert result["item"] == item and result["execution_sha256"] == sha(root / "execution-lock.json")
        assert result["status"] in ("success", "failed") and not result["alternate_source_used"]
        if result["status"] == "success":
            assert sha(part) == result["npz_sha256"]
            with np.load(part, allow_pickle=False) as data:
                raw = data["raw"]
                assert raw.dtype == np.float32 and raw.shape == (1, 1024) and np.isfinite(raw).all()
                assert np.array_equal(np.linalg.norm(raw.astype(np.float64), axis=1), data["norms"])
                assert (data["norms"] > 0).all()
    return pending


def bind(root: Path) -> None:
    assert read(root / "frame-lock.json")["input_manifest_sha256"] == sha(root / "manifest.json")
    plan = read(root / "model-plan.json")
    for name in ("checkpoint", "configuration"):
        assert sha(Path(plan[name])) == plan[name + "_sha256"]
    assert all(sha(Path(name)) == value for name, value in plan["official_files"].items())
    code = [
        Path(__file__),
        Path("scripts/raw_045_adapter.py"),
        Path("scripts/spike_033.py"),
        Path("src/setlister/pipeline/recognition_eval.py"),
    ]
    current = {
        "frame_lock_sha256": sha(root / "frame-lock.json"),
        "code": {str(path.resolve()): sha(path) for path in code},
        "packages": {
            name: importlib.metadata.version(name)
            for name in ("torch", "numpy", "librosa", "soundfile", "yt-dlp", "nnAudio", "omegaconf")
        },
    }
    path = root / "execution-lock.json"
    if path.exists():
        assert read(path) == current, "execution environment changed"
    else:
        write_once(path, current)
        folder = root / "provenance"
        folder.mkdir(exist_ok=True)
        for source in code:
            shutil.copy2(source, folder / source.name)


def run(root: Path = ROOT, limit: int = 4, max_seconds: float = 480) -> Document:
    assert 1 <= limit <= 4 and 220 <= max_seconds <= 480
    started = time.perf_counter()
    frame = verify(root)
    assert not frame["synthetic"], "synthetic frame must never use real model/audio"
    bind(root)
    for name in ("private/results", "private/parts", "download-logs", "temporary", "provenance"):
        (root / name).mkdir(parents=True, exist_ok=True)
    pending = pending_items(root, frame["windows"])
    if not pending:
        return {"reused": True, "pending": 0, "model_loaded": False}
    assert shutil.disk_usage(root).free >= 500 * 1024**2
    assert shutil.disk_usage(Path.cwd().anchor).free >= 500 * 1024**2
    import soundfile as sf
    import torch

    with np.load(root / "references.npz", allow_pickle=False) as data:
        reference, ids = data["raw"].copy(), data["ids"].tolist()
    assert reference.shape == (816, 1024) and len(set(ids)) == 408
    threshold = read(root / "condition.json")["threshold"]
    began = time.perf_counter()
    adapter = raw_adapter(root)
    load_seconds = time.perf_counter() - began
    write_once(
        root / "provenance" / ("load-" + uuid.uuid4().hex + ".json"),
        {
            "at": datetime.now(UTC).isoformat(),
            "seconds": load_seconds,
            "device": adapter.device,
            "gpu": adapter.gpu,
            "execution_sha256": sha(root / "execution-lock.json"),
        },
    )
    done = failed = 0
    for item in pending[:limit]:
        if time.perf_counter() - started > max_seconds - 210:
            break
        began = time.perf_counter()
        identity = item["identity"]
        stem = key(identity)
        log = root / "download-logs" / (stem + ".log")
        result = {
            "item": item,
            "execution_sha256": sha(root / "execution-lock.json"),
            "alternate_source_used": False,
            "raw_audio_retained": False,
            "model_training": False,
        }
        try:
            with tempfile.TemporaryDirectory(prefix=stem + "-", dir=root / "temporary") as work:
                workspace = Path(work).resolve()
                assert workspace.is_relative_to((root / "temporary").resolve())
                command = [
                    sys.executable,
                    "-m",
                    "yt_dlp",
                    "--ignore-config",
                    "--no-cache-dir",
                    "--no-playlist",
                    "--no-progress",
                    "--js-runtimes",
                    "node",
                    "--socket-timeout",
                    "15",
                    "--retries",
                    "1",
                    "--fragment-retries",
                    "1",
                    "-f",
                    "bestaudio",
                    "--download-sections",
                    f"*{item['start']}-{item['end']}",
                    "--force-keyframes-at-cuts",
                    "-o",
                    str(workspace / "section.%(ext)s"),
                    "https://www.youtube.com/watch?v=" + item["video_id"],
                ]
                download_start = time.perf_counter()
                with log.open("xb") as stream:
                    subprocess.run(command, stdout=stream, stderr=subprocess.STDOUT, timeout=150, check=True)
                sources = [
                    p
                    for p in workspace.glob("section.*")
                    if p.suffix in (".webm", ".m4a", ".mp4", ".opus", ".ogg", ".mp3")
                ]
                assert len(sources) == 1
                source = sources[0]
                result["download_seconds"] = time.perf_counter() - download_start
                result["download_sha256"] = sha(source)
                wav = workspace / "decoded.wav"
                decode_start = time.perf_counter()
                decoded = subprocess.run(
                    [
                        "ffmpeg",
                        "-y",
                        "-v",
                        "error",
                        "-ss",
                        "0",
                        "-t",
                        "20",
                        "-i",
                        str(source),
                        "-ac",
                        "1",
                        "-ar",
                        "22050",
                        str(wav),
                    ],
                    capture_output=True,
                    timeout=40,
                    check=True,
                )
                log.with_suffix(".decode.log").write_bytes(decoded.stderr)
                duration = sf.info(wav).duration
                assert 19.5 <= duration <= 20.05, f"unexpected duration {duration}"
                result.update(
                    {
                        "decoded_duration": duration,
                        "decoded_sha256": sha(wav),
                        "decode_seconds": time.perf_counter() - decode_start,
                    }
                )
                torch.cuda.synchronize()
                embedded = time.perf_counter()
                raw = adapter.embed(wav, [(0.0, min(20.0, duration))])
                torch.cuda.synchronize()
                result["feature_and_embedding_seconds"] = time.perf_counter() - embedded
                assert raw.dtype == np.float32 and raw.shape == (1, 1024) and np.isfinite(raw).all()
                norms = np.linalg.norm(raw.astype(np.float64), axis=1)
                assert (norms > 0).all()
                ranking = score(raw, reference, ids, threshold)
                path = root / "private/parts" / (stem + ".npz")
                np.savez_compressed(path, raw=raw, norms=norms)
                result.update({"status": "success", "npz_sha256": sha(path), **ranking})
            done += 1
        except (OSError, ValueError, AssertionError, RuntimeError, subprocess.SubprocessError) as error:
            result.update({"status": "failed", "error": str(error), "error_type": type(error).__name__})
            failed += 1
        result.update(
            {
                "finished_at": datetime.now(UTC).isoformat(),
                "total_seconds": time.perf_counter() - began,
                "download_log_sha256": sha(log) if log.exists() else None,
            }
        )
        write_once(root / "private/results" / (stem + ".json"), result)
        assert not list((root / "temporary").rglob("*"))
        print(
            json.dumps(
                {"identity": identity, "status": result["status"], "seconds": result["total_seconds"]}
            ),
            flush=True,
        )
    remaining = pending_items(root, frame["windows"])
    if not remaining:
        paths = sorted((root / "private/results").glob("*.json")) + sorted(
            (root / "private/parts").glob("*.npz")
        )
        write_once(
            root / "inference-receipt.json",
            {
                "execution_sha256": sha(root / "execution-lock.json"),
                "results": {p.relative_to(root).as_posix(): sha(p) for p in paths},
                "frame_count": len(frame["windows"]),
                "raw_audio_retained": False,
            },
        )
    return {
        "done": done,
        "failed": failed,
        "pending": len(remaining),
        "model_loaded": True,
        "raw_audio_retained": False,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--limit", type=int, default=4)
    parser.add_argument("--max-seconds", type=float, default=480)
    options = parser.parse_args()
    print(json.dumps(run(limit=options.limit, max_seconds=options.max_seconds)), flush=True)
