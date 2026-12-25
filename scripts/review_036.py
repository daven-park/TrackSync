"""Create blind listening packets and seal explicitly declared human review evidence."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Literal

from mlflow_endpoint import DEV_MLFLOW_URI
from pydantic import BaseModel, ConfigDict, JsonValue

from setlister.catalog.models import CatalogEntry
from setlister.catalog.seed_catalog import load_catalog
from setlister.pipeline.experiment_tracking import Sha256, snapshot_input
from setlister.pipeline.label_review import (
    ReviewChapter,
    ReviewDocument,
    ReviewKind,
    ReviewTarget,
    validate_review,
)

ROOT = Path(__file__).resolve().parent.parent


class CandidateVideo(BaseModel):
    model_config = ConfigDict(extra="ignore", frozen=True)

    video_id: str
    snapshot: str
    sha256: Sha256
    proposed_role: Literal["calibration_proposal", "test_proposal", "test_negative_proposal"]
    review_status: Literal["unreviewed"]
    chapter_count: int


class CandidateManifest(BaseModel):
    model_config = ConfigDict(extra="ignore", frozen=True)

    score_accessed: Literal[False]
    source_audio_downloaded: Literal[False]
    videos: list[CandidateVideo]


class PublicChapter(BaseModel):
    start_time: float
    end_time: float
    title: str


class PublicVideo(BaseModel):
    model_config = ConfigDict(extra="ignore", frozen=True)

    id: str
    title: str
    webpage_url: str
    chapters: list[PublicChapter]


class PacketVideo(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    video_id: str
    title: str
    url: str
    assigned_split: Literal["calibration", "test"]


class PacketPayload(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    schema_version: Literal[1] = 1
    synthetic: bool
    sources: dict[str, Sha256]
    videos: list[PacketVideo]
    chapters: list[ReviewChapter]
    catalog: list[CatalogEntry]


class ReviewPacket(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    packet_sha256: Sha256
    payload: PacketPayload


def file_sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def payload_sha(payload: PacketPayload) -> str:
    canonical = json.dumps(
        payload.model_dump(mode="json"), sort_keys=True, ensure_ascii=False, separators=(",", ":")
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def write_json(path: Path, value: JsonValue) -> None:
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")


def make_packet(candidates: Path, catalog: Path, output: Path, synthetic: bool) -> ReviewPacket:
    manifest_path = candidates / "manifest.json"
    manifest = CandidateManifest.model_validate_json(manifest_path.read_text(encoding="utf-8"))
    sources = {"candidate_manifest": file_sha(manifest_path), "catalog": file_sha(catalog)}
    videos: list[PacketVideo] = []
    chapters: list[ReviewChapter] = []
    for video in manifest.videos:
        path = candidates / video.snapshot
        if path.resolve().parent != candidates.resolve() or path.name.casefold().startswith(".env"):
            raise ValueError("invalid public metadata path")
        assert file_sha(path) == video.sha256
        metadata = PublicVideo.model_validate_json(path.read_text(encoding="utf-8"))
        assert metadata.id == video.video_id and len(metadata.chapters) == video.chapter_count
        sources[video.video_id] = video.sha256
        videos.append(
            PacketVideo(
                video_id=video.video_id,
                title=metadata.title,
                url=metadata.webpage_url,
                assigned_split="calibration" if video.proposed_role == "calibration_proposal" else "test",
            )
        )
        for index, chapter in enumerate(metadata.chapters):
            assert chapter.end_time > chapter.start_time
            chapters.append(
                ReviewChapter(
                    video_id=video.video_id,
                    chapter_index=index,
                    start=chapter.start_time,
                    end=chapter.end_time,
                    title=chapter.title,
                )
            )
    entries = load_catalog(catalog)
    assert len({(row.video_id, row.chapter_index) for row in chapters}) == len(chapters)
    assert len({video.video_id for video in videos}) == len(videos)
    if not synthetic:
        old = json.loads((ROOT / "data/spike-017/manifest.json").read_text(encoding="utf-8"))
        assert not ({video.video_id for video in videos} & {row["videoId"] for row in old["videos"]})
        assert len(videos) == 3 and len(chapters) == 62 and len(entries) == 400
    payload = PacketPayload(
        synthetic=synthetic, sources=sources, videos=videos, chapters=chapters, catalog=entries
    )
    packet = ReviewPacket(packet_sha256=payload_sha(payload), payload=payload)
    output.mkdir(parents=True, exist_ok=True)
    destination = output / "review-data.json"
    if destination.exists():
        previous = ReviewPacket.model_validate_json(destination.read_text(encoding="utf-8"))
        if previous != packet:
            raise ValueError("review packet already exists with different inputs; use a new output directory")
    write_json(destination, packet.model_dump(mode="json"))
    shutil.copyfile(Path(__file__).with_suffix(".html"), output / "index.html")
    print(
        json.dumps(
            {
                "packet_sha256": packet.packet_sha256,
                "chapters": len(chapters),
                "catalog": len(entries),
                "synthetic": synthetic,
                "output": str(output),
            }
        )
    )
    return packet


def seal_review(output: Path, source: Path, synthetic: bool) -> None:
    if source.suffix.lower() != ".json" or source.name.casefold().startswith(".env"):
        raise ValueError("only an explicitly selected review JSON is allowed")
    packet_path = output / "review-data.json"
    packet = ReviewPacket.model_validate_json(packet_path.read_text(encoding="utf-8"))
    if payload_sha(packet.payload) != packet.packet_sha256 or packet.payload.synthetic != synthetic:
        raise ValueError("packet integrity or synthetic status mismatch")
    document = ReviewDocument.model_validate_json(source.read_text(encoding="utf-8"))
    review_digest = validate_review(
        document,
        packet.packet_sha256,
        packet.payload.chapters,
        {song.song_id for song in packet.payload.catalog},
    )
    destination = output / "sealed" / review_digest
    destination.mkdir(parents=True, exist_ok=True)
    snapshots = {
        "review": snapshot_input(
            source.parent, source, destination / "snapshots", role="human_declared_review"
        ),
        "packet": snapshot_input(output, packet_path, destination / "snapshots", role="blind_review_packet"),
    }
    spans = [span for chapter in document.chapters for span in chapter.spans]
    manifest: dict[str, JsonValue] = {
        "review_digest": review_digest,
        "packet_sha256": packet.packet_sha256,
        "reviewer": document.reviewer,
        "reviewed_at": document.reviewed_at.isoformat(),
        "listening_evidence": "reviewer_attestation",
        "listened_independently": document.listened_independently,
        "predictions_seen": document.predictions_seen,
        "synthetic": synthetic,
        "recognition_scored": False,
        "chapters": len(document.chapters),
        "intervals": len(spans),
        "unresolved_intervals": sum(span.target == ReviewTarget.UNRESOLVED for span in spans),
        "known_song_intervals": sum(span.target == ReviewTarget.CATALOG_SONG for span in spans),
        "out_of_catalog_intervals": sum(span.target == ReviewTarget.OUT_OF_CATALOG for span in spans),
        "uncertain_seconds": sum(
            span.end - span.start for span in spans if span.kind == ReviewKind.UNCERTAIN
        ),
        "assigned_splits": {video.video_id: video.assigned_split for video in packet.payload.videos},
        "snapshots": {name: value.model_dump(mode="json") for name, value in snapshots.items()},
    }
    manifest_path = destination / "manifest.json"
    if manifest_path.exists():
        if json.loads(manifest_path.read_text(encoding="utf-8")) != manifest:
            raise ValueError("existing sealed manifest is inconsistent; no overwrite allowed")
    else:
        write_json(manifest_path, manifest)
    receipt_path = destination / "registration.json"
    if receipt_path.exists():
        print(receipt_path.read_text(encoding="utf-8"))
        return
    os.environ["MLFLOW_DISABLE_TELEMETRY"] = "true"
    os.environ["MLFLOW_DISABLE_AGENT_HINT"] = "1"
    import mlflow
    from mlflow.tracking import MlflowClient

    mlflow.set_tracking_uri(DEV_MLFLOW_URI)
    experiment_name = "TrackSync/tooling-validation" if synthetic else "TrackSync/recognition-validation"
    experiment = MlflowClient().get_experiment_by_name(experiment_name)
    if experiment is None:
        experiment_id = mlflow.create_experiment(
            experiment_name,
            artifact_location=(output.parent / "mlflow/artifacts/tooling-validation").as_uri(),
        )
    else:
        experiment_id = experiment.experiment_id
    revision = subprocess.run(
        ["git", "rev-parse", "HEAD"], cwd=ROOT, check=True, capture_output=True, text=True
    ).stdout.strip()
    dirty = subprocess.run(
        ["git", "status", "--porcelain"], cwd=ROOT, check=True, capture_output=True, text=True
    ).stdout.strip()
    with mlflow.start_run(
        experiment_id=experiment_id,
        run_name="036-declared-review",
        tags={
            "run_kind": "human_declared_label_review",
            "synthetic": str(synthetic).lower(),
            "recognition_scored": "false",
            "listening_evidence": "reviewer_attestation",
            "collector_revision": revision,
            "collector_dirty": str(bool(dirty)).lower(),
            "collector_script_sha256": file_sha(Path(__file__)),
            "source_spec": "036",
        },
    ) as run:
        mlflow.log_artifact(str(manifest_path))
        mlflow.log_artifact(str(Path(__file__)), artifact_path="code")
        mlflow.log_artifact(str(ROOT / "src/setlister/pipeline/label_review.py"), artifact_path="code")
        for snapshot in snapshots.values():
            mlflow.log_artifact(
                str(destination / "snapshots" / snapshot.path),
                artifact_path="inputs/" + Path(snapshot.path).parent.as_posix(),
            )
        mlflow.log_params(
            {
                "review_digest": review_digest,
                "packet_sha256": packet.packet_sha256,
                "chapters": len(document.chapters),
                "intervals": len(spans),
                "recognition_scored": False,
            }
        )
        client = MlflowClient()
        with tempfile.TemporaryDirectory(prefix="036-readback-") as temporary:
            for snapshot in snapshots.values():
                downloaded = Path(
                    client.download_artifacts(run.info.run_id, "inputs/" + snapshot.path, temporary)
                )
                assert file_sha(downloaded) == snapshot.sha256 and downloaded.stat().st_size == snapshot.size
        receipt: dict[str, JsonValue] = {
            "run_id": run.info.run_id,
            "experiment_id": experiment_id,
            "review_digest": review_digest,
            "synthetic": synthetic,
            "recognition_scored": False,
            "verified_snapshots": len(snapshots),
            "sealed_directory": str(destination),
        }
        write_json(receipt_path, receipt)
        mlflow.log_artifact(str(receipt_path))
        print(json.dumps(receipt))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stage", choices=("packet", "seal"), required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--candidates", type=Path, default=ROOT / "docs/experiments/candidates")
    parser.add_argument("--catalog", type=Path, default=ROOT / "data/catalog.csv")
    parser.add_argument("--synthetic", action="store_true")
    parser.add_argument("--review", type=Path)
    options = parser.parse_args()
    if options.stage == "packet":
        make_packet(
            options.candidates.resolve(),
            options.catalog.resolve(),
            options.output.resolve(),
            options.synthetic,
        )
    elif options.review is None:
        parser.error("--review is required for seal")
    else:
        seal_review(options.output.resolve(), options.review.resolve(), options.synthetic)


if __name__ == "__main__":
    main()
