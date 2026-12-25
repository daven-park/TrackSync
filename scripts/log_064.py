"""Append sealed human labels and a development diagnosis without rewriting prior collections."""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path

from analyze_064 import compare
from audit_049 import Document, read, write_once
from mlflow_endpoint import DEV_MLFLOW_URI
from prepare_058 import sha
from prepare_064 import ROOT


def publish(root: Path = ROOT) -> Document:
    os.environ["MLFLOW_DISABLE_TELEMETRY"] = "true"
    os.environ["MLFLOW_DISABLE_AGENT_HINT"] = "1"
    import mlflow
    from mlflow.entities import AssessmentSource, AssessmentSourceType
    from mlflow.entities.issue import IssueCategory, IssueSeverity
    from mlflow.entities.issue_evidence import IssueEvidence, IssueEvidenceStep
    from mlflow.genai.datasets import create_dataset, get_dataset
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
        )
    ]
    parents = [read(path) for path in paths]
    reserved = {"parents-before.json", "mlflow-input-manifest.json", "mlflow-receipt.json"}
    files = [
        (path, "diagnostic/" + path.relative_to(root).as_posix())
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
        frame = get_dataset(dataset_id=saved["dataset_id"]).to_df()
        expected = {row["identity"]: row["original_span"] for row in result["rows"]}
        assert len(frame) == 8 and all(
            row["expectations"]["original_span"] == expected[row["inputs"]["identity"]]
            for _, row in frame.iterrows()
        )
        assert snapshot() == before
        return {**saved, "reused": True}
    experiment = client.get_experiment_by_name("TrackSync/recognition-validation")
    assert experiment is not None
    mlflow.set_experiment(experiment_id=experiment.experiment_id)
    tags = {
        "source_spec": "064",
        "run_kind": "recorded_development_diagnostic",
        "dataset_role": "posthoc_sealed_rejection_diagnostic",
        "independent_evaluation": "false",
        "service_approved": "false",
        "model_training": "false",
        "labels_from_model": "false",
        "human_labels_rewritten": "false",
        "mlflow.parentRunId": parents[-1]["run_id"],
        "input_sha256": checksum,
        "source_unreviewed_dataset_id": parents[-1]["dataset_id"],
    }
    with mlflow.start_run(run_name="064-sealed-rejection-cause-diagnosis", tags=tags) as active:
        mlflow.log_params(
            {
                "threshold": 0.5815728306770325,
                "reference_songs": 405,
                "reference_vectors": 810,
                "source_seal": result["source_seal"],
                "evidence_role": "purposeful_development_diagnosis",
                "precision_is_defined": result["approved"]["fixed_policy"]["observed_precision"] is not None,
            }
        )
        kinds = result["approved"]["kinds"]
        mlflow.log_metrics(
            {
                "sealed_human_windows": 8,
                "known": kinds["known"],
                "outside": kinds["unknown"],
                "non_singing": kinds["non_singing"],
                "accepted": result["approved"]["fixed_policy"]["accepted_labeled"],
                "outside_rejected": result["approved"]["outside_rejected"],
                "non_singing_rejected": result["approved"]["non_singing_rejected"],
                "new_model_inferences": 0,
                "new_reference_vectors": 0,
                "agent_created_human_labels": 0,
                "identity_connections": len(result["identity_connections"]),
                "coverage_candidates": len(result["coverage_candidates"]),
            }
        )
        dataset = create_dataset(
            name="tracksync_064_sealed_diagnostics_" + checksum[:12],
            experiment_id=experiment.experiment_id,
            tags=tags,
        )
        records, traces = [], []
        for row in result["rows"]:
            records.append(
                {
                    "inputs": {
                        "identity": row["identity"],
                        "video_id": row["video_id"],
                        "chapter_index": row["chapter_index"],
                        "start": row["start"],
                        "end": row["end"],
                        "query_sha256": row["query_sha256"],
                    },
                    "expectations": {
                        "original_span": row["original_span"],
                        "strict_identity": row["strict_resolved"],
                        "review_sha256": result["source_seal"],
                    },
                    "tags": {
                        "role": "posthoc_development_diagnostic",
                        "label_source": "sealed_human_attestation",
                    },
                }
            )
            with mlflow.start_span("064-recorded-sealed-diagnostic", span_type="RETRIEVER") as span:
                span.set_inputs(
                    {key: row[key] for key in ("identity", "video_id", "selection_reason", "query_sha256")}
                )
                span.set_outputs(row)
                span.set_attributes(
                    {
                        "inference_executed": False,
                        "stored_query_and_scores_reused": True,
                        "trace_duration_is_inference_latency": False,
                        "label_source": "sealed_human_attestation",
                        "original_human_label_modified": False,
                        "independent_evaluation": False,
                    }
                )
            traces.append(mlflow.get_last_active_trace_id())
        dataset.merge_records(records)
        frame = get_dataset(dataset_id=dataset.dataset_id).to_df()
        assert len(frame) == 8
        with mlflow.start_span("064-rejection-cause-summary", span_type="CHAIN") as summary:
            summary.set_inputs(
                {"source_seal": result["source_seal"], "diagnosis_sha256": sha(root / "diagnosis.json")}
            )
            summary.set_outputs(
                {
                    key: value
                    for key, value in result.items()
                    if key not in ("rows", "numeric_replay", "reused")
                }
            )
            summary.set_attributes(
                {
                    "known_rank_evaluable": result["approved"]["known_rank_evaluable"],
                    "service_approved": False,
                    "independent_evaluation": False,
                }
            )
        trace_id = mlflow.get_last_active_trace_id()
        mlflow.flush_trace_async_logging()
        trace = mlflow.get_trace(trace_id)
        assert trace is not None
        issue = mlflow.genai.create_issue(
            "064: 카탈로그 범위와 실제 가창 표본 부족",
            severity=IssueSeverity.MEDIUM,
            description="봉인8개는목록밖가창3/토크4/BGM1이며405곡동결ID연결0이다. "
            "가창3은catalog coverage후보로남긴다. 수락0/known0이므로정밀도/검색정확도는정의할수없다. "
            "목록밖3/비가창5거절은목적성개발표본의조건부진단이며전체47/운영95%로확대하지않는다.",
            categories=[IssueCategory.CORRECTNESS],
            source_run_id=active.info.run_id,
            experiment_id=experiment.experiment_id,
            last_seen_timestamp=trace.info.request_time,
            metadata={"role": "posthoc_development_diagnostic", "service_approved": "false"},
        )
        mlflow.log_issue(
            trace_id=trace_id,
            issue_id=issue.issue_id,
            run_id=active.info.run_id,
            source=AssessmentSource(source_type=AssessmentSourceType.CODE, source_id="tracksync-064"),
            evidence=IssueEvidence(
                summary="known0/accepted0은정밀도100%가아니다. 원문/카탈로그범위/음성유형을구분한다.",
                primary_span_id=summary.span_id,
                steps=[
                    IssueEvidenceStep(
                        span_id=summary.span_id,
                        text="known=0; outside=3; non_singing=5; accepted=0; precision=null",
                        highlights=["known=0", "precision=null"],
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
            "dataset_id": dataset.dataset_id,
            "dataset_rows": 8,
            "diagnostic_traces": traces,
            "summary_trace": trace_id,
            "issue_id": issue.issue_id,
            "source_unreviewed_dataset_id": parents[-1]["dataset_id"],
            "source_seal": result["source_seal"],
            "input_sha256": checksum,
            "parents_unchanged": True,
            "new_model_inferences": 0,
            "service_approved": False,
            "independent_evaluation": False,
            "url": f"{DEV_MLFLOW_URI}/#/experiments/{experiment.experiment_id}/runs/{active.info.run_id}",
        }
    write_once(receipt_path, saved)
    return {**saved, "reused": False}


if __name__ == "__main__":
    print(json.dumps(publish()), flush=True)
