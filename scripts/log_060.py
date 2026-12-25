"""Record developmental calibration, label sensitivity, and host failures without approving a policy."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path

from audit_049 import Document, read, write_once
from evaluate_060 import compare
from mlflow_endpoint import DEV_MLFLOW_URI
from prepare_058 import sha
from prepare_060 import ROOT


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
    result = read(root / "policy-analysis.json")
    assert result["primary_choice"] == {"view": "strict", "cohort": "pooled"}
    assert result["policy_fitted_in_this_run"] and not result["service_approved"]
    source_datasets = read(root / "protocol.json")["source_dataset_ids"]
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
        "source_spec": "060",
        "run_kind": "recorded_output",
        "dataset_role": "posthoc_exploratory_development",
        "primary_view": "strict",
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
        "membership_decision_needed_at_analysis": "true",
    }
    with mlflow.start_run(
        run_name="060-strict-calibration-label-sensitivity-and-host-holdout", tags=tags
    ) as active:
        mlflow.log_params(
            {
                "target_empirical_precision": 0.95,
                "reference_songs": 405,
                "reference_rows": 810,
                "development_windows": 24,
                "metadata_host_groups": 3,
                "original_video_ids": 5,
                "primary_selection_rule": "pooled strict; correct, then fewer wrong, then strictness",
                "host_is_voice_identity_attestation": False,
                "new_datasets": 0,
            }
        )
        metrics = {
            "new_model_inferences": 0,
            "new_reference_vectors": 0,
            "new_human_labels": 0,
            "new_datasets": 0,
            "membership_review_proposals": len(result["review_proposals"]),
        }

        def collect(prefix: str, value: object) -> None:
            if isinstance(value, dict):
                for key, item in value.items():
                    collect(prefix + "_" + str(key), item)
            elif isinstance(value, (float, int)) and not isinstance(value, bool):
                metrics[prefix] = value

        for view, cohorts in result["views"].items():
            for cohort, measured in cohorts.items():
                prefix = view + "_" + cohort
                for key in ("fixed_policy", "rank", "host_holdout", "kinds"):
                    collect(prefix + "_" + key, measured[key])
                collect(prefix + "_fitted", measured["frontier"]["selected"])
                metrics[prefix + "_dominance_witnesses"] = len(measured["confidence_dominance"])
        mlflow.log_metrics(metrics)
        traces = []
        for row in result["rows"]:
            with mlflow.start_span("060-recorded-development-ranking", span_type="RETRIEVER") as span:
                span.set_inputs({key: row[key] for key in ("identity", "video_id", "cohort", "query_sha256")})
                span.set_outputs(row)
                span.set_attributes(
                    {
                        "observation_type": "recorded_ranking",
                        "new_model_inference": False,
                        "stored_vectors_reranked": True,
                        "human_labels_rewritten": False,
                        "independent_evaluation": False,
                        "trace_duration_is_inference_latency": False,
                    }
                )
            traces.append(mlflow.get_last_active_trace_id())
        with mlflow.start_span("060-calibration-readiness", span_type="CHAIN") as summary:
            summary.set_inputs(
                {"analysis_sha256": sha(root / "policy-analysis.json"), "source_dataset_ids": source_datasets}
            )
            summary.set_outputs({key: value for key, value in result.items() if key != "rows"})
            summary.set_attributes(
                {
                    "observation_type": "recorded_development_analysis",
                    "new_model_inference": False,
                    "service_approved": False,
                    "primary_view_changed": False,
                }
            )
        trace_id = mlflow.get_last_active_trace_id()
        mlflow.flush_trace_async_logging()
        trace = mlflow.get_trace(trace_id)
        assert trace is not None
        issue = mlflow.genai.create_issue(
            "060: 카탈로그 표기 충돌과 방송인별 보정 불안정",
            severity=IssueSeverity.MEDIUM,
            description="같은24개/3host에서 원문strict 주후보채움1/12,metadata 보조후보9/13이다. "
            "踊り子/Vaundy 원문목록밖과동일providerID1714599984의odoriko 연결이충돌한다. "
            "원문을유지하고자동으로더좋은뷰를주후보로바꾸지않았다. "
            "metadata host holdout은9/11(81.8%)로목표95%미달이며독립검증이아니다. "
            "새청취/임베딩/모델학습0,라벨정책결정이필요하다.",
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
            source=AssessmentSource(source_type=AssessmentSourceType.CODE, source_id="tracksync-060"),
            evidence=IssueEvidence(
                summary="원문우선주후보·보조뷰·metadata host분리결과와1개검수제안을구분한다.",
                primary_span_id=summary.span_id,
                steps=[
                    IssueEvidenceStep(
                        span_id=summary.span_id,
                        text="strict_fill=1/12; metadata_fill=9/13; "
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
            "ranking_traces": traces,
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
