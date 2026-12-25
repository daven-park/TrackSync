"""Record a development-only retrieval audit without modifying its parent evaluations."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path

from audit_049 import Document, read, sha, write_once
from diagnose_050 import AUDIT, DEFAULT_ROOT, SOURCE, generate
from mlflow_endpoint import DEV_MLFLOW_URI


def publish(root: Path) -> Document:
    os.environ["MLFLOW_DISABLE_TELEMETRY"] = "true"
    os.environ["MLFLOW_DISABLE_AGENT_HINT"] = "1"
    import mlflow
    from mlflow.genai.datasets import get_dataset
    from mlflow.tracking import MlflowClient

    assert generate(root)["reused"] is True
    files = [
        root / name
        for name in ("manifest.json", "diagnostic.json", "receipt.json", "service-target-decision.json")
    ]
    files += [Path(__file__), SOURCE / "mlflow-receipt.json", AUDIT / "mlflow-receipt.json"]
    files += [Path("E:/TrackSync/experiments/review-046/mlflow-receipt.json")]
    inputs = {str(file.resolve()): sha(file) for file in files}
    checksum = hashlib.sha256(json.dumps(inputs, sort_keys=True).encode()).hexdigest()
    mlflow.set_tracking_uri(DEV_MLFLOW_URI)
    client = MlflowClient()
    parents = [read(path) for path in files[-3:]]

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
    path = root / "mlflow-receipt.json"
    if path.exists():
        saved = read(path)
        assert saved["input_sha256"] == checksum
        assert client.get_run(saved["run_id"]).info.status == "FINISHED"
        return {**saved, "reused": True}
    experiment = client.get_experiment_by_name("TrackSync/recognition-validation")
    assert experiment is not None
    mlflow.set_experiment(experiment_id=experiment.experiment_id)
    diagnostic = read(root / "diagnostic.json")
    decision = read(root / "service-target-decision.json")
    assert decision["selected_target_precision"] == 0.95 and decision["service_approved"] is False
    parent = read(AUDIT / "mlflow-receipt.json")
    tags = {
        "source_spec": "050",
        "run_kind": "recorded_output",
        "dataset_role": "development_failure_diagnostic",
        "source_test_consumed": "true",
        "independent_evaluation": "false",
        "inference_executed": "false",
        "service_approved": "false",
        "primary_result_unchanged": "true",
        "training": "false",
        "mlflow.parentRunId": parent["run_id"],
        "source_dataset_id": parent["dataset_id"],
        "input_sha256": checksum,
        "precision_goal_source": "explicit_user_choice_not_current_performance",
    }
    with mlflow.start_run(
        experiment_id=experiment.experiment_id, run_name="050-recorded-development-retrieval-audit", tags=tags
    ) as active:
        target = diagnostic["target"]
        mlflow.log_params(
            {
                "target_precision": 0.95,
                "acceptance_rule_changed": False,
                "source_windows": diagnostic["parity"]["windows"],
                "reference_songs": 405,
                "reference_vectors": 810,
                "preview_song_offset_known": False,
                "audio_content_listened_by_agent": False,
            }
        )
        mlflow.log_metrics(
            {
                "stored_vector_recalculations": 5,
                "new_inferences": 0,
                "primary_evaluations_added": 0,
                "raw_parity_max_error": diagnostic["parity"]["maximum_absolute_difference"]["raw"],
                "cosine_parity_max_error": diagnostic["parity"]["maximum_absolute_difference"]["cosine"],
                "yours_raw_rank": target["raw_rank"],
                "yours_cosine_rank": target["cosine_rank"],
                "preview_duration_fraction": target["preview_duration_fraction"],
                "geometry_max_residual": target["maximum_geometry_residual"],
            }
        )
        traces = []
        for row in diagnostic["rows"]:
            with mlflow.start_span("050-recorded-score-reproduction", span_type="RETRIEVER") as span:
                span.set_inputs(
                    {"identity": row["identity"], "source_result_sha256": sha(SOURCE / "test-results.json")}
                )
                span.set_outputs(row)
                span.set_attributes(
                    {
                        "observation_type": "recorded_output",
                        "new_inference": False,
                        "source_test_consumed": True,
                        "trace_duration_is_inference_latency": False,
                    }
                )
            traces.append(mlflow.get_last_active_trace_id())
        with mlflow.start_span("050-geometry-and-readiness", span_type="CHAIN") as span:
            span.set_inputs({"target": target["song_id"]})
            span.set_outputs(
                {
                    "target_geometry": target,
                    "selected_precision_goal": 0.95,
                    "service_approved": False,
                    "cause_confirmed": False,
                }
            )
            span.set_attributes({"observation_type": "recorded_output", "inference_executed": False})
        summary_trace = mlflow.get_last_active_trace_id()
        mlflow.flush_trace_async_logging()
        for file in files:
            mlflow.log_artifact(str(file), artifact_path="development-evidence")
        mlflow.log_artifact(str(root / "parents-before.json"), artifact_path="parent-preservation")
        for file in Path("specs/050-retrieval-failure-audit").glob("*.md"):
            mlflow.log_artifact(str(file), artifact_path="documentation-at-publication")
        write_once(root / "mlflow-input-manifest.json", inputs)
        mlflow.log_artifact(str(root / "mlflow-input-manifest.json"))
        assert snapshot() == before, "parent MLflow evidence changed"
        saved = {
            "run_id": active.info.run_id,
            "experiment_id": experiment.experiment_id,
            "recorded_window_traces": traces,
            "summary_trace": summary_trace,
            "input_sha256": checksum,
            "parent_runs_datasets_issues_unchanged": True,
            "new_datasets_created": 0,
            "source_dataset_id": parent["dataset_id"],
            "independent_evaluation": False,
            "new_inferences": 0,
            "url": f"{DEV_MLFLOW_URI}/#/experiments/{experiment.experiment_id}/runs/{active.info.run_id}",
        }
    write_once(path, saved)
    return {**saved, "reused": False}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=DEFAULT_ROOT)
    print(json.dumps(publish(parser.parse_args().root)))
