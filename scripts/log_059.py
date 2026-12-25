"""Preserve the reference improvement, unchanged fill, regressions, and held transport failure."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path

from audit_049 import Document, read, write_once
from evaluate_059 import compare
from mlflow_endpoint import DEV_MLFLOW_URI
from prepare_058 import sha
from resume_059 import ACTIVE


def publish(root: Path = ACTIVE) -> Document:
    os.environ["MLFLOW_DISABLE_TELEMETRY"] = "true"
    os.environ["MLFLOW_DISABLE_AGENT_HINT"] = "1"
    import mlflow
    from mlflow.entities import AssessmentSource, AssessmentSourceType
    from mlflow.entities.issue import IssueCategory, IssueSeverity
    from mlflow.entities.issue_evidence import IssueEvidence, IssueEvidenceStep
    from mlflow.genai.datasets import get_dataset
    from mlflow.tracking import MlflowClient

    assert compare(root)["reused"]
    result = read(root / "comparison.json")
    recovery = read(root / "recovery-receipt.json")
    assert result["new_reference_vectors"] == 6 and result["unchanged_rows"] == 804
    assert not result["service_approved"] and not result["threshold_refitted"]
    assert len(result["held_sources"]) == 1 and recovery["new_reference_inferences_in_recovery"] == 0
    assert all(sha(Path(path)) == digest for path, digest in recovery["original_attempt_files"].items())
    reserved = {"parents-before.json", "mlflow-input-manifest.json", "mlflow-receipt.json"}
    files = [
        (p, "pilot/" + p.relative_to(root).as_posix())
        for p in sorted(root.rglob("*"))
        if p.is_file() and p.relative_to(root).as_posix() not in reserved
    ]
    files.append((Path(__file__), "code/" + Path(__file__).name))
    parent_paths = [
        Path(f"E:/TrackSync/experiments/review-{n}/mlflow-receipt.json")
        for n in ("046", "047", "049", "050", "052", "054", "055", "056", "057", "058")
    ]
    parents = [read(path) for path in parent_paths]
    files += [(p, f"parent-receipts/{p.parent.name}/{p.name}") for p in parent_paths]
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
        "source_spec": "059",
        "run_kind": "recorded_output",
        "dataset_role": "posthoc_exploratory_development",
        "consumed_test_reused_as_development": "true",
        "independent_evaluation": "false",
        "service_approved": "false",
        "training": "false",
        "threshold_refitted": "false",
        "source_selection_is_posthoc": "true",
        "source_dataset_id": parents[-1]["dataset_id"],
        "mlflow.parentRunId": parents[-1]["run_id"],
        "input_sha256": checksum,
        "publisher_source_sha256": sha(Path(__file__)),
        "held_unavailable_control": "true",
    }
    with mlflow.start_run(run_name="059-fresh-reference-improvement-and-held-control", tags=tags) as active:
        mlflow.log_params(
            {
                "catalog_ids": 405,
                "reference_rows": 810,
                "target_songs": 4,
                "replaced_songs": 3,
                "held_songs": 1,
                "cosine_threshold": 0.6007872819900513,
                "target_precision_goal": 0.95,
                "reference_window_rule": "duration/3+-10;2duration/3+-10",
                "whole_segmentation_evaluated": False,
                "original_attempt_preserved": True,
                "source_selection_used_new_query_scores": False,
            }
        )
        metrics = {
            "new_query_inferences": 0,
            "new_reference_vectors": 6,
            "new_datasets": 0,
            "reference_inferences_in_recovery": 0,
            "reused_reference_vectors_in_recovery": 6,
            "held_transport_failures": 1,
            "unchanged_reference_rows": 804,
        }

        def collect(prefix: str, value: object) -> None:
            if isinstance(value, dict):
                for key, item in value.items():
                    collect(prefix + "_" + str(key), item)
            elif isinstance(value, (float, int)) and not isinstance(value, bool):
                metrics[prefix] = value

        for condition in ("baseline", "music"):
            collect(condition, result[condition]["summary"])
        mlflow.log_metrics(metrics)
        traces = []
        for item in read(root / "source-plan.json")["sources"]:
            if item["status"] != "ready":
                continue
            metadata = read(root / "parts" / (item["song_id"] + ".json"))
            with mlflow.start_span("059-recorded-reference-extraction", span_type="CHAIN") as span:
                span.set_inputs({"source": item, "source_plan_sha256": sha(root / "source-plan.json")})
                span.set_outputs(metadata)
                span.set_attributes(
                    {
                        "observation_type": "recorded_output",
                        "reference_inference_executed_in_original_attempt": True,
                        "inference_reexecuted_in_recovery": False,
                        "query_inference_executed": False,
                        "trace_duration_is_inference_latency": False,
                        "model_training": False,
                    }
                )
            traces.append(mlflow.get_last_active_trace_id())
        with mlflow.start_span("059-held-unavailable-control", span_type="CHAIN") as failure:
            failure.set_inputs({"held_source": result["held_sources"][0]})
            failure.set_outputs(
                {
                    "original_errors": [
                        read(p) for p in (root / "inputs/discovery/failed-attempt/errors").glob("*.json")
                    ],
                    "new_source_substituted": False,
                    "old_reference_retained": True,
                    "original_attempt": recovery["original_attempt"],
                }
            )
            failure.set_attributes(
                {"observation_type": "recorded_failure", "reference_inference_executed": False}
            )
        failure_trace = mlflow.get_last_active_trace_id()
        with mlflow.start_span("059-fixed-policy-comparison", span_type="CHAIN") as summary:
            summary.set_inputs(
                {
                    "comparison_sha256": sha(root / "comparison.json"),
                    "source_dataset_id": parents[-1]["dataset_id"],
                }
            )
            summary.set_outputs(
                {
                    "baseline": result["baseline"]["summary"],
                    "music": result["music"]["summary"],
                    "case_changes": result["case_changes"],
                    "held_sources": result["held_sources"],
                }
            )
            summary.set_attributes(
                {
                    "observation_type": "recorded_output",
                    "inference_executed": False,
                    "independent_evaluation": False,
                    "service_approved": False,
                }
            )
        summary_trace = mlflow.get_last_active_trace_id()
        mlflow.flush_trace_async_logging()
        trace = mlflow.get_trace(summary_trace)
        assert trace is not None
        issue = mlflow.genai.create_issue(
            "059: 정답 순위 개선·자동 채움 정체·대조 음원 재생 불가",
            severity=IssueSeverity.MEDIUM,
            description="같은 소비된12창에서 cosine top1 3/5→5/5이나 고정 정책 채움1/5로 동일하다. "
            "Yours와Fantastic Baby 한 창의 cosine 점수는 하락했다. "
            "Heartbreaker는Music UNPLAYABLE/전송실패라 원래 시도를 보존하고 별도 조건에서held 처리했다. "
            "3곡6벡터를 명시적으로 재사용했고402곡804행·원문 정답·임계값을 유지했다. "
            "개발 비교이며95% 서비스 증거가 아니다.",
            categories=[IssueCategory.CORRECTNESS],
            source_run_id=active.info.run_id,
            experiment_id=experiment.experiment_id,
            last_seen_timestamp=trace.info.request_time,
            metadata={"role": "posthoc_exploratory_development", "service_approved": "false"},
        )
        mlflow.log_issue(
            trace_id=summary_trace,
            issue_id=issue.issue_id,
            run_id=active.info.run_id,
            source=AssessmentSource(source_type=AssessmentSourceType.CODE, source_id="tracksync-059"),
            evidence=IssueEvidence(
                summary="순위 개선과 고정 정책 채움, 점수 회귀·source 전송 실패를 구분한다.",
                primary_span_id=summary.span_id,
                steps=[
                    IssueEvidenceStep(
                        span_id=summary.span_id,
                        text="cosine_top1=5/5; fixed_fill=1/5; held_control=1; service_approved=false",
                        highlights=["fixed_fill=1/5", "service_approved=false"],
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
        saved = {
            "run_id": active.info.run_id,
            "experiment_id": experiment.experiment_id,
            "source_dataset_id": parents[-1]["dataset_id"],
            "reference_traces": traces,
            "held_source_trace": failure_trace,
            "summary_trace": summary_trace,
            "issue_id": issue.issue_id,
            "input_sha256": checksum,
            "parents_unchanged": True,
            "new_datasets": 0,
            "service_approved": False,
            "independent_evaluation": False,
            "url": f"{DEV_MLFLOW_URI}/#/experiments/{experiment.experiment_id}/runs/{active.info.run_id}",
        }
    write_once(receipt_path, saved)
    return {**saved, "reused": False}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ACTIVE)
    print(json.dumps(publish(parser.parse_args().root)))
