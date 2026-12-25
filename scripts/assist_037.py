"""Resumable PANNs + CLEWS/CQTNet drafts for exception-first assisted review."""

from __future__ import annotations

import argparse
import hashlib
import importlib.metadata
import json
import math
import os
import subprocess
import sys
import tempfile
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Literal

import numpy as np
import numpy.typing as npt
from mlflow_endpoint import DEV_MLFLOW_URI
from pydantic import BaseModel, ConfigDict, JsonValue
from review_036 import ReviewPacket, payload_sha

from setlister.catalog.models import CatalogEntry
from setlister.pipeline.assisted_review import (
    AuditWindow,
    DraftCandidate,
    TriageResult,
    audit_windows,
    triage,
)
from setlister.pipeline.label_review import ReviewChapter
from setlister.pipeline.recognition_eval import chunk_windows, song_scores
from setlister.pipeline.review_catalog import CatalogAddition, catalog_version
from setlister.pipeline.review_youtube import YoutubeAddition, youtube_catalog_version

ROOT = Path(__file__).resolve().parent.parent
MODEL_ROOT = ROOT / "data/spike-033/models"
VECTOR_ROOT = ROOT / "data/spike-033/vectors"
CHECKPOINT = MODEL_ROOT / "panns/Cnn14_DecisionLevelMax.pth"
PUBLISHER_MD5 = "70539c43c18b6a289b3199c503a82c5a"
PRIMARY_THRESHOLD = 0.6362808346748352


