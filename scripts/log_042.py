"""Publish a replay as development diagnostics, retaining scope and label provenance."""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path

from assist_037 import write_json
from compare_042 import records_and_actions
from diagnose_042 import DEFAULT_ROOT, read_json, sha, verify_inputs
from mlflow_endpoint import DEV_MLFLOW_URI


def publish(root: Path) -> None:
    os.environ["MLFLOW_DISABLE_TELEMETRY"] = "true"
    os.environ["MLFLOW_DISABLE_AGENT_HINT"] = "1"
    import mlflow
    from mlflow.genai.datasets import create_dataset, get_dataset
    from mlflow.tracking import MlflowClient

    verify_inputs(root)
    files = [
        path
        for path in root.rglob("*")
        if path.is_file() and not path.name.startswith("mlflow-") and "temporary" not in path.parts
    ]
    manifest = {path.relative_to(root).as_posix(): sha(path) for path in sorted(files)}
    write_json(root / "mlflow-input-manifest.json", manifest)
    fingerprint = sha(root / "mlflow-input-manifest.json")
    receipt_path = root / "mlflow-receipt.json"
    if receipt_path.exists():
        previous = read_json(receipt_path)
        if previous["input_sha256"] == fingerprint:
            print(json.dumps(previous), flush=True)
            return
    protocol = read_json(root / "protocol.json")
    synthetic = protocol.get("synthetic", False)
    models = {model: read_json(root / "results" / (model + ".json")) for model in ("clews", "cqtnet")}
    comparison = read_json(root / "results/comparison.json")
    records, actions = records_and_actions(root)
    latest = {a.item_id: a for a in sorted(actions, key=lambda a: a.recorded_at)}
    mlflow.set_tracking_uri(DEV_MLFLOW_URI)
    client = MlflowClient()
    experiment = client.get_experiment_by_name(
        "TrackSync/tooling-validation" if synthetic else "TrackSync/recognition-validation"
    )
    assert experiment is not None
    mlflow.set_experiment(experiment_id=experiment.experiment_id)
    parent = read_json(Path(protocol["source_root"]) / "mlflow-receipt.json")["run_id"]
    tags = {
        "source_spec": "042",
        "dataset_role": "assisted_development_diagnostic",
        "eligible_for_independent_test": "false",
        "eligible_for_final_test": "false",
        "synthetic": str(synthetic).lower(),
        "run_kind": "recorded_output",
        "parent_analysis_run": parent,
        "input_sha256": fingerprint,
        "primary_scope": "reviewed_preview_only",
        "label_exposure": "reference_expansion_selected_after_human_review",
        "training": "false",
        "threshold_tuning": "false",
    }
    with mlflow.start_run(
        experiment_id=experiment.experiment_id, run_name="042-frozen-400-vs-expanded", tags=tags
    ) as run:
        mlflow.log_params(
            {
                "threshold": protocol["threshold"],
                "margin": protocol["margin"],
                "window_agreement": protocol["window_agreement"],
                "window": 20,
                "hop": 10,
                "distance": protocol["distance"],
                "primary_model": "clews",
                "secondary_model": "cqtnet",
            }
        )
        metrics = {
            "frozen_candidate_count": len(records),
            "human_reviewed_items": len(latest),
            "confirmed_song_items": sum(a.decision.value in ("confirm", "correct") for a in latest.values()),
            "unsure_items": sum(a.decision.value == "unsure" for a in latest.values()),
        }
        for model, data in models.items():
            metrics[model + "_base_songs"] = data["base_songs"]
            metrics[model + "_expanded_songs"] = data["expanded_songs"]
            for condition, ranks in data["summary"].items():
                for key, value in ranks.items():
                    if value is not None:
                        metrics[model + "_" + condition + "_reviewed_" + key] = value
        for condition, counts in comparison["full_candidate_acceptance"].items():
            for key, value in counts["guarded"].items():
                # Counts disclose unresolved and unreviewed cases; do not publish a 1/1 as "auto accuracy".
                if key != "precision":
                    metrics[condition + "_full_guarded_" + key] = value
        mlflow.log_metrics(metrics)
        by_model = {model: {row["item_id"]: row for row in data["rows"]} for model, data in models.items()}
        traces = []
        for record in records:
            identity = record.candidate.item_id
            with mlflow.start_span("042-recorded-retrieval-comparison", span_type="RETRIEVER") as span:
                span.set_inputs(
                    {
                        "item_id": identity,
                        "video_id": record.candidate.video_id,
                        "preview_start": record.preview_start,
                        "preview_end": record.preview_end,
                        "candidate_start": record.candidate.start,
                        "candidate_end": record.candidate.end,
                    }
                )
                span.set_outputs({model: rows[identity] for model, rows in by_model.items()})
                span.set_attributes(
                    {
                        "observation_type": "recorded_output",
                        "inference_reexecuted_in_trace": False,
                        "eligible_for_independent_test": False,
                        "scope": "preview_primary_and_whole_candidate_secondary",
                        "human_decision": latest[identity].decision.value
                        if identity in latest
                        else "unreviewed",
                    }
                )
            traces.append(mlflow.get_last_active_trace_id())
        dataset = create_dataset(
            name="tracksync_042_assisted_preview_" + fingerprint[:12],
            experiment_id=experiment.experiment_id,
            tags={
                **tags,
                "label_scope": "reviewed_preview_identity_only",
                "label_source": "human_review_actions",
            },
        )
        dataset_rows = []
        for record in records:
            action = latest.get(record.candidate.item_id)
            if action is not None and action.decision.value in ("confirm", "correct"):
                dataset_rows.append(
                    {
                        "inputs": {
                            "item_id": record.candidate.item_id,
                            "video_id": record.candidate.video_id,
                            "start": record.preview_start,
                            "end": record.preview_end,
                        },
                        "expectations": {"song_id": action.song_id},
                        "tags": {
                            "dataset_role": "assisted_development_diagnostic",
                            "eligible_for_independent_test": "false",
                            "source_actor": action.actor,
                            "source_reviewed_at": action.recorded_at.isoformat(),
                            "scope": "reviewed_preview_identity_only",
                        },
                    }
                )
        dataset.merge_records(dataset_rows)
        assert len(get_dataset(dataset_id=dataset.dataset_id).to_df()) == len(dataset_rows)
        for path in files:
            relative = path.relative_to(root)
            mlflow.log_artifact(str(path), artifact_path=(Path("evidence") / relative.parent).as_posix())
        mlflow.log_artifact(str(root / "mlflow-input-manifest.json"))
        mlflow.log_artifact(__file__, artifact_path="code")
        receipt = {
            "run_id": run.info.run_id,
            "dataset_id": dataset.dataset_id,
            "dataset_rows": len(dataset_rows),
            "traces": traces,
            "input_sha256": fingerprint,
            "eligible_for_independent_test": False,
            "url": f"{DEV_MLFLOW_URI}/#/experiments/{experiment.experiment_id}/runs/{run.info.run_id}",
        }
        write_json(receipt_path, receipt)
        print(json.dumps(receipt), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=DEFAULT_ROOT)
    publish(parser.parse_args().root)
