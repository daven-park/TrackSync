"""Preserve the metadata-qualified Music source plan before new reference inference."""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path

from audit_049 import Document, read, write_once
from mlflow_endpoint import DEV_MLFLOW_URI
from prepare_058 import sha
from prepare_065_bilingual import ROOT, verify


def publish(root: Path = ROOT) -> Document:
    os.environ["MLFLOW_DISABLE_TELEMETRY"] = "true"
    os.environ["MLFLOW_DISABLE_AGENT_HINT"] = "1"
    import mlflow
    from mlflow.entities import AssessmentSource, AssessmentSourceType
    from mlflow.entities.issue import IssueCategory, IssueSeverity
    from mlflow.entities.issue_evidence import IssueEvidence, IssueEvidenceStep
    from mlflow.genai.datasets import get_dataset
    from mlflow.tracking import MlflowClient

    result = verify(root)
    assert not read(root / "protocol.json")["service_approved"]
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
        "source_spec": "065",
        "run_kind": "metadata_only_reference_plan",
        "dataset_role": "posthoc_development_pre_inference_plan",
        "independent_evaluation": "false",
        "service_approved": "false",
        "model_training": "false",
        "new_inferences": "0",
        "mlflow.parentRunId": parents[-1]["run_id"],
        "input_sha256": checksum,
    }
    with mlflow.start_run(run_name="065-qualified-Music-coverage-plan", tags=tags) as active:
        mlflow.log_params(
            {
                "threshold": read(root / "condition.json")["threshold"],
                "base_reference_sha256": sha(root / "base-references.npz"),
                "source_policy": "official Music ATV; exact same-ID locale or bilingual concatenation",
                "audio_access_verified": False,
            }
        )
        mlflow.log_metrics(
            {
                "planned_songs": result["candidate_songs"],
                "planned_rows": result["candidate_rows"],
                "metadata_ready_sources": sum(x["status"] == "ready" for x in result["sources"]),
                "held_sources": sum(x["status"] == "held" for x in result["sources"]),
                "new_model_inferences": 0,
                "new_reference_vectors": 0,
                "new_datasets": 0,
            }
        )
        traces = []
        for row in result["sources"]:
            with mlflow.start_span("065-recorded-source-qualification", span_type="CHAIN") as span:
                span.set_inputs({"key": row["key"], "video_id": row["video_id"]})
                span.set_outputs(row)
                span.set_attributes(
                    {
                        "metadata_only": True,
                        "inference_executed": False,
                        "audio_access_verified": False,
                        "source_selection_used_query_scores": False,
                        "trace_duration_is_inference_latency": False,
                    }
                )
            traces.append(mlflow.get_last_active_trace_id())
        with mlflow.start_span("065-pre-inference-plan", span_type="CHAIN") as summary:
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
            description="3곡의공식Music ATV/동일AppleID/앨범/길이를검증했다. "
            "첫strict2ready/1held계획은보존하고동일ID이중언어정확결합의별도3ready조건을잠갔다. "
            "계획은408곡816행이며새추론0이다. Music player 비로그인UNPLAYABLE응답과실제오디오접근을구분한다. "
            "실제music_url 수집/embedding성공여부는후속실험에서기록한다.",
            categories=[IssueCategory.CORRECTNESS],
            source_run_id=active.info.run_id,
            experiment_id=experiment.experiment_id,
            last_seen_timestamp=trace.info.request_time,
            metadata={"role": "metadata_only_pre_inference", "service_approved": "false"},
        )
        mlflow.log_issue(
            trace_id=trace_id,
            issue_id=issue.issue_id,
            run_id=active.info.run_id,
            source=AssessmentSource(source_type=AssessmentSourceType.CODE, source_id="tracksync-065"),
            evidence=IssueEvidence(
                summary="metadata준비3·계획408/816·actualaudio미검증·추론0이다.",
                primary_span_id=summary.span_id,
                steps=[
                    IssueEvidenceStep(
                        span_id=summary.span_id,
                        text="ready_metadata=3; inference=0; audio_access=unverified",
                        highlights=["inference=0", "audio_access=unverified"],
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
            "qualification_traces": traces,
            "summary_trace": trace_id,
            "issue_id": issue.issue_id,
            "input_sha256": checksum,
            "parents_unchanged": True,
            "new_datasets": 0,
            "new_model_inferences": 0,
            "service_approved": False,
            "independent_evaluation": False,
            "url": f"{DEV_MLFLOW_URI}/#/experiments/{experiment.experiment_id}/runs/{active.info.run_id}",
        }
    write_once(receipt_path, saved)
    return {**saved, "reused": False}


if __name__ == "__main__":
    print(json.dumps(publish()), flush=True)