class AssistVideo(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    video_id: str
    title: str
    duration: float
    url: str


class AssistConfig(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    schema_version: Literal[37] = 37
    dataset_role: Literal["assisted_review"] = "assisted_review"
    eligible_for_independent_test: Literal[False] = False
    synthetic: bool = False
    source_packet_sha256: str
    videos: list[AssistVideo]
    chapters: list[ReviewChapter]
    catalog: list[CatalogEntry]
    audit: list[AuditWindow]
    input_hashes: dict[str, str]
    threshold: float = PRIMARY_THRESHOLD
    margin_threshold: float = 0.05
    window_agreement: float = 0.7
    chunk_seconds: int = 600
    seed: int = 37


class DraftRecord(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    candidate: DraftCandidate
    triage: TriageResult
    preview_start: float
    preview_end: float
    top5: list[tuple[str, float]]
    secondary_top5: list[tuple[str, float]]
    query_windows: int
    elapsed_seconds: float
    model_inference_executed: Literal[True] = True
    human_confirmed: Literal[False] = False


def digest(path: Path, algorithm: str = "sha256") -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, algorithm).hexdigest()


def write_json(path: Path, value: JsonValue) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + f".{os.getpid()}.tmp")
    temporary.write_text(
        json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n"
    )
    os.replace(temporary, path)


def load_config(root: Path) -> AssistConfig:
    return AssistConfig.model_validate_json((root / "config.json").read_text(encoding="utf-8"))


def job_path(root: Path, video_id: str) -> Path:
    assert video_id in {video.video_id for video in load_config(root).videos}
    return root / "jobs" / f"{video_id}.json"


def update_job(root: Path, video_id: str, **changes: JsonValue) -> None:
    path = job_path(root, video_id)
    current = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {"video_id": video_id}
    current.update(changes)
    current["updated_at"] = datetime.now(UTC).isoformat()
    write_json(path, current)


def initialize(root: Path, packet_path: Path) -> None:
    packet = ReviewPacket.model_validate_json(packet_path.read_text(encoding="utf-8"))
    assert packet.packet_sha256 == payload_sha(packet.payload)
    assert digest(CHECKPOINT, "md5") == PUBLISHER_MD5
    paths = {
        "source_packet": packet_path,
        "panns_checkpoint": CHECKPOINT,
        "collector": Path(__file__),
        "triage_code": ROOT / "src/setlister/pipeline/assisted_review.py",
        "panns_labels": MODEL_ROOT / "panns/class_labels_indices.csv",
        "adapter_code": ROOT / "scripts/spike_033.py",
        "frame_mapping": ROOT / "src/setlister/segmentation/audioset.py",
        "segment_rules": ROOT / "src/setlister/segmentation/spans.py",
    }
    for model in ("clews", "cqtnet"):
        paths[f"{model}_refs"] = VECTOR_ROOT / model / "w20h10/refs.npz"
        paths[f"{model}_state"] = VECTOR_ROOT / model / "w20h10/state.json"
        paths[f"{model}_checkpoint"] = MODEL_ROOT / model / f"dvi-{model}/checkpoint_best.ckpt"
    videos = [
        AssistVideo(
            video_id=video.video_id,
            title=video.title,
            url=video.url,
            duration=max(
                chapter.end for chapter in packet.payload.chapters if chapter.video_id == video.video_id
            ),
        )
        for video in packet.payload.videos
    ]
    config = AssistConfig(
        synthetic=packet.payload.synthetic,
        source_packet_sha256=packet.packet_sha256,
        videos=videos,
        chapters=packet.payload.chapters,
        catalog=packet.payload.catalog,
        audit=[window for video in videos for window in audit_windows(video.video_id, video.duration)],
        input_hashes={name: digest(path) for name, path in paths.items()},
    )
    path = root / "config.json"
    if path.exists():
        previous = load_config(root)
        # Executable source can evolve while a resume continues; actual per-command code is logged separately.
        old = previous.model_dump(mode="json")
        new = config.model_dump(mode="json")
        for key in ("collector", "triage_code"):
            old["input_hashes"].pop(key)
            new["input_hashes"].pop(key)
        if old != new:
            raise ValueError("existing assisted inputs/settings differ; use a new workspace")
    else:
        write_json(path, config.model_dump(mode="json"))
        write_json(root / "source-packet.json", packet.model_dump(mode="json"))
    for name in ("audio", "frames", "segments", "candidates", "vectors", "jobs", "temporary", "receipts"):
        (root / name).mkdir(exist_ok=True)
    print(
        json.dumps(
            {
                "videos": len(videos),
                "chapters": len(config.chapters),
                "audit_windows": len(config.audit),
                "dataset_role": "assisted_review",
                "root": str(root),
            }
        ),
        flush=True,
    )


def video_for(root: Path, video_id: str) -> AssistVideo:
    return next(video for video in load_config(root).videos if video.video_id == video_id)


def audio_path(root: Path, video_id: str) -> Path | None:
    allowed = {".webm", ".m4a", ".opus", ".ogg", ".mp4", ".mp3", ".wav"}
    return next(
        (path for path in (root / "audio").glob(video_id + ".*") if path.suffix.lower() in allowed), None
    )


def download(root: Path, video_id: str) -> None:
    video = video_for(root, video_id)
    previous_path = job_path(root, video_id)
    previous_sha = (
        json.loads(previous_path.read_text(encoding="utf-8")).get("audio_sha256")
        if previous_path.exists()
        else None
    )
    update_job(root, video_id, download_status="running", error=None)
    source = audio_path(root, video_id)
    if source is None:
        subprocess.run(
            [
                sys.executable,
                "-m",
                "yt_dlp",
                "--js-runtimes",
                "node",
                "--no-progress",
                "--socket-timeout",
                "30",
                "--retries",
                "2",
                "--fragment-retries",
                "2",
                "-f",
                "bestaudio",
                "-o",
                str(root / "audio/%(id)s.%(ext)s"),
                video.url,
            ],
            check=True,
            timeout=540,
        )
        source = audio_path(root, video_id)
    if source is None:
        raise RuntimeError("downloader produced no audio")
    current_sha = digest(source)
    if previous_sha is not None and previous_sha != current_sha:
        raise ValueError("downloaded audio changed; cached analysis must use a new workspace")
    update_job(
        root,
        video_id,
        download_status="done",
        audio_sha256=current_sha,
        audio_bytes=source.stat().st_size,
        audio_file=source.name,
        audio_deleted=False,
    )
    print(f"downloaded {video_id}: {source.stat().st_size} bytes", flush=True)


def decode(source: Path, destination: Path, start: float, duration: float, sample_rate: int) -> None:
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-v",
            "error",
            "-ss",
            str(start),
            "-t",
            str(duration),
            "-i",
            str(source),
            "-ac",
            "1",
            "-ar",
            str(sample_rate),
            str(destination),
        ],
        check=True,
        timeout=180,
    )


