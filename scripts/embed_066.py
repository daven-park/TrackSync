"""Bounded Music expansion references with terminal failure records and immutable source windows."""

from __future__ import annotations

import argparse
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
from audit_049 import Document, read, write_once
from prepare_058 import sha
from prepare_066 import ROOT as DEFAULT_ROOT
from prepare_066 import bind_execution, verify
from raw_045_adapter import raw_adapter


def verify_part(root: Path, item: Document) -> None:
    path = root / "parts" / (item["song_id"] + ".npz")
    metadata = read(path.with_suffix(".json"))
    assert sha(path) == metadata["npz_sha256"]
    assert metadata["execution_lock_sha256"] == sha(root / "execution-lock.json")
    assert metadata["source_plan_sha256"] == sha(root / "source-plan.json")
    assert metadata["source"] == item and metadata["raw_audio_retained"] is False
    assert len(metadata["sections"]) == 2
    for section, window in zip(metadata["sections"], item["windows"], strict=True):
        assert section["requested_window"] == window and 19.5 <= section["decoded_duration"] <= 20.05
    with np.load(path, allow_pickle=False) as part:
        raw = part["raw"]
        assert raw.dtype == np.float32 and raw.shape == (2, 1024) and np.isfinite(raw).all()
        assert np.array_equal(part["windows"], np.asarray(item["windows"]))
        norms = np.linalg.norm(raw.astype(np.float64), axis=1)
        assert np.array_equal(norms, part["norms"]) and (norms > 0).all()


def pending_sources(root: Path, plan: list[Document]) -> list[Document]:
    failed = {read(path)["song_id"] for path in (root / "errors").glob("*.json")}
    pending = []
    for item in plan:
        if item["status"] != "ready":
            continue
        path = root / "parts" / (item["song_id"] + ".npz")
        if path.exists():
            verify_part(root, item)
        elif item["song_id"] not in failed:
            pending.append(item)
    return pending


