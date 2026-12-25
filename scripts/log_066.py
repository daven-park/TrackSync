"""Preserve fixed Music reference successes and access failures without fabricating a complete comparison."""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path

from audit_049 import Document, read, write_once
from compare_066 import compare
from mlflow_endpoint import DEV_MLFLOW_URI
from prepare_058 import sha
from prepare_066 import ROOT


def publish(root: Path = ROOT) -> Document:
    os.environ["MLFLOW_DISABLE_TELEMETRY"] = "true"
    os.environ["MLFLOW_DISABLE_AGENT_HINT"] = "1"
    import mlflow
    from mlflow.entities import AssessmentSource, AssessmentSourceType
    from mlflow.entities.issue import IssueCategory, IssueSeverity
    from mlflow.entities.issue_evidence import IssueEvidence, IssueEvidenceStep
    from mlflow.genai.datasets import get_dataset
    from mlflow.tracking import MlflowClient

    result = compare(root)
    assert result["reused"] and not result["service_approved"]
    paths = [
        Path(f"E:/TrackSync/experiments/review-{n}/mlflow-receipt.json")
        for n in (
            "046",
            "047",
            "049",
            "050",
            "052",
            "054",
            "055",
            "056",
            "057",
            "058",
            "059-recovered",
            "060",
            "061",
            "062",
            "063",
            "064",
            "065-bilingual",
        )
    ]
    parents = [read(path) for path in paths]
    reserved = {"parents-before.json", "mlflow-input-manifest.json", "mlflow-receipt.json"}
    files = [
        (path, "plan/" + path.relative_to(root).as_posix())
        for path in sorted(root.rglob("*"))
        if path.is_file() and path.relative_to(root).as_posix() not in reserved
    ]
    files.append((Path(__file__), "code/" + Path(__file__).name))
    files += [(path, f"parent-receipts/{path.parent.name}/{path.name}") for path in paths]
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
                if p.get("dataset_id")
            },
            "issues": {
                p["issue_id"]: mlflow.genai.get_issue(p["issue_id"], experiment_id="1").to_dictionary()
                for p in parents
                if p.get("issue_id")
            },
        }

    before = snapshot()
    write_once(root / "parents-before.json", before)
    receipt_path = root / "mlflow-receipt.json"
    if receipt_path.exists():
        saved = read(receipt_path)
        assert saved["input_sha256"] == checksum
        assert client.get_run(saved["run_id"]).info.status == "FINISHED"
        assert snapshot() == before
        return {**saved, "reused": True}
    experiment = client.get_experiment_by_name("TrackSync/recognition-validation")
    assert experiment is not None
    mlflow.set_experiment(experiment_id=experiment.experiment_id)
    tags = {
        "source_spec": "066",
        "run_kind": "recorded_reference_attempt",
        "dataset_role": "posthoc_development_reference_attempt",
        "independent_evaluation": "false",
        "service_approved": "false",
        "model_training": "false",
        "new_query_inferences": "0",
        "mlflow.parentRunId": parents[-1]["run_id"],
        "input_sha256": checksum,
    }
    with mlflow.start_run(run_name="066-qualified-Music-coverage-plan", tags=tags) as active:
        mlflow.log_params(
            {
                "threshold": read(root / "condition.json")["threshold"],
                "base_reference_sha256": sha(root / "base-references.npz"),
                "planned_songs": 408,
                "planned_rows": 816,
                "comparison_executed": result["comparison_executed"],
                "source_gold_dataset_id": read(root / "inputs/gold-mlflow.json")["dataset_id"],
            }
        )
        mlflow.log_metrics(
            {
                "successful_sources": sum(x["status"] == "success" for x in result["source_statuses"]),
                "failed_sources": sum(x["status"] == "failed" for x in result["source_statuses"]),
                "new_reference_vectors": result["new_reference_vectors"],
                "new_model_inferences": result["new_reference_vectors"],
                "new_query_inferences": 0,
                "new_datasets": 0,
            }
        )
        traces = []
        for row in result["source_statuses"]:
            with mlflow.start_span("066-recorded-source-qualification", span_type="CHAIN") as span:
                span.set_inputs({"song_id": row["song_id"]})
                span.set_outputs(row)
                span.set_attributes(
                    {
                        "recorded_reference_attempt": True,
                        "reference_inference_completed": row["status"] == "success",
                        "inference_executed": False,
                        "comparison_executed": result["comparison_executed"],
                        "source_selection_used_query_scores": False,
                        "trace_duration_is_inference_latency": False,
                    }
                )
            traces.append(mlflow.get_last_active_trace_id())
        with mlflow.start_span("066-pre-inference-plan", span_type="CHAIN") as summary:
            summary.set_inputs({"manifest_sha256": sha(root / "manifest.json")})
            summary.set_outputs(result)
            summary.set_attributes(
                {"service_approved": False, "independent_evaluation": False, "audio_access_verified": False}
            )
        trace_id = mlflow.get_last_active_trace_id()
        mlflow.flush_trace_async_logging()
        trace = mlflow.get_trace(trace_id)
        assert trace is not None
        issue = mlflow.genai.create_issue(
            "065: 공식 Music metadata 확인과 실제 참조 추론 대기",
            severity=IssueSeverity.MEDIUM,
            description="3곡고정Music시도에서2곡4벡터성공, Dried Flower는Video unavailable로실패했다. "
            "408/816인덱스와8query성능비교는실행하지않았다. "
            "실패/원본조건을보존하며부분성공을완성성능으로보이지않는다.",
            categories=[IssueCategory.CORRECTNESS],
            source_run_id=active.info.run_id,
            experiment_id=experiment.experiment_id,
            last_seen_timestamp=trace.info.request_time,
            metadata={"role": "recorded_reference_attempt", "service_approved": "false"},
        )
        mlflow.log_issue(
            trace_id=trace_id,
            issue_id=issue.issue_id,
            run_id=active.info.run_id,
            source=AssessmentSource(source_type=AssessmentSourceType.CODE, source_id="tracksync-066"),
            evidence=IssueEvidence(
                summary="2곡4벡터성공·1접근실패·부분조건의비교는차단했다.",
                primary_span_id=summary.span_id,
                steps=[
                    IssueEvidenceStep(
                        span_id=summary.span_id,
                        text="successful_sources=2; failed_sources=1; comparison_executed=false",
                        highlights=["failed_sources=1", "comparison_executed=false"],
                    )
                ],
            ),
        )
        mlflow.flush_trace_async_logging()
        for path, name in files:
            mlflow.log_artifact(str(path), artifact_path=Path(name).parent.as_posix())
        write_once(root / "mlflow-input-manifest.json", inputs)
        mlflow.log_artifact(str(root / "mlflow-input-manifest.json"))
        mlflow.log_artifact(str(root / "parents-before.json"), artifact_path="parent-preservation")
        assert snapshot() == before
        saved = {
            "run_id": active.info.run_id,
            "experiment_id": experiment.experiment_id,
            "reference_traces": traces,
            "summary_trace": trace_id,
            "issue_id": issue.issue_id,
            "input_sha256": checksum,
            "parents_unchanged": True,
            "new_datasets": 0,
            "new_reference_vectors": result["new_reference_vectors"],
            "comparison_executed": result["comparison_executed"],
            "status": result["status"],
            "new_model_inferences": result["new_reference_vectors"],
            "service_approved": False,
            "independent_evaluation": False,
            "url": f"{DEV_MLFLOW_URI}/#/experiments/{experiment.experiment_id}/runs/{active.info.run_id}",
        }
    write_once(receipt_path, saved)
    return {**saved, "reused": False}


if __name__ == "__main__":
    print(json.dumps(publish()), flush=True)