def segment(root: Path, video_id: str, chunk: int) -> None:
    import soundfile as sf
    import torch
    from panns_inference import SoundEventDetection, labels

    from setlister.segmentation.frames import spans_from_frame_labels
    from setlister.segmentation.panns import frame_labels
    from setlister.segmentation.spans import candidate_spans, merge_segments

    video = video_for(root, video_id)
    config = load_config(root)
    assert digest(Path.home() / "panns_data/class_labels_indices.csv") == config.input_hashes["panns_labels"]
    count = math.ceil(video.duration / config.chunk_seconds)
    assert 0 <= chunk < count
    directory = root / "frames" / video_id
    directory.mkdir(exist_ok=True)
    destination = directory / f"{chunk:04d}.npz"
    update_job(root, video_id, segment_status="running", total_chunks=count, error=None)
    if not destination.exists():
        source = audio_path(root, video_id)
        if source is None:
            raise FileNotFoundError("source audio is not downloaded")
        assert torch.cuda.is_available(), "configured GTX1080 CUDA environment is unavailable"
        torch.set_num_threads(2)
        began = time.perf_counter()
        detector = SoundEventDetection(checkpoint_path=str(CHECKPOINT), device="cuda")
        with tempfile.TemporaryDirectory(dir=root / "temporary") as temporary:
            wav = Path(temporary) / "segment.wav"
            start = chunk * config.chunk_seconds
            duration = min(config.chunk_seconds, video.duration - start)
            decode(source, wav, start, duration, 32000)
            decoded_sha = digest(wav)
            samples, sr = sf.read(wav, dtype="float32")
            assert sr == 32000 and samples.ndim == 1
            seconds: list[npt.NDArray[np.float32]] = []
            for offset in range(0, len(samples), 30 * sr):
                part = samples[offset : offset + 30 * sr]
                wanted = math.ceil(len(part) / sr)
                framewise = detector.inference(part[None, :])[0][: wanted * 100]
                seconds.append(np.maximum.reduceat(framewise, np.arange(0, len(framewise), 100), axis=0))
            probs = np.concatenate(seconds).astype(np.float32)
            assert len(probs) >= math.floor(duration)
            np.savez_compressed(
                destination,
                probs=probs,
                class_names=np.asarray(labels),
                decoded_sha256=np.asarray(decoded_sha),
                elapsed_seconds=time.perf_counter() - began,
            )
    existing = sorted(directory.glob("*.npz"))
    update_job(root, video_id, completed_chunks=len(existing), total_chunks=count)
    if len(existing) == count:
        all_probs: list[npt.NDArray[np.float32]] = []
        for index in range(count):
            with np.load(directory / f"{index:04d}.npz", allow_pickle=False) as file:
                all_probs.append(file["probs"])
        kinds, confidences = frame_labels(np.concatenate(all_probs), labels)
        spans = spans_from_frame_labels(kinds, hop_seconds=1, model="panns@1", confidences=confidences)
        capped = [
            span.model_copy(update={"end": min(span.end, video.duration)})
            for span in spans
            if span.start < video.duration
        ]
        candidates = candidate_spans(merge_segments(capped))
        write_json(
            root / "segments" / f"{video_id}.json", [span.model_dump(mode="json") for span in candidates]
        )
        update_job(
            root,
            video_id,
            segment_status="done",
            candidate_count=len(candidates),
            recognition_status="pending",
        )
    print(
        json.dumps({"video_id": video_id, "chunk": chunk, "completed": len(existing), "total": count}),
        flush=True,
    )