def run(root: Path, limit: int = 1, max_seconds: float = 480) -> Document:
    assert 1 <= limit <= 1 and 0 < max_seconds <= 480
    verify(root)
    bind_execution(root)
    plan = read(root / "source-plan.json")["sources"]
    folder = root / "parts"
    folder.mkdir(exist_ok=True)
    pending = pending_sources(root, plan)
    if not pending:
        return {"reused": True, "model_loaded": False, "done": 0, "failed": 0, "pending": 0}
    assert shutil.disk_usage(root).free >= 500 * 1024**2
    assert shutil.disk_usage(Path.cwd().anchor).free >= 500 * 1024**2
    import soundfile as sf
    import torch

    started_command = time.perf_counter()
    adapter = raw_adapter(root)
    model_load_seconds = time.perf_counter() - started_command
    write_once(
        root / "provenance" / ("load-" + uuid.uuid4().hex + ".json"),
        {
            "loaded_at": datetime.now(UTC).isoformat(),
            "model_load_seconds": model_load_seconds,
            "device": adapter.device,
            "gpu": adapter.gpu,
            "provenance": adapter.provenance,
            "packages": {
                name: importlib.metadata.version(name)
                for name in ("torch", "librosa", "numpy", "soundfile", "nnAudio", "omegaconf", "yt-dlp")
            },
            "execution_lock_sha256": sha(root / "execution-lock.json"),
        },
    )
    temporary = root / "temporary"
    temporary.mkdir(exist_ok=True)
    logs = root / "download-logs"
    logs.mkdir(exist_ok=True)
    done = failed = 0
    for item in pending[:limit]:
        if time.perf_counter() - started_command >= max_seconds:
            break
        began = time.perf_counter()
        identity = item["song_id"]
        path = folder / (identity + ".npz")
        try:
            sections, vectors = [], []
            with tempfile.TemporaryDirectory(prefix=identity + "-", dir=temporary) as work:
                workspace = Path(work).resolve()
                assert workspace.is_relative_to(temporary.resolve())
                for index, window in enumerate(item["windows"]):
                    if time.perf_counter() - started_command > max_seconds - 210:
                        raise TimeoutError("bounded source deadline reached; no alternate source")
                    log_path = logs / f"{identity}-{index}-{uuid.uuid4().hex}.log"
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
                        f"*{window[0]}-{window[1]}",
                        "--force-keyframes-at-cuts",
                        "-o",
                        str(workspace / f"section{index}.%(ext)s"),
                        item["music_url"],
                    ]
                    download_start = time.perf_counter()
                    with log_path.open("xb") as log:
                        subprocess.run(command, stdout=log, stderr=subprocess.STDOUT, timeout=150, check=True)
                    sources = [
                        p
                        for p in workspace.glob(f"section{index}.*")
                        if p.suffix in (".webm", ".m4a", ".mp4", ".opus", ".ogg", ".mp3")
                    ]
                    assert len(sources) == 1, "one downloaded section required"
                    source = sources[0]
                    download_seconds = time.perf_counter() - download_start
                    wav = workspace / f"decoded{index}.wav"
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
                    decode_log = log_path.with_suffix(".decode.log")
                    with decode_log.open("xb") as stream:
                        stream.write(decoded.stderr)
                    duration = sf.info(wav).duration
                    assert 19.5 <= duration <= 20.05, f"unexpected decoded section duration: {duration}"
                    decode_seconds = time.perf_counter() - decode_start
                    torch.cuda.synchronize()
                    embed_start = time.perf_counter()
                    vector = adapter.embed(wav, [(0.0, min(20.0, duration))])
                    torch.cuda.synchronize()
                    embedding_seconds = time.perf_counter() - embed_start
                    assert vector.dtype == np.float32 and vector.shape == (1, 1024)
                    assert np.isfinite(vector).all() and np.linalg.norm(vector.astype(np.float64)) > 0
                    vectors.append(vector)
                    sections.append(
                        {
                            "requested_window": window,
                            "download_sha256": sha(source),
                            "decoded_sha256": sha(wav),
                            "decoded_duration": duration,
                            "local_embedding_window": [0.0, min(20.0, duration)],
                            "download_seconds": download_seconds,
                            "decode_seconds": decode_seconds,
                            "feature_and_embedding_seconds": embedding_seconds,
                            "download_log": log_path.relative_to(root).as_posix(),
                            "download_log_sha256": sha(log_path),
                            "decode_log": decode_log.relative_to(root).as_posix(),
                            "decode_log_sha256": sha(decode_log),
                        }
                    )
            raw = np.concatenate(vectors)
            np.savez_compressed(
                path,
                raw=raw,
                norms=np.linalg.norm(raw.astype(np.float64), axis=1),
                windows=np.asarray(item["windows"]),
            )
            write_once(
                path.with_suffix(".json"),
                {
                    "source": item,
                    "npz_sha256": sha(path),
                    "sections": sections,
                    "raw_audio_retained": False,
                    "model_training": False,
                    "new_query_inferences": 0,
                    "execution_lock_sha256": sha(root / "execution-lock.json"),
                    "source_plan_sha256": sha(root / "source-plan.json"),
                    "finished_at": datetime.now(UTC).isoformat(),
                    "total_seconds": time.perf_counter() - began,
                },
            )
            verify_part(root, item)
            done += 1
            print(json.dumps({"song_id": identity, "done": True, "vectors": 2}), flush=True)
        except (OSError, ValueError, AssertionError, RuntimeError, subprocess.SubprocessError) as error:
            failed += 1
            errors = root / "errors"
            errors.mkdir(exist_ok=True)
            write_once(
                errors / (identity + "-" + uuid.uuid4().hex + ".json"),
                {
                    "song_id": identity,
                    "type": type(error).__name__,
                    "error": str(error),
                    "at": datetime.now(UTC).isoformat(),
                    "total_seconds": time.perf_counter() - began,
                    "execution_lock_sha256": sha(root / "execution-lock.json"),
                    "alternate_source_used": False,
                },
            )
            print(json.dumps({"song_id": identity, "failed": True, "error": str(error)}), flush=True)
    assert not list(temporary.rglob("*")), "temporary audio remains"
    return {
        "done": done,
        "failed": failed,
        "pending": len(pending) - done - failed,
        "model_loaded": True,
        "new_query_inferences": 0,
        "raw_audio_retained": False,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=DEFAULT_ROOT)
    parser.add_argument("--limit", type=int, default=1)
    parser.add_argument("--max-seconds", type=float, default=480)
    arguments = parser.parse_args()
    result = run(arguments.root, arguments.limit, arguments.max_seconds)
    print(json.dumps(result), flush=True)
    raise SystemExit(1 if result["failed"] else 0)
