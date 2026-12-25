"""Record the approved provider-ID interpretation without changing original labels or product policy."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path

from audit_049 import Document, read, write_once
from derive_061 import ROOT
from evaluate_061 import compare
from mlflow_endpoint import DEV_MLFLOW_URI
from prepare_058 import sha


def publish(root: Path = ROOT) -> Document:
    os.environ["MLFLOW_DISABLE_TELEMETRY"] = "true"
    os.environ["MLFLOW_DISABLE_AGENT_HINT"] = "1"
    import mlflow
    from mlflow.entities import AssessmentSource, AssessmentSourceType
    from mlflow.entities.issue import IssueCategory, IssueSeverity
    from mlflow.entities.issue_evidence import IssueEvidence, IssueEvidenceStep
    from mlflow.genai.datasets import get_dataset
    from mlflow.tracking import MlflowClient

    assert compare(root)["reused"]
    result = read(root / "calibration.json")
    assert result["primary_choice"] == {"view": "provider_id_derived", "cohort": "pooled"}
    assert result["policy_fitted_on_consumed_development_data"] and not result["service_approved"]
    source_datasets = read(root / "source-protocol.json")["source_dataset_ids"]
    reserved = {"parents-before.json", "mlflow-input-manifest.json", "mlflow-receipt.json"}
    files = [
        (p, "analysis/" + p.relative_to(root).as_posix())
        for p in sorted(root.rglob("*"))
        if p.is_file() and p.relative_to(root).as_posix() not in reserved
    ]
    files.append((Path(__file__), "code/" + Path(__file__).name))
    paths = [
        Path(f"E:/TrackSync/experiments/review-{n}/mlflow-receipt.json")
        for n in ("046", "047", "049", "050", "052", "054", "055", "056", "057", "058")
    ]
    paths.append(Path("E:/TrackSync/experiments/review-059-recovered/mlflow-receipt.json"))
    paths.append(Path("E:/TrackSync/experiments/review-060/mlflow-receipt.json"))
    parents = [read(path) for path in paths]
    files += [(p, f"parent-receipts/{p.parent.name}/{p.name}") for p in paths]
    inputs = {name: sha(path) for path, name in files}
    checksum = hashlib.sha256(json.dumps(inputs, sort_keys=True).encode()).hexdigest()
    mlflow.set_tracking_uri(DEV_MLFLOW_URI)
    client = MlflowClient()

    def snapshot() -> Document:
        return {
            "runs": {p["run_id"]: client.get_run(p["run_id"]).to_dictionary() for p in parents},
            "datasets": {
                p["dataset_id"]: get_dataset(dataset_id=p["dataset_id"]).to_df().to_json(orient="records")
                for p in parents
                if "dataset_id" in p
            },
            "issues": {
                p["issue_id"]: mlflow.genai.get_issue(p["issue_id"], experiment_id="1").to_dictionary()
                for p in parents
                if "issue_id" in p
            },
        }

    before = snapshot()
    write_once(root / "parents-before.json", before)
    receipt_path = root / "mlflow-receipt.json"
    if receipt_path.exists():
        receipt = read(receipt_path)
        assert (
            receipt["input_sha256"] == checksum
            and client.get_run(receipt["run_id"]).info.status == "FINISHED"
        )
        return {**receipt, "reused": True}
    experiment = client.get_experiment_by_name("TrackSync/recognition-validation")
    assert experiment is not None
    mlflow.set_experiment(experiment_id=experiment.experiment_id)
    tags = {
        "source_spec": "061",
        "run_kind": "recorded_output",
        "dataset_role": "posthoc_exploratory_development",
        "primary_view": "provider_id_derived",
        "primary_cohort": "pooled",
        "policy_fitted_in_this_run": "true",
        "independent_evaluation": "false",
        "service_approved": "false",
        "model_training": "false",
        "human_labels_rewritten": "false",
        "source_dataset_ids": json.dumps(source_datasets, sort_keys=True),
        "mlflow.parentRunId": parents[-1]["run_id"],
        "input_sha256": checksum,
        "publisher_source_sha256": sha(Path(__file__)),
        "provider_id_rule_user_approved": "true",
        "user_decision_sha256": result["decision_sha256"],
    }
    with mlflow.start_run(run_name="061-approved-provider-id-derived-calibration", tags=tags) as active:
        mlflow.log_params(
            {
                "target_empirical_precision": 0.95,
                "reference_songs": 405,
                "reference_rows": 810,
                "development_windows": 24,
                "metadata_host_groups": 3,
                "original_video_ids": 5,
                "primary_selection_rule": "approved provider ID pooled; correct, fewer wrong, strictness",
                "host_is_voice_identity_attestation": False,
                "new_datasets": 0,
            }
        )
        metrics = {
            "new_model_inferences": 0,
            "new_reference_vectors": 0,
            "new_human_labels": 0,
            "new_datasets": 0,
            "provider_id_connections": len(result["identity_connections"]),
        }

        def collect(prefix: str, value: object) -> None:
            if isinstance(value, dict):
                for key, item in value.items():
                    collect(prefix + "_" + str(key), item)
            elif isinstance(value, (float, int)) and not isinstance(value, bool):
                metrics[prefix] = value

        for cohort, measured in result["cohorts"].items():
            prefix = "provider_id_derived_" + cohort
            for key in ("fixed_policy", "rank", "host_holdout", "kinds"):
                collect(prefix + "_" + key, measured[key])
            collect(prefix + "_fitted", measured["frontier"]["selected"])
            metrics[prefix + "_dominance_witnesses"] = len(measured["confidence_dominance"])
        mlflow.log_metrics(metrics)
        traces = []
        for row in read(root / "derived-labels.json")["rows"]:
            with mlflow.start_span("061-recorded-derived-identity", span_type="RETRIEVER") as span:
                span.set_inputs({key: row[key] for key in ("identity", "video_id", "cohort", "query_sha256")})
                span.set_outputs(row)
                span.set_attributes(
                    {
                        "observation_type": "recorded_derived_identity",
                        "new_model_inference": False,
                        "stored_rankings_reused": True,
                        "human_labels_rewritten": False,
                        "independent_evaluation": False,
                        "trace_duration_is_inference_latency": False,
                    }
                )
            traces.append(mlflow.get_last_active_trace_id())
        with mlflow.start_span("061-calibration-readiness", span_type="CHAIN") as summary:
            summary.set_inputs(
                {"analysis_sha256": sha(root / "calibration.json"), "source_dataset_ids": source_datasets}
            )
            summary.set_outputs({key: value for key, value in result.items() if key != "rows"})
            summary.set_attributes(
                {
                    "observation_type": "recorded_development_analysis",
                    "new_model_inference": False,
                    "service_approved": False,
                    "primary_view_changed_after_user_decision": True,
                }
            )
        trace_id = mlflow.get_last_active_trace_id()
        mlflow.flush_trace_async_logging()
        trace = mlflow.get_trace(trace_id)
        assert trace is not None
        issue = mlflow.genai.create_issue(
            "061: 동일 제공자 ID 승인과 파생 보정의 검증 대기",
            severity=IssueSeverity.MEDIUM,
            description="사용자가같은ID는같은곡이라고승인했다. "
            "모든outside5건중유일한검증ID1건을파생연결했고원문은유지했다. "
            "파생보정채움9/13·수락9/9,host분리9/11(81.8%)는개발결과다. "
            "새검증조건을고정했으며독립95%나제품정책으로승인하지않았다.",
            categories=[IssueCategory.CORRECTNESS],
            source_run_id=active.info.run_id,
            experiment_id=experiment.experiment_id,
            last_seen_timestamp=trace.info.request_time,
            metadata={"role": "posthoc_exploratory_development", "service_approved": "false"},
        )
        mlflow.log_issue(
            trace_id=trace_id,
            issue_id=issue.issue_id,
            run_id=active.info.run_id,
            source=AssessmentSource(source_type=AssessmentSourceType.CODE, source_id="tracksync-061"),
            evidence=IssueEvidence(
                summary="승인된ID연결·원문보존·파생후보와metadata host분리결과를구분한다.",
                primary_span_id=summary.span_id,
                steps=[
                    IssueEvidenceStep(
                        span_id=summary.span_id,
                        text="derived_fill=9/13; approved_connections=1; "
                        "host_holdout_precision=9/11; service_approved=false",
                        highlights=["host_holdout_precision=9/11", "service_approved=false"],
                    )
                ],
            ),
        )
        mlflow.flush_trace_async_logging()
        for path, name in files:
            mlflow.log_artifact(str(path), artifact_path=Path(name).parent.as_posix())
        mlflow.log_artifact(str(root / "parents-before.json"), artifact_path="parent-preservation")
        write_once(root / "mlflow-input-manifest.json", inputs)
        mlflow.log_artifact(str(root / "mlflow-input-manifest.json"))
        assert snapshot() == before, "historical MLflow evidence changed"
        receipt = {
            "run_id": active.info.run_id,
            "experiment_id": experiment.experiment_id,
            "source_dataset_ids": source_datasets,
            "identity_traces": traces,
            "summary_trace": trace_id,
            "issue_id": issue.issue_id,
            "input_sha256": checksum,
            "new_datasets": 0,
            "parents_unchanged": True,
            "service_approved": False,
            "independent_evaluation": False,
            "url": f"{DEV_MLFLOW_URI}/#/experiments/{experiment.experiment_id}/runs/{active.info.run_id}",
        }
    write_once(receipt_path, receipt)
    return {**receipt, "reused": False}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT)
    print(json.dumps(publish(parser.parse_args().root)))