def recognize(root: Path, video_id: str, limit: int) -> None:
    import soundfile as sf
    import torch
    from spike_033 import Options, sony_adapter

    from setlister.segmentation.spans import SegmentSpan

    video_for(root, video_id)
    config = load_config(root)
    path = root / "segments" / f"{video_id}.json"
    (root / "vectors").mkdir(exist_ok=True)
    if not path.exists():
        raise ValueError("all segmentation chunks must finish before recognition")
    spans = [SegmentSpan.model_validate(row) for row in json.loads(path.read_text(encoding="utf-8"))]
    todo = []
    for span in spans:
        item_id = (
            "c_" + hashlib.sha256(f"{video_id}:{span.start:.3f}:{span.end:.3f}".encode()).hexdigest()[:20]
        )
        if (
            not (root / "candidates" / (item_id + ".json")).exists()
            or not (root / "vectors" / (item_id + ".npz")).exists()
        ):
            todo.append((item_id, span))
    update_job(root, video_id, recognition_status="running", error=None)
    if todo:
        source = audio_path(root, video_id)
        if source is None:
            raise FileNotFoundError("source audio required for remaining candidates")
        torch.set_num_threads(2)
        primary = sony_adapter(Options(model="clews", device="cuda"), "clews")
        secondary = sony_adapter(Options(model="cqtnet", device="cuda"), "cqtnet")
        stores = {}
        for model in ("clews", "cqtnet"):
            with np.load(VECTOR_ROOT / model / "w20h10/refs.npz", allow_pickle=False) as file:
                assert set(file["ids"].tolist()) == {song.song_id for song in config.catalog}
                stores[model] = (file["vectors"], file["ids"].tolist())
        for item_id, span in todo[:limit]:
            began = time.perf_counter()
            with tempfile.TemporaryDirectory(dir=root / "temporary") as temporary:
                wav = Path(temporary) / "candidate.wav"
                decode(source, wav, span.start, span.end - span.start, 22050)
                windows = chunk_windows(sf.info(wav).duration, window=20, hop=10)
                query = primary.embed(wav, windows)
                refs, ids = stores["clews"]
                ranked = song_scores(query, refs, ids)
                secondary_query = secondary.embed(wav, windows)
                refs2, ids2 = stores["cqtnet"]
                ranked2 = song_scores(secondary_query, refs2, ids2)
                chunk_scores = query @ refs.T
                row_ids = [ids[index] for index in chunk_scores.argmax(axis=1)]
                agreement = sum(song == ranked[0][0] for song in row_ids) / len(row_ids)
                matching = np.asarray([song == ranked[0][0] for song in ids])
                preview_index = int(chunk_scores[:, matching].max(axis=1).argmax())
                candidate = DraftCandidate(
                    item_id=item_id,
                    video_id=video_id,
                    start=span.start,
                    end=span.end,
                    top1_id=ranked[0][0],
                    top2_id=ranked[1][0],
                    score=ranked[0][1],
                    second_score=ranked[1][1],
                    secondary_id=ranked2[0][0],
                    window_agreement=agreement,
                    threshold=config.threshold,
                    margin_threshold=config.margin_threshold,
                )
                record = DraftRecord(
                    candidate=candidate,
                    triage=triage(candidate),
                    preview_start=span.start + windows[preview_index][0],
                    preview_end=span.start + windows[preview_index][1],
                    top5=ranked[:5],
                    secondary_top5=ranked2[:5],
                    query_windows=len(windows),
                    elapsed_seconds=time.perf_counter() - began,
                )
                np.savez_compressed(
                    root / "vectors" / (item_id + ".npz"),
                    clews=query,
                    cqtnet=secondary_query,
                    windows=np.asarray(windows),
                    decoded_sha256=np.asarray(digest(wav)),
                )
                write_json(root / "candidates" / (item_id + ".json"), record.model_dump(mode="json"))
                print(
                    json.dumps(
                        {
                            "item_id": item_id,
                            "disposition": record.triage.disposition,
                            "seconds": record.elapsed_seconds,
                        }
                    ),
                    flush=True,
                )
    completed = len(spans) - max(0, len(todo) - limit)
    done = completed == len(spans)
    update_job(
        root,
        video_id,
        recognized_candidates=completed,
        candidate_count=len(spans),
        recognition_status="done" if done else "pending",
    )
    if done:
        source = audio_path(root, video_id)
        if source is not None:
            source.unlink()
        update_job(root, video_id, audio_deleted=True)


