"""Log five unlabeled test proposals and the separate reused calibration lineage."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path

from assist_037 import write_json
from blind_044 import verify_packet
from diagnose_042 import read_json, sha
from mlflow_endpoint import DEV_MLFLOW_URI
from prepare_046 import DEFAULT_ROOT, SOURCE, validate_discovery


def publish(root: Path) -> None:
    os.environ["MLFLOW_DISABLE_TELEMETRY"] = "true"
    os.environ["MLFLOW_DISABLE_AGENT_HINT"] = "1"
    import mlflow
    from mlflow.genai.datasets import create_dataset, get_dataset
    from mlflow.tracking import MlflowClient

    validate_discovery(root)
    packet = verify_packet(root)
    assert not packet.payload.synthetic and len(packet.payload.chapters) == 5
    assert all(v.assigned_split == "test" for v in packet.payload.videos)
    protocol = read_json(root / "protocol.json")
    lineage = read_json(root / "private/calibration-lineage.json")
    assert lineage["already_scored"] and lineage["role"] == "reused_calibration_development"
    assert sha(Path(lineage["source_review"])) == lineage["review_file_sha256"]
    assert sha(root / "private/reused-calibration.json") == lineage["review_file_sha256"]
    frozen = read_json(root / "packet-manifest.json")
    files = [root / name for name in frozen["files"]] + [root / "packet-manifest.json"]
    manifest = {p.relative_to(root).as_posix(): sha(p) for p in sorted(files)}
    manifest["publisher_code"] = sha(Path(__file__))
    fingerprint = hashlib.sha256(json.dumps(manifest, sort_keys=True).encode()).hexdigest()
    parent = read_json(SOURCE / "mlflow-receipt.json")
    mlflow.set_tracking_uri(DEV_MLFLOW_URI)
    client = MlflowClient()
    receipt_path = root / "mlflow-receipt.json"
    if receipt_path.exists():
        receipt = read_json(receipt_path)
        assert receipt["input_sha256"] == fingerprint, "published preparation changed"
        assert client.get_run(receipt["run_id"]).info.status == "FINISHED"
        frame = get_dataset(dataset_id=receipt["dataset_id"]).to_df()
        assert len(frame) == 5 and all(not v for v in frame["expectations"].tolist())
        print(json.dumps({**receipt, "reused": True}), flush=True)
        return
    experiment = client.get_experiment_by_name("TrackSync/recognition-validation")
    assert experiment is not None
    mlflow.set_experiment(experiment_id=experiment.experiment_id)
    tags = {
        "source_spec": "046",
        "dataset_role": "independent_test_collection_pending",
        "synthetic": "false",
        "recognition_scored": "false",
        "run_kind": "collection_preparation",
        "eligible_for_independent_test": "false",
        "eligibility_pending": "human_seal_and_new_configuration_lock",
        "parent_analysis_run": parent["run_id"],
        "calibration_dataset_id": parent["datasets"]["calibration"],
        "calibration_role": "reused_scored_development",
        "old_test_reused": "false",
        "source_labels_are_gold": "false",
        "service_approved": "false",
        "input_sha256": fingerprint,
    }
    with mlflow.start_run(
        experiment_id=experiment.experiment_id, run_name="046-catalog-positive-test-preparation", tags=tags
    ) as run:
        mlflow.log_params(
            {
                "window_seconds": 20,
                "reference_songs": 405,
                "selection": "strict literal title/artist metadata enrichment plus uniform audit",
                "sampling_is_population_representative": False,
                "reused_calibration_review_sha256": lineage["review_file_sha256"],
                "previous_calibration_outcome": "overlap/reject_all",
                "packet_sha256": packet.packet_sha256,
            }
        )
        mlflow.log_metrics(
            {
                "new_planned_windows": 5,
                "new_listening_seconds": 100,
                "new_human_labels_at_packet_creation": 0,
                "recognition_inferences": 0,
                "reused_calibration_windows": 6,
                "metadata_matched_chapter_proposals": 3,
            }
        )
        dataset = create_dataset(
            name="tracksync_046_unreviewed_test_" + fingerprint[:12],
            experiment_id=experiment.experiment_id,
            tags=tags,
        )
        records, traces = [], []
        for chapter in packet.payload.chapters:
            inputs = {
                "video_id": chapter.video_id,
                "chapter_index": chapter.chapter_index,
                "start": chapter.start,
                "end": chapter.end,
                "packet_sha256": packet.packet_sha256,
            }
            records.append(
                {
                    "inputs": inputs,
                    "tags": {
                        "assigned_split": "test",
                        "review_status": "unreviewed_at_packet_creation",
                        "eligible_for_independent_test": "false",
                    },
                }
            )
            with mlflow.start_span("046-test-window-preparation", span_type="CHAIN") as span:
                span.set_inputs(inputs)
                span.set_outputs(
                    {"review_status": "unreviewed_at_packet_creation", "recognition_scored": False}
                )
                span.set_attributes(
                    {
                        "observation_type": "collection_preparation",
                        "inference_executed": False,
                        "trace_duration_is_inference_latency": False,
                        "assigned_split": "test",
                        "source_hint_is_gold": False,
                    }
                )
            traces.append(mlflow.get_last_active_trace_id())
        dataset.merge_records(records)
        frame = get_dataset(dataset_id=dataset.dataset_id).to_df()
        assert len(frame) == 5 and all(not v for v in frame["expectations"].tolist())
        for path in files:
            relative = path.relative_to(root)
            mlflow.log_artifact(str(path), artifact_path=(Path("preparation") / relative.parent).as_posix())
        write_json(root / "mlflow-input-manifest.json", manifest)
        mlflow.log_artifact(str(root / "mlflow-input-manifest.json"))
        mlflow.log_artifact(__file__, artifact_path="code")
        assert protocol["reused_calibration"]["already_scored"]
        receipt = {
            "run_id": run.info.run_id,
            "dataset_id": dataset.dataset_id,
            "dataset_rows": 5,
            "expectations_count": 0,
            "preparation_traces": traces,
            "recognition_scored": False,
            "input_sha256": fingerprint,
            "packet_sha256": packet.packet_sha256,
            "parent_run_id": parent["run_id"],
            "reused_calibration_dataset_id": parent["datasets"]["calibration"],
            "url": f"{DEV_MLFLOW_URI}/#/experiments/{experiment.experiment_id}/runs/{run.info.run_id}",
        }
        write_json(receipt_path, receipt)
        print(json.dumps(receipt), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=DEFAULT_ROOT)
    publish(parser.parse_args().root)
