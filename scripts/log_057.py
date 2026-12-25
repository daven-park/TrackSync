"""Publish a locked, still-unlabeled fresh-performer pilot; no prediction or evaluation is invented."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path

from audit_049 import Document, read, sha, write_once
from mlflow_endpoint import DEV_MLFLOW_URI
from prepare_057 import DEFAULT_ROOT, THRESHOLD, validate


def publish(root: Path) -> Document:
    os.environ["MLFLOW_DISABLE_TELEMETRY"] = "true"
    os.environ["MLFLOW_DISABLE_AGENT_HINT"] = "1"
    import mlflow
    from mlflow.genai.datasets import create_dataset, get_dataset
    from mlflow.tracking import MlflowClient

    packet = validate(root)
    assert not packet.payload.synthetic and len(packet.payload.chapters) == 12
    assert all(video.assigned_split == "test" for video in packet.payload.videos)
    frozen = read(root / "packet-manifest.json")
    files = [(root / name, "preparation/" + name) for name in frozen["files"]]
    files += [(root / "packet-manifest.json", "preparation/packet-manifest.json")]
    files += [
        (root / name, "catalog-aliases/" + name)
        for name in (
            "catalog-search-aliases.json",
            "catalog-search-source.json",
            "catalog-search-manifest.json",
        )
    ]
    files += [
        (Path(name), "code/" + Path(name).name)
        for name in (
            __file__,
            "scripts/blind_044.html",
            "scripts/blind_044_server.py",
            "scripts/prepare_057.py",
            "src/setlister/pipeline/public_timeline.py",
        )
    ]
    parent_paths = [
        Path(f"E:/TrackSync/experiments/review-{number}/mlflow-receipt.json")
        for number in ("046", "047", "049", "050", "052", "054", "055", "056")
    ]
    files += [(path, f"parent-receipts/{path.parent.name}/{path.name}") for path in parent_paths]
    inputs = {name: sha(path) for path, name in files}
    checksum = hashlib.sha256(json.dumps(inputs, sort_keys=True).encode()).hexdigest()
    mlflow.set_tracking_uri(DEV_MLFLOW_URI)
    client = MlflowClient()
    parents = [read(path) for path in parent_paths]

    def snapshot() -> Document:
        return {
            "runs": {
                parent["run_id"]: client.get_run(parent["run_id"]).to_dictionary() for parent in parents
            },
            "datasets": {
                parent["dataset_id"]: get_dataset(dataset_id=parent["dataset_id"])
                .to_df()
                .to_json(orient="records")
                for parent in parents
                if "dataset_id" in parent
            },
            "issues": {
                parent["issue_id"]: mlflow.genai.get_issue(
                    parent["issue_id"], experiment_id="1"
                ).to_dictionary()
                for parent in parents
                if "issue_id" in parent
            },
        }

    before = snapshot()
    write_once(root / "parents-before.json", before)
    receipt_path = root / "mlflow-receipt.json"
    if receipt_path.exists():
        saved = read(receipt_path)
        assert saved["input_sha256"] == checksum, "published preparation changed"
        assert client.get_run(saved["run_id"]).info.status == "FINISHED"
        frame = get_dataset(dataset_id=saved["dataset_id"]).to_df()
        assert len(frame) == 12 and all(not value for value in frame["expectations"].tolist())
        return {**saved, "reused": True}
    assert not (root / "reviews.jsonl").exists(), "initial publication must precede human review"
    experiment = client.get_experiment_by_name("TrackSync/recognition-validation")
    assert experiment is not None
    mlflow.set_experiment(experiment_id=experiment.experiment_id)
    tags = {
        "source_spec": "057",
        "run_kind": "collection_preparation",
        "dataset_role": "locked_pilot_preparation_labels_pending",
        "synthetic": "false",
        "recognition_scored": "false",
        "independent_evaluation": "false",
        "eligible_for_independent_test": "false",
        "service_approved": "false",
        "training": "false",
        "inference_executed": "false",
        "source_labels_are_gold": "false",
        "mlflow.parentRunId": parents[-1]["run_id"],
        "precision_goal_source": "explicit_user_choice_not_current_performance",
        "input_sha256": checksum,
    }
    with mlflow.start_run(run_name="057-fresh-performer-locked-pilot-preparation", tags=tags) as active:
        mlflow.log_params(
            {
                "target_precision_goal": 0.95,
                "window_seconds": 20,
                "reference_songs": 405,
                "packet_sha256": packet.packet_sha256,
                "sampling_is_population_representative": False,
                "source_channels": 2,
                "source_chapter_hints_are_gold": False,
                "threshold_locked_before_new_labels": THRESHOLD,
                "reference_condition_sha256": read(root / "protocol.json")["reference_sha256"],
                "new_policy_is_service_approved": False,
            }
        )
        mlflow.log_metrics(
            {
                "planned_windows": 12,
                "planned_listening_seconds": 240,
                "source_videos": 2,
                "human_labels_at_packet_creation": 0,
                "new_inferences": 0,
                "primary_evaluations_added": 0,
            }
        )
        dataset = create_dataset(
            name="tracksync_057_unreviewed_locked_pilot_" + checksum[:12],
            experiment_id=experiment.experiment_id,
            tags=tags,
        )
        records, traces = [], []
        for chapter in packet.payload.chapters:
            inputs_row = {
                "video_id": chapter.video_id,
                "chapter_index": chapter.chapter_index,
                "start": chapter.start,
                "end": chapter.end,
                "packet_sha256": packet.packet_sha256,
            }
            records.append({"inputs": inputs_row, "tags": {"assigned_split": "test", "labels": "pending"}})
            with mlflow.start_span("057-locked-window-preparation", span_type="CHAIN") as span:
                span.set_inputs(inputs_row)
                span.set_outputs({"review_status": "pending", "recognition_scored": False})
                span.set_attributes(
                    {
                        "observation_type": "collection_preparation",
                        "inference_executed": False,
                        "trace_duration_is_inference_latency": False,
                        "source_hint_is_gold": False,
                    }
                )
            traces.append(mlflow.get_last_active_trace_id())
        dataset.merge_records(records)
        frame = get_dataset(dataset_id=dataset.dataset_id).to_df()
        assert len(frame) == 12 and all(not value for value in frame["expectations"].tolist())
        mlflow.flush_trace_async_logging()
        for file, name in files:
            mlflow.log_artifact(str(file), artifact_path=str(Path(name).parent).replace("\\", "/"))
        mlflow.log_artifact(str(root / "parents-before.json"), artifact_path="parent-preservation")
        write_once(root / "mlflow-input-manifest.json", inputs)
        mlflow.log_artifact(str(root / "mlflow-input-manifest.json"))
        assert snapshot() == before, "parent MLflow evidence changed"
        saved = {
            "run_id": active.info.run_id,
            "experiment_id": experiment.experiment_id,
            "dataset_id": dataset.dataset_id,
            "dataset_rows": 12,
            "expectations_count": 0,
            "preparation_traces": traces,
            "packet_sha256": packet.packet_sha256,
            "input_sha256": checksum,
            "parent_runs_datasets_issues_unchanged": True,
            "independent_evaluation": False,
            "new_inferences": 0,
            "url": f"{DEV_MLFLOW_URI}/#/experiments/{experiment.experiment_id}/runs/{active.info.run_id}",
        }
    write_once(receipt_path, saved)
    return {**saved, "reused": False}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=DEFAULT_ROOT)
    print(json.dumps(publish(parser.parse_args().root)))
