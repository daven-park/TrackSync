"""Record a blind collection plan with unlabeled inputs, without scoring recognition."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path

from assist_037 import write_json
from blind_044 import DEFAULT_ROOT, SOURCE_042, verify_packet
from diagnose_042 import read_json, sha
from mlflow_endpoint import DEV_MLFLOW_URI


def publish(root: Path) -> None:
    os.environ["MLFLOW_DISABLE_TELEMETRY"] = "true"
    os.environ["MLFLOW_DISABLE_AGENT_HINT"] = "1"
    import mlflow
    from mlflow.genai.datasets import create_dataset, get_dataset
    from mlflow.tracking import MlflowClient

    packet = verify_packet(root)
    protocol = read_json(root / "protocol.json")
    for model, checksum in protocol["reference_sha256"].items():
        assert sha(SOURCE_042 / "references" / model / "expanded.npz") == checksum
    packet_manifest = read_json(root / "packet-manifest.json")
    files = [root / name for name in packet_manifest["files"]] + [root / "packet-manifest.json"]
    code = [
        Path(__file__).resolve(),
        Path(__file__).with_name("blind_044.py"),
        Path(__file__).with_name("blind_044_server.py"),
        Path(__file__).with_name("blind_044.html"),
        Path("src/setlister/pipeline/label_review.py"),
        Path("tests/test_e2e_blind_review.py"),
    ]
    manifest = {str(p.resolve()): sha(p) for p in sorted(files + code)}
    fingerprint = hashlib.sha256(json.dumps(manifest, sort_keys=True).encode()).hexdigest()
    mlflow.set_tracking_uri(DEV_MLFLOW_URI)
    client = MlflowClient()
    receipt_path = root / "mlflow-receipt.json"
    if receipt_path.exists():
        receipt = read_json(receipt_path)
        assert receipt["input_sha256"] == fingerprint, "published blind plan changed"
        assert client.get_run(receipt["run_id"]).info.status == "FINISHED"
        assert len(get_dataset(dataset_id=receipt["dataset_id"]).to_df()) == len(packet.payload.chapters)
        print(json.dumps(receipt), flush=True)
        return
    experiment = client.get_experiment_by_name(
        "TrackSync/tooling-validation" if packet.payload.synthetic else "TrackSync/recognition-validation"
    )
    assert experiment is not None
    mlflow.set_experiment(experiment_id=experiment.experiment_id)
    tags = {
        "source_spec": "044",
        "dataset_role": "blind_pilot_unreviewed",
        "eligible_for_independent_test": "false",
        "eligibility_pending": "human_attestation_and_configuration_lock",
        "recognition_scored": "false",
        "human_labels_present_at_packet_creation": "false",
        "synthetic": str(packet.payload.synthetic).lower(),
        "run_kind": "collection_preparation",
        "input_sha256": fingerprint,
        "packet_sha256": packet.packet_sha256,
        "parent_analysis_run": read_json(Path("E:/TrackSync/experiments/review-043/mlflow-receipt.json"))[
            "run_id"
        ],
        "test_access": "after_calibration_configuration_lock_once",
    }
    with mlflow.start_run(
        experiment_id=experiment.experiment_id, run_name="044-blind-pilot-preparation", tags=tags
    ) as run:
        mlflow.log_params(
            {
                "window_seconds": 20,
                "seed": 44,
                "reference_songs": len(packet.payload.catalog),
                "official_primary_distance": protocol["official_primary_distance"],
                "raw_norms_required": True,
                "secondary_distance": protocol["secondary_distance"],
                "service_acceptance": "not_established_by_this_pilot",
            }
        )
        mlflow.log_metrics(
            {
                "planned_windows": len(packet.payload.chapters),
                "planned_listening_seconds": 240,
                "human_labels_at_packet_creation": 0,
                "recognition_inferences": 0,
            }
        )
        dataset = create_dataset(
            name="tracksync_044_unreviewed_" + fingerprint[:12],
            experiment_id=experiment.experiment_id,
            tags=tags,
        )
        splits = {v.video_id: v.assigned_split for v in packet.payload.videos}
        strata = {(s["video_id"], s["chapter_index"]): s["stratum"] for s in protocol["selection"]}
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
                        "review_status": "unreviewed_at_packet_creation",
                        "assigned_split": splits[chapter.video_id],
                        "sampling_stratum": strata[(chapter.video_id, chapter.chapter_index)],
                        "eligible_for_independent_test": "false",
                    },
                }
            )
            with mlflow.start_span("044-review-window-preparation", span_type="CHAIN") as span:
                span.set_inputs(inputs)
                span.set_outputs(
                    {"review_status": "unreviewed_at_packet_creation", "recognition_scored": False}
                )
                span.set_attributes(
                    {
                        "observation_type": "collection_preparation",
                        "inference_executed": False,
                        "assigned_split": splits[chapter.video_id],
                    }
                )
            traces.append(mlflow.get_last_active_trace_id())
        dataset.merge_records(records)
        frame = get_dataset(dataset_id=dataset.dataset_id).to_df()
        assert len(frame) == 12 and all(not value for value in frame["expectations"].tolist())
        for path in files:
            mlflow.log_artifact(
                str(path), artifact_path=(Path("packet") / path.relative_to(root).parent).as_posix()
            )
        for path in code:
            mlflow.log_artifact(str(path), artifact_path="code")
        write_json(root / "mlflow-input-manifest.json", manifest)
        mlflow.log_artifact(str(root / "mlflow-input-manifest.json"))
        receipt = {
            "run_id": run.info.run_id,
            "dataset_id": dataset.dataset_id,
            "dataset_rows": len(records),
            "expectations_count": 0,
            "traces": traces,
            "recognition_scored": False,
            "input_sha256": fingerprint,
            "packet_sha256": packet.packet_sha256,
            "url": f"{DEV_MLFLOW_URI}/#/experiments/{experiment.experiment_id}/runs/{run.info.run_id}",
        }
        write_json(receipt_path, receipt)
        print(json.dumps(receipt), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=DEFAULT_ROOT)
    publish(parser.parse_args().root)
