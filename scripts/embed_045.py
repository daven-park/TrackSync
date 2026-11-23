"""Resumable, bounded raw reference/query extraction with immediate temporary audio cleanup."""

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

import httpx
import numpy as np
from assist_037 import decode, write_json
from diagnose_042 import read_json, sha
from prepare_045 import DEFAULT_ROOT, verify_root
from raw_045_adapter import raw_adapter
from review_036 import ReviewPacket

from setlister.pipeline.recognition_eval import chunk_windows


def stem(identity: str) -> str:
    return hashlib.sha256(identity.encode()).hexdigest()[:24]


def verify_part(path: Path, root: Path) -> None:
    metadata = read_json(path.with_suffix(".json"))
    assert sha(path) == metadata["npz_sha256"]
    assert metadata["protocol_sha256"] == sha(root / "protocol.json")
    assert metadata["embedding_code_sha256"] == sha(root / "embedding-code.json")
    with np.load(path, allow_pickle=False) as data:
        raw = data["raw"]
        assert raw.ndim == 2 and raw.shape[1] == 1024 and np.isfinite(raw).all()
        assert np.allclose(np.linalg.norm(raw.astype(np.float64), axis=1), data["norms"], rtol=1e-8)
        assert (data["norms"] > 0).all()


def bind_code(root: Path) -> None:
    code = [Path(__file__).resolve(), Path(__file__).with_name("raw_045_adapter.py")]
    current = {str(p): sha(p) for p in code}
    path = root / "embedding-code.json"
    if path.exists():
        assert read_json(path) == current, "embedding implementation changed"
    else:
        write_json(path, current)
        for p in code:
            shutil.copy2(p, root / "provenance" / p.name)


def query_items(root: Path, split: str) -> list[dict[str, str | float | int]]:
    if split == "test":
        assert (root / "configuration-lock.json").is_file(), "test remains locked before calibration"
        lock = read_json(root / "configuration-lock.json")
        assert lock["protocol_sha256"] == sha(root / "protocol.json")
        assert lock["reference_sha256"] == sha(root / "references.npz")
        assert lock["embedding_code_sha256"] == sha(root / "embedding-code.json")
    packet = ReviewPacket.model_validate_json((root / "inputs/packet.json").read_text(encoding="utf-8"))
    roles = {v.video_id: v.assigned_split for v in packet.payload.videos}
    return [
        {
            "identity": f"{c.video_id}:{c.chapter_index}",
            "video_id": c.video_id,
            "chapter_index": c.chapter_index,
            "start": c.start,
            "end": c.end,
        }
        for c in packet.payload.chapters
        if roles[c.video_id] == split
    ]


def combine(root: Path, items: list[dict[str, str | float | int]]) -> None:
    vectors, norms, ids = [], [], []
    for item in items:
        identity = str(item["identity"])
        path = root / "parts/refs" / f"{stem(identity)}.npz"
        if not path.exists():
            return
        verify_part(path, root)
        with np.load(path, allow_pickle=False) as data:
            vectors.append(data["raw"].copy())
            norms.append(data["norms"].copy())
            ids.extend([identity] * len(data["raw"]))
    assert len(set(ids)) == 405
    all_vectors, all_norms = np.concatenate(vectors), np.concatenate(norms)
    target = root / "references.npz"
    if target.exists():
        with np.load(target, allow_pickle=False) as existing:
            assert np.array_equal(existing["raw"], all_vectors) and existing["ids"].tolist() == ids
    else:
        np.savez_compressed(target, raw=all_vectors, norms=all_norms, ids=np.asarray(ids))
    write_json(
        root / "reference-manifest.json",
        {
            "reference_sha256": sha(target),
            "songs": 405,
            "windows": len(ids),
            "raw_norm_min": float(all_norms.min()),
            "raw_norm_max": float(all_norms.max()),
        },
    )