def log_mlflow(root: Path) -> None:
    os.environ["MLFLOW_DISABLE_TELEMETRY"] = "true"
    os.environ["MLFLOW_DISABLE_AGENT_HINT"] = "1"
    import mlflow
    from mlflow.exceptions import MlflowException
    from mlflow.genai.datasets import create_dataset, get_dataset
    from mlflow.tracking import MlflowClient

    config = load_config(root)
    jobs = [json.loads(path.read_text(encoding="utf-8")) for path in sorted((root / "jobs").glob("*.json"))]
    if len(jobs) != len(config.videos) or any(job.get("recognition_status") != "done" for job in jobs):
        raise ValueError("finish all actual analyses before publishing a completed snapshot")
    records = [
        DraftRecord.model_validate_json(path.read_text(encoding="utf-8"))
        for path in sorted((root / "candidates").glob("*.json"))
    ]
    actions_path = root / "actions.jsonl"
    actions = (
        [json.loads(line) for line in actions_path.read_text(encoding="utf-8").splitlines()]
        if actions_path.exists()
        else []
    )
    snapshot = {
        "config": config.model_dump(mode="json"),
        "jobs": jobs,
        "records": [record.model_dump(mode="json") for record in records],
        "actions": actions,
    }
    additions_path = root / "catalog-additions.jsonl"
    additions = (
        [
            CatalogAddition.model_validate_json(line)
            for line in additions_path.read_text(encoding="utf-8").splitlines()
        ]
        if additions_path.exists()
        else []
    )
    youtube_path = root / "catalog-youtube-additions.jsonl"
    youtube_additions = (
        [
            YoutubeAddition.model_validate_json(line)
            for line in youtube_path.read_text(encoding="utf-8").splitlines()
        ]
        if youtube_path.exists()
        else []
    )
    if additions or youtube_additions:
        snapshot.update(
            {
                "catalog_additions": [
                    record.model_dump(mode="json") for record in [*additions, *youtube_additions]
                ],
                "current_catalog_version": youtube_catalog_version(
                    config.source_packet_sha256,
                    catalog_version(config.source_packet_sha256, additions),
                    youtube_additions,
                ),
                "inference_catalog_size": len(config.catalog),
                "original_catalog_match": {
                    str(action["song_id"]): action["song_id"] in {s.song_id for s in config.catalog}
                    for action in actions
                    if action["song_id"] is not None
                },
            }
        )
    snapshot_path = root / "mlflow-snapshot.json"
    write_json(snapshot_path, snapshot)
    checksum = digest(snapshot_path)
    receipt_path = root / "mlflow-receipt.json"
    if receipt_path.exists():
        previous = json.loads(receipt_path.read_text(encoding="utf-8"))
        if previous["snapshot_sha256"] == checksum:
            print(json.dumps(previous), flush=True)
            return
    mlflow.set_tracking_uri(DEV_MLFLOW_URI)
    client = MlflowClient()
    name = "TrackSync/tooling-validation" if config.synthetic else "TrackSync/recognition-validation"
    experiment = client.get_experiment_by_name(name)
    assert experiment is not None
    mlflow.set_experiment(experiment_id=experiment.experiment_id)
    tags = {
        "source_spec": "037",
        "dataset_role": "assisted_review",
        "eligible_for_independent_test": "false",
        "eligible_for_final_test": "false",
        "recognition_scored": "false",
        "synthetic": str(config.synthetic).lower(),
        "run_kind": "recorded_output",
        "snapshot_sha256": checksum,
        "human_labels_are_independent_gold": "false",
    }
    with mlflow.start_run(
        experiment_id=experiment.experiment_id, run_name="037-assisted-exception-review", tags=tags
    ) as run:
        mlflow.log_params(
            {
                "primary_model": "clews",
                "secondary_model": "cqtnet",
                "distance": "L2-normalized cosine",
                "threshold": config.threshold,
                "margin_threshold": config.margin_threshold,
                "window_agreement": config.window_agreement,
                "seed": config.seed,
                "chunk_seconds": config.chunk_seconds,
            }
        )
        counts = {
            disposition: sum(record.triage.disposition == disposition for record in records)
            for disposition in ("needs_review", "auto_suggested", "auto_deferred")
        }
        mlflow.log_metrics(
            {
                **counts,
                "actual_candidates": len(records),
                "human_actions": len(actions),
                "optional_audit_windows": len(config.audit),
                "source_videos": len(config.videos),
                "review_catalog_additions": len(additions) + len(youtube_additions),
            }
        )
        traces = []
        for record in records:
            with mlflow.start_span("037-recorded-draft", span_type="RETRIEVER") as span:
                span.set_inputs(
                    {
                        "item_id": record.candidate.item_id,
                        "video_id": record.candidate.video_id,
                        "start": record.candidate.start,
                        "end": record.candidate.end,
                    }
                )
                span.set_outputs(record.model_dump(mode="json"))
                span.set_attributes(
                    {
                        "observation_type": "recorded_output",
                        "model_inference_reexecuted_in_trace": False,
                        "human_confirmed": False,
                        "eligible_for_independent_test": False,
                    }
                )
            traces.append(mlflow.get_last_active_trace_id())
        dataset_records = [
            {
                "inputs": {
                    "item_id": r.candidate.item_id,
                    "video_id": r.candidate.video_id,
                    "start": r.candidate.start,
                    "end": r.candidate.end,
                },
                "tags": {"dataset_role": "assisted_review", "gold_available": "false"},
            }
            for r in records
        ]
        dataset_name = f"tracksync_037_assisted_{checksum[:12]}"
        try:
            dataset = get_dataset(name=dataset_name)
        except MlflowException as error:
            if error.error_code != "RESOURCE_DOES_NOT_EXIST":
                raise
            dataset = create_dataset(
                name=dataset_name,
                experiment_id=experiment.experiment_id,
                tags={**tags, "expectations_available": "false"},
            )
        dataset.merge_records(dataset_records)
        assert len(get_dataset(dataset_id=dataset.dataset_id).to_df()) == len(records)
        manifest: dict[str, str] = {}
        for directory in ("frames", "vectors", "candidates", "segments", "jobs", "receipts"):
            for path in sorted((root / directory).rglob("*")):
                if path.is_file():
                    relative = path.relative_to(root).as_posix()
                    manifest[relative] = digest(path)
                    mlflow.log_artifact(
                        str(path), artifact_path=(Path("evidence") / Path(relative).parent).as_posix()
                    )
        mlflow.log_artifact(str(snapshot_path))
        mlflow.log_dict(manifest, "evidence-manifest.json")
        mlflow.log_artifact(str(Path(__file__)), artifact_path="code")
        receipt = {
            "run_id": run.info.run_id,
            "dataset_id": dataset.dataset_id,
            "snapshot_sha256": checksum,
            "trace_ids": traces,
            "traces_by_item": {
                record.candidate.item_id: trace for record, trace in zip(records, traces, strict=True)
            },
            "artifact_uri": run.info.artifact_uri,
            "counts": counts,
            "eligible_for_independent_test": False,
            "url": f"{DEV_MLFLOW_URI}/#/experiments/{experiment.experiment_id}/runs/{run.info.run_id}",
        }
        write_json(receipt_path, receipt)
        mlflow.log_artifact(str(receipt_path))
        mlflow.flush_trace_async_logging()
        print(json.dumps(receipt), flush=True)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path("E:/TrackSync/experiments/review-037"))
    parser.add_argument(
        "--stage", choices=("init", "download", "segment", "recognize", "status", "log"), required=True
    )
    parser.add_argument(
        "--packet", type=Path, default=Path("E:/TrackSync/experiments/review-036/review-data.json")
    )
    parser.add_argument("--video")
    parser.add_argument("--chunk", type=int, default=0)
    parser.add_argument("--count", type=int, default=1)
    parser.add_argument("--limit", type=int, default=5)
    options = parser.parse_args()
    root = options.root.resolve()
    root.mkdir(exist_ok=True, parents=True)
    started = datetime.now(UTC)
    command: dict[str, JsonValue] = {
        "stage": options.stage,
        "video_id": options.video,
        "chunk": options.chunk,
        "count": options.count,
        "started_at": started.isoformat(),
        "source_sha256": digest(Path(__file__)),
        "status": "running",
        "recognition_gold_available": False,
    }
    source_copy = root / "receipts/code" / (str(command["source_sha256"]) + ".py")
    source_copy.parent.mkdir(parents=True, exist_ok=True)
    if not source_copy.exists():
        source_copy.write_bytes(Path(__file__).read_bytes())
    packages = {dist.metadata["Name"]: dist.version for dist in importlib.metadata.distributions()}
    environment_sha = hashlib.sha256(json.dumps(packages, sort_keys=True).encode()).hexdigest()
    write_json(root / "receipts/environments" / (environment_sha + ".json"), packages)
    command["environment_sha256"] = environment_sha
    dependencies: dict[str, str] = {}
    for relative in (
        "src/setlister/segmentation/panns.py",
        "src/setlister/segmentation/audioset.py",
        "src/setlister/segmentation/frames.py",
        "src/setlister/segmentation/spans.py",
        "src/setlister/pipeline/assisted_review.py",
        "src/setlister/pipeline/recognition_eval.py",
        "src/setlister/pipeline/review_catalog.py",
        "src/setlister/pipeline/review_youtube.py",
        "scripts/spike_033.py",
    ):
        path = ROOT / relative
        checksum = digest(path)
        dependencies[relative] = checksum
        archive = root / "receipts/dependencies" / checksum / path.name
        archive.parent.mkdir(parents=True, exist_ok=True)
        if not archive.exists():
            archive.write_bytes(path.read_bytes())
    command["dependency_sha256"] = dependencies
    try:
        if options.stage == "init":
            initialize(root, options.packet.resolve())
        elif options.stage == "status":
            for path in sorted((root / "jobs").glob("*.json")):
                print(path.read_text(encoding="utf-8"))
        elif options.stage == "log":
            log_mlflow(root)
        elif options.video is None:
            parser.error("--video is required")
        elif options.stage == "download":
            download(root, options.video)
        elif options.stage == "segment":
            assert 1 <= options.count <= 5
            total = math.ceil(video_for(root, options.video).duration / load_config(root).chunk_seconds)
            for chunk in range(options.chunk, min(total, options.chunk + options.count)):
                segment(root, options.video, chunk)
        else:
            recognize(root, options.video, options.limit)
        command["status"] = "done"
    except Exception as error:
        command["status"] = "error"
        command["error"] = f"{type(error).__name__}: {error}"
        if options.video is not None and (root / "config.json").exists():
            field = {
                "download": "download_status",
                "segment": "segment_status",
                "recognize": "recognition_status",
            }.get(options.stage, "status")
            update_job(
                root,
                options.video,
                error=f"{type(error).__name__}: {error}",
                failed_stage=options.stage,
                **{field: "error"},
            )
        raise
    finally:
        command["finished_at"] = datetime.now(UTC).isoformat()
        if (root / "config.json").exists():
            command["config_sha256"] = digest(root / "config.json")
        receipt_name = started.strftime("%Y%m%dT%H%M%S%f") + f"-{options.stage}-{os.getpid()}.json"
        write_json(root / "receipts/executions" / receipt_name, command)


if __name__ == "__main__":
    main()
