"""Publish a separate post-test interpretation, preserving the original primary MLflow evidence."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path

from audit_049 import DEFAULT_ROOT, Document, read, run, sha, write_once
from mlflow_endpoint import DEV_MLFLOW_URI


def publish(root: Path) -> Document:
    os.environ["MLFLOW_DISABLE_TELEMETRY"] = "true"
    os.environ["MLFLOW_DISABLE_AGENT_HINT"] = "1"
    import mlflow
    from mlflow.entities import AssessmentSource, AssessmentSourceType
    from mlflow.entities.assessment import IssueReference
    from mlflow.entities.issue import IssueCategory, IssueSeverity
    from mlflow.entities.issue_evidence import IssueEvidence, IssueEvidenceStep
    from mlflow.genai.datasets import create_dataset, get_dataset
    from mlflow.tracking import MlflowClient

    inputs = read(root / "manifest.json")["inputs"]
    verified = run(
        root,
        *(
            Path(inputs[name]["path"])
            for name in ("primary", "proposal", "confirmation", "catalog", "protected_manifest")
        ),
    )
    assert verified["reused"] is True
    primary_root = Path(inputs["primary"]["path"]).parent
    parent = read(primary_root / "mlflow-receipt.json")
    preparation = read(primary_root.parent / "review-046/mlflow-receipt.json")
    diagnostic = read(root / "diagnostic.json")
    source_files = [
        root / name for name in ("manifest.json", "identity-mapping.json", "diagnostic.json", "receipt.json")
    ]
    source_files += [Path(inputs[name]["path"]) for name in ("confirmation", "proposal", "analysis_code")]
    source_files += [Path(__file__)]
    file_manifest = {str(path.resolve()): sha(path) for path in source_files}
    checksum = hashlib.sha256(json.dumps(file_manifest, sort_keys=True).encode()).hexdigest()
    mlflow.set_tracking_uri(DEV_MLFLOW_URI)
    client = MlflowClient()

    def parent_snapshot() -> Document:
        return {
            "run": client.get_run(parent["run_id"]).to_dictionary(),
            "issue": mlflow.genai.get_issue(parent["issue_id"], experiment_id="1").to_dictionary(),
            "datasets": {
                dataset_id: get_dataset(dataset_id=dataset_id).to_df().to_json(orient="records")
                for dataset_id in (parent["dataset_id"], preparation["dataset_id"])
            },
        }

    before = parent_snapshot()
    snapshot_path = root / "parent-mlflow-snapshot.json"
    write_once(snapshot_path, before)
    receipt_path = root / "mlflow-receipt.json"
    if receipt_path.exists():
        saved = read(receipt_path)
        assert saved["input_sha256"] == checksum
        assert client.get_run(saved["run_id"]).info.status == "FINISHED"
        assert len(get_dataset(dataset_id=saved["dataset_id"]).to_df()) == 5
        return {**saved, "reused": True}
    experiment = client.get_experiment_by_name("TrackSync/recognition-validation")
    assert experiment is not None
    tags = {
        "source_spec": "049",
        "dataset_role": "post_test_diagnostic_not_independent",
        "run_kind": "recorded_output",
        "independent_evaluation": "false",
        "training": "false",
        "service_approved": "false",
        "inference_reexecuted": "false",
        "primary_result_unchanged": "true",
        "mlflow.parentRunId": parent["run_id"],
        "parent_primary_dataset": parent["dataset_id"],
        "parent_preparation_dataset": preparation["dataset_id"],
        "confirmation_after_primary_results_seen": "true",
        "semantic_confirmation": "explicit_user_reply",
        "new_inferences": "0",
        "confirmation_sha256": inputs["confirmation"]["sha256"],
        "primary_result_sha256": inputs["primary"]["sha256"],
        "input_sha256": checksum,
    }
    mlflow.set_experiment(experiment_id=experiment.experiment_id)
    with mlflow.start_run(
        experiment_id=experiment.experiment_id,
        run_name="049-post-test-confirmed-identity-diagnostic",
        tags=tags,
    ) as active:
        mlflow.log_params(
            {
                "known_original": 1,
                "known_confirmed_after_test": 2,
                "still_declared_outside": 2,
                "scope": "post-test interpretation of the same 5 selected 20s windows",
                "acceptance_decisions": "frozen_047_unchanged",
                "new_model_inferences": 0,
                "primary_evaluations_added": 0,
                "cosine_precision_denominator": 1,
                "known_fill_denominator": 3,
                "unknown_acceptance_denominator": 2,
            }
        )
        summary = diagnostic["post_test_summary"]
        metrics = {
            "post_test_windows": summary["windows"],
            "new_inferences": 0,
            "primary_evaluations_added": 0,
        }
        for name in ("raw_known_rank", "cosine_known_rank"):
            metrics.update(
                {
                    f"post_test_{name}_{key}": value
                    for key, value in summary[name].items()
                    if value is not None
                }
            )
        for policy, values in summary["policies"].items():
            metrics.update(
                {f"post_test_{policy}_{key}": value for key, value in values.items() if value is not None}
            )
        metrics.update({f"post_test_{kind}_windows": count for kind, count in summary["kinds"].items()})
        mlflow.log_metrics(metrics)
        dataset = create_dataset(
            name="tracksync_049_post_test_identity_" + checksum[:12],
            experiment_id=experiment.experiment_id,
            tags=tags,
        )
        records, traces = [], []
        for row in diagnostic["rows"]:
            expectations = {
                "original_declaration": row["original_span"],
                "strict_primary_resolution": row["primary_resolution"],
                "post_test_resolution": {key: row[key] for key in ("kind", "song_id", "identity_source")},
                "confirmation_sha256": inputs["confirmation"]["sha256"],
                "is_new_independent_label": False,
                "predictions_seen_at_correction": True,
            }
            record_inputs = {
                "identity": row["identity"],
                "primary_result_sha256": inputs["primary"]["sha256"],
            }
            records.append({"inputs": record_inputs, "expectations": expectations, "tags": tags})
            with mlflow.start_span("049-recorded-post-test-window", span_type="CHAIN") as span:
                span.set_inputs(record_inputs)
                span.set_outputs(row)
                span.set_attributes(
                    {
                        "observation_type": "recorded_output",
                        "inference_reexecuted": False,
                        "trace_duration_is_inference_latency": False,
                        "independent_evaluation": False,
                    }
                )
            traces.append(mlflow.get_last_active_trace_id())
        dataset.merge_records(records)
        assert len(get_dataset(dataset_id=dataset.dataset_id).to_df()) == 5
        with mlflow.start_span("049-post-test-readiness", span_type="CHAIN") as readiness:
            readiness.set_inputs({"confirmation_sha256": inputs["confirmation"]["sha256"]})
            readiness.set_outputs(
                {
                    "confirmed_identities": 2,
                    "original_known": 1,
                    "service_approved": False,
                    "known_correct_fill": "1/3 cosine, 0/3 raw",
                    "independent_evaluation": False,
                }
            )
            readiness.set_attributes({"observation_type": "recorded_output", "inference_executed": False})
        trace_id = mlflow.get_last_active_trace_id()
        mlflow.flush_trace_async_logging()
        trace = mlflow.get_trace(trace_id)
        assert trace is not None
        issue = mlflow.genai.create_issue(
            "049: 두 곡 정체 확인 완료 · 서비스 검증은 보류",
            severity=IssueSeverity.MEDIUM,
            categories=[IssueCategory.CORRECTNESS],
            description=(
                "사람의 명시적 답변으로 두 곡 정체를 별도 확인했다. 기존 최초 결과는 불변이다. "
                "사후 해석의 known3에서 top1은 raw/cosine 모두2/3, top5는2/3·3/3이다. "
                "cosine수락은1/5이며 맞은수락1/1은 소표본이다. known채움1/3, yours raw13위/cosine5위, "
                "raw보정overlap에 따른전부거절과단일방송/선정편향/전체SEG미평가가남아 "
                "서비스승인근거는부족하다."
            ),
            source_run_id=active.info.run_id,
            experiment_id=experiment.experiment_id,
            last_seen_timestamp=trace.info.request_time,
            metadata={
                "parent_issue_id": parent["issue_id"],
                "semantic_confirmation_complete": "true",
                "primary_result_unchanged": "true",
                "independent_evaluation": "false",
            },
        )
        mlflow.log_issue(
            trace_id=trace_id,
            issue_id=issue.issue_id,
            run_id=active.info.run_id,
            source=AssessmentSource(source_type=AssessmentSourceType.CODE, source_id="tracksync-049"),
            evidence=IssueEvidence(
                summary="정체 확인은 완료됐으나 사후 소표본 진단이며 서비스 검증은 보류다.",
                primary_span_id=readiness.span_id,
                steps=[
                    IssueEvidenceStep(
                        span_id=readiness.span_id,
                        text="confirmed=2; cosine_correct_fill=1/3; new_inferences=0",
                        highlights=["cosine_correct_fill=1/3"],
                    )
                ],
            ),
        )
        mlflow.flush_trace_async_logging()
        checked = mlflow.get_trace(trace_id)
        assert checked is not None and any(
            isinstance(a, IssueReference) and a.issue_id == issue.issue_id for a in checked.info.assessments
        )
        for path in source_files:
            mlflow.log_artifact(str(path), artifact_path="post-test-evidence")
        mlflow.log_artifact(str(snapshot_path), artifact_path="parent-preservation")
        write_once(root / "mlflow-input-manifest.json", file_manifest)
        mlflow.log_artifact(str(root / "mlflow-input-manifest.json"))
        assert parent_snapshot() == before, "primary MLflow evidence changed"
        saved = {
            "run_id": active.info.run_id,
            "dataset_id": dataset.dataset_id,
            "dataset_rows": 5,
            "recorded_window_traces": traces,
            "readiness_trace": trace_id,
            "issue_id": issue.issue_id,
            "input_sha256": checksum,
            "parent_primary_run": parent["run_id"],
            "parent_run_dataset_issue_unchanged": True,
            "parent_preparation_dataset_unchanged": True,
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
