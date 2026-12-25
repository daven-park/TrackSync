"""Publish local-window development diagnostics without manufacturing human feedback."""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path

from assist_037 import write_json
from diagnose_042 import read_json, sha
from mlflow_endpoint import DEV_MLFLOW_URI
from replay_043 import DEFAULT_ROOT, DEFAULT_SOURCE, frozen_inputs


def publish(root: Path, source: Path) -> None:
    os.environ["MLFLOW_DISABLE_TELEMETRY"] = "true"
    os.environ["MLFLOW_DISABLE_AGENT_HINT"] = "1"
    import mlflow
    from mlflow.tracking import MlflowClient

    frozen_inputs(root, source)
    files = sorted(p for p in root.rglob("*") if p.is_file() and not p.name.startswith("mlflow-"))
    manifest = {p.relative_to(root).as_posix(): sha(p) for p in files}
    manifest["publisher_code"] = sha(Path(__file__))
    canonical = json.dumps(manifest, sort_keys=True).encode()
    import hashlib

    fingerprint = hashlib.sha256(canonical).hexdigest()
    receipt_path = root / "mlflow-receipt.json"
    mlflow.set_tracking_uri(DEV_MLFLOW_URI)
    client = MlflowClient()
    if receipt_path.exists():
        receipt = read_json(receipt_path)
        assert receipt["input_sha256"] == fingerprint, "published diagnostics changed"
        run = client.get_run(receipt["run_id"])
        assert run.info.status == "FINISHED" and run.data.tags["input_sha256"] == fingerprint
        print(json.dumps(receipt), flush=True)
        return
    write_json(root / "mlflow-input-manifest.json", manifest)
    parent = read_json(source / "mlflow-receipt.json")
    protocol = read_json(root / "protocol.json")
    result = read_json(root / "results.json")
    experiment = client.get_experiment_by_name("TrackSync/recognition-validation")
    assert experiment is not None
    mlflow.set_experiment(experiment_id=experiment.experiment_id)
    tags = {
        "source_spec": "043",
        "dataset_role": "assisted_development_diagnostic",
        "eligible_for_independent_test": "false",
        "eligible_for_final_test": "false",
        "parent_analysis_run": parent["run_id"],
        "parent_dataset_id": parent["dataset_id"],
        "run_kind": "recorded_output",
        "input_sha256": fingerprint,
        "training": "false",
        "threshold_tuning": "false",
        "official_raw_distance": "blocked_normalized_cache",
        "proxy_is_real_unknown": "false",
        "support_envelope_is_vocal_boundary": "false",
    }
    with mlflow.start_run(
        experiment_id=experiment.experiment_id, run_name="043-local-window-acceptance", tags=tags
    ) as run:
        mlflow.log_params(
            {**protocol["window_policy"], "distance": protocol["distance"], "query_window_seconds": 20}
        )
        metrics = {}
        for condition, summary in result["summary"].items():
            for key, value in summary.items():
                if value is not None and key != "observed_reviewed_precision":
                    metrics[f"{condition}_{key}"] = value
        for key, value in result["proxy_summary"].items():
            metrics[f"counterfactual_proxy_{key}"] = value
        mlflow.log_metrics(metrics)
        conditions = {c["condition"]: {r["item_id"]: r for r in c["rows"]} for c in result["conditions"]}
        traces = []
        for item in sorted(conditions["base"]):
            with mlflow.start_span("043-recorded-local-support", span_type="RETRIEVER") as span:
                row = conditions["base"][item]
                window = row["windows"][row["preview_index"]]
                span.set_inputs(
                    {
                        "item_id": item,
                        "video_id": row["video_id"],
                        "preview_start": window["start"],
                        "preview_end": window["end"],
                    }
                )
                span.set_outputs(
                    {
                        name: {
                            "preview": rows[item]["windows"][rows[item]["preview_index"]],
                            "supported_spans": rows[item]["supported_spans"],
                        }
                        for name, rows in conditions.items()
                    }
                )
                span.set_attributes(
                    {
                        "observation_type": "recorded_output",
                        "inference_reexecuted_in_trace": False,
                        "eligible_for_independent_test": False,
                        "gold_scope": "reviewed_preview_only",
                    }
                )
            traces.append(mlflow.get_last_active_trace_id())
        for path in files:
            relative = path.relative_to(root)
            mlflow.log_artifact(str(path), artifact_path=(Path("evidence") / relative.parent).as_posix())
        mlflow.log_artifact(str(root / "mlflow-input-manifest.json"))
        mlflow.log_artifact(__file__, artifact_path="code")
        receipt = {
            "run_id": run.info.run_id,
            "input_sha256": fingerprint,
            "traces": traces,
            "parent_run_id": parent["run_id"],
            "parent_dataset_id": parent["dataset_id"],
            "eligible_for_independent_test": False,
            "url": f"{DEV_MLFLOW_URI}/#/experiments/{experiment.experiment_id}/runs/{run.info.run_id}",
        }
        write_json(receipt_path, receipt)
        print(json.dumps(receipt), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=DEFAULT_ROOT)
    parser.add_argument("--source", type=Path, default=DEFAULT_SOURCE)
    options = parser.parse_args()
    publish(options.root, options.source)