def run(root: Path, stage: str, split: str, limit: int, max_seconds: float) -> None:
    import soundfile as sf
    import torch

    began_command = time.perf_counter()
    verify_root(root)
    bind_code(root)
    if stage == "refs":
        plan = json.loads((root / "reference-plan.json").read_text(encoding="utf-8"))
        assert len(plan) == 405 and all(p["status"] == "ready" for p in plan)
        items = [{"identity": p["song_id"], "url": p["preview_url"]} for p in plan]
    else:
        items = query_items(root, split)
    folder = root / "parts" / ("refs" if stage == "refs" else split)
    folder.mkdir(parents=True, exist_ok=True)
    pending = []
    for item in items:
        path = folder / f"{stem(item['identity'])}.npz"
        if path.exists():
            verify_part(path, root)
        else:
            pending.append(item)
    if not pending:
        if stage == "refs":
            combine(root, items)
        print(
            json.dumps(
                {"stage": stage, "split": split, "completed": len(items), "total": len(items), "reused": True}
            )
        )
        return
    started = time.perf_counter()
    adapter = raw_adapter(root)
    load_seconds = time.perf_counter() - started
    temporary = (root / "temporary").resolve()
    temporary.mkdir(exist_ok=True)
    assert temporary.is_relative_to(root.resolve())
    model_log = {
        "loaded_at": datetime.now(UTC).isoformat(),
        "model_load_seconds": load_seconds,
        "device": adapter.device,
        "gpu": adapter.gpu,
        "provenance": adapter.provenance,
        "packages": {
            name: importlib.metadata.version(name)
            for name in ("torch", "librosa", "numpy", "soundfile", "nnAudio", "omegaconf", "yt-dlp")
        },
    }
    write_json(root / "provenance" / f"load-{uuid.uuid4().hex}.json", model_log)
    done = failed = 0
    with httpx.Client(timeout=30, follow_redirects=True) as http:
        for item in pending[:limit]:
            if time.perf_counter() - began_command > max_seconds:
                break
            assert shutil.disk_usage(root).free > 500 * 1024**2
            identity = str(item["identity"])
            path = folder / f"{stem(identity)}.npz"
            started = time.perf_counter()
            try:
                with tempfile.TemporaryDirectory(prefix="clip-", dir=temporary) as work:
                    workspace = Path(work).resolve()
                    assert workspace.is_relative_to(temporary)
                    wav = workspace / "decoded.wav"
                    download_start = time.perf_counter()
                    if stage == "refs":
                        source = workspace / "preview"
                        with http.stream("GET", item["url"]) as response:
                            response.raise_for_status()
                            with source.open("wb") as output:
                                for chunk in response.iter_bytes():
                                    output.write(chunk)
                        url = str(item["url"])
                    else:
                        url = f"https://www.youtube.com/watch?v={item['video_id']}"
                        logs = root / "download-logs"
                        logs.mkdir(exist_ok=True)
                        command = [
                            sys.executable,
                            "-m",
                            "yt_dlp",
                            "--no-playlist",
                            "--no-progress",
                            "--js-runtimes",
                            "node",
                            "--socket-timeout",
                            "20",
                            "--retries",
                            "2",
                            "--fragment-retries",
                            "2",
                            "-f",
                            "bestaudio",
                            "--download-sections",
                            f"*{item['start']}-{item['end']}",
                            "--force-keyframes-at-cuts",
                            "-o",
                            str(workspace / "section.%(ext)s"),
                            url,
                        ]
                        with (logs / f"{stem(identity)}-{uuid.uuid4().hex}.log").open("wb") as log:
                            subprocess.run(
                                command, stdout=log, stderr=subprocess.STDOUT, timeout=420, check=True
                            )
                        sources = [
                            p
                            for p in workspace.iterdir()
                            if p.suffix in (".webm", ".m4a", ".mp4", ".opus", ".ogg", ".mp3")
                        ]
                        assert len(sources) == 1, "download must produce one section"
                        source = sources[0]
                    source_sha = sha(source)
                    download_seconds = time.perf_counter() - download_start
                    decode_start = time.perf_counter()
                    if stage == "refs":
                        from setlister.pipeline.build_catalog_index import decode_to_wav

                        decode_to_wav(source, wav)
                    else:
                        decode(source, wav, 0, 20, 22050)
                    decoded_sha = sha(wav)
                    duration = sf.info(wav).duration
                    assert stage == "refs" or 19.5 <= duration <= 20.05, (
                        f"unexpected section duration {duration}"
                    )
                    decode_seconds = time.perf_counter() - decode_start
                    windows = (
                        chunk_windows(duration, window=20, hop=10)
                        if stage == "refs"
                        else [(0, min(20.0, duration))]
                    )
                    torch.cuda.synchronize()
                    embedding_start = time.perf_counter()
                    raw = adapter.embed(wav, windows)
                    torch.cuda.synchronize()
                    embedding_seconds = time.perf_counter() - embedding_start
                    norms = np.linalg.norm(raw.astype(np.float64), axis=1)
                    assert np.isfinite(norms).all() and (norms > 0).all()
                np.savez_compressed(path, raw=raw, norms=norms, windows=np.asarray(windows))
                write_json(
                    path.with_suffix(".json"),
                    {
                        "identity": identity,
                        "stage": stage,
                        "split": split if stage != "refs" else "reference",
                        "source_url": url,
                        "requested_window": item if stage != "refs" else None,
                        "source_sha256": source_sha,
                        "decoded_sha256": decoded_sha,
                        "decoded_duration": duration,
                        "download_seconds": download_seconds,
                        "decode_seconds": decode_seconds,
                        "feature_and_embedding_seconds": embedding_seconds,
                        "total_seconds": time.perf_counter() - started,
                        "windows": windows,
                        "npz_sha256": sha(path),
                        "raw_audio_retained": False,
                        "protocol_sha256": sha(root / "protocol.json"),
                        "embedding_code_sha256": sha(root / "embedding-code.json"),
                    },
                )
                verify_part(path, root)
                done += 1
                print(
                    json.dumps(
                        {
                            "identity": identity,
                            "done_this_command": done,
                            "seconds": round(time.perf_counter() - started, 2),
                            "norm_min": float(norms.min()),
                            "norm_max": float(norms.max()),
                        }
                    ),
                    flush=True,
                )
            except Exception as error:
                failed += 1
                errors = root / "errors"
                errors.mkdir(exist_ok=True)
                write_json(
                    errors / f"{stem(identity)}-{uuid.uuid4().hex}.json",
                    {
                        "identity": identity,
                        "stage": stage,
                        "error": f"{type(error).__name__}: {error}",
                        "elapsed_seconds": time.perf_counter() - started,
                        "raw_audio_retained": False,
                    },
                )
                print(json.dumps({"identity": identity, "failed": str(error)}), flush=True)
    assert not list(temporary.iterdir()), "temporary audio cleanup failed"
    if stage == "refs":
        combine(root, items)
    print(
        json.dumps(
            {
                "stage": stage,
                "done_this_command": done,
                "failed_this_command": failed,
                "completed": len(items) - len(pending) + done,
                "total": len(items),
            }
        ),
        flush=True,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=DEFAULT_ROOT)
    parser.add_argument("--stage", choices=["refs", "queries"], required=True)
    parser.add_argument("--split", choices=["calibration", "test"], default="calibration")
    parser.add_argument("--limit", type=int, default=80)
    parser.add_argument("--max-seconds", type=float, default=480)
    options = parser.parse_args()
    assert options.limit > 0 and 0 < options.max_seconds <= 480
    run(options.root, options.stage, options.split, options.limit, options.max_seconds)
