"""Record the exploratory reference pilot without replacing any parent dataset or result."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path

from audit_049 import Document, read, sha, write_once
from evaluate_056 import compare
from mlflow_endpoint import DEV_MLFLOW_URI
from prepare_056 import DEFAULT_ROOT


def publish(root: Path) -> Document:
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
    assert result["synthetic"] is False and result["new_reference_vectors"] == 12
    assert not result["service_approved"] and not result["independent_evaluation"]
    reserved = {"parents-before.json", "mlflow-input-manifest.json", "mlflow-receipt.json"}
    files = [
        (p, "pilot/" + p.relative_to(root).as_posix())
        for p in sorted(root.rglob("*"))
        if p.is_file() and p.relative_to(root).as_posix() not in reserved
    ]
    files.append((Path(__file__), "code/" + Path(__file__).name))
    parent_paths = [
        Path(f"E:/TrackSync/experiments/review-{number}/mlflow-receipt.json")
        for number in ("046", "047", "049", "050", "052", "054", "055")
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
        saved = read(receipt_path)
        assert saved["input_sha256"] == checksum and client.get_run(saved["run_id"]).info.status == "FINISHED"
        return {**saved, "reused": True}
    experiment = client.get_experiment_by_name("TrackSync/recognition-validation")
    assert experiment is not None
    mlflow.set_experiment(experiment_id=experiment.experiment_id)
    dataset_id = parents[-2]["dataset_id"]
    tags = {
        "source_spec": "056",
        "run_kind": "recorded_output",
        "dataset_role": "posthoc_exploratory_development",
        "independent_evaluation": "false",
        "service_approved": "false",
        "training": "false",
        "new_query_inferences": "0",
        "new_reference_vectors": "12",
        "new_datasets": "0",
        "source_dataset_id": dataset_id,
        "mlflow.parentRunId": parents[-1]["run_id"],
        "input_sha256": checksum,
        "publisher_source_sha256": sha(Path(__file__)),
        "source_selection_is_posthoc": "true",
    }
    with mlflow.start_run(run_name="056-fixed-Music-reference-window-pilot", tags=tags) as active:
        mlflow.log_params(
            {
                "catalog_ids": 405,
                "reference_rows": 810,
                "vectors_per_song": 2,
                "replaced_songs": 6,
                "query_windows_reused": 12,
                "new_human_labels": 0,
                "source_dataset_id": dataset_id,
                "reference_formula": "duration/3+-10;2duration/3+-10",
                "source": "qualified official YouTube Music ATV; metadata verified; not listened",
                "model": "CLEWS DVI best; float32; seed33; batch1",
            }
        )
        metrics = {
            "new_reference_vectors": 12,
            "new_query_inferences": 0,
            "new_datasets": 0,
            "unchanged_songs": 399,
            "reference_rows": 810,
        }
        for condition in ("baseline", "music"):
            for view, distances in result[condition]["metrics"].items():
                for distance, measured in distances.items():
                    prefix = condition + "_" + view + "_" + distance
                    metrics[prefix + "_known_top1"] = measured["known_rank"]["top1"]
                    metrics[prefix + "_known_top5"] = measured["known_rank"]["top5"]
                    policies = {
                        "fixed054": measured["fixed_054_policy"],
                        "refitted": measured["refitted_calibration"]["selected"],
                        "source_holdout": measured["source_holdout"],
                    }
                    if "legacy_fixed_policy" in measured:
                        policies["legacy_fixed"] = measured["legacy_fixed_policy"]
                    for policy, values in policies.items():
                        for key in (
                            "correct",
                            "accepted_labeled",
                            "observed_precision",
                            "known_correct_fill",
                        ):
                            if values[key] is not None:
                                metrics[prefix + "_" + policy + "_" + key] = values[key]
        mlflow.log_metrics(metrics)
        traces = []
        for item in read(root / "source-plan.json")["sources"]:
            assert item["status"] == "ready"
            part = root / "parts" / (item["song_id"] + ".json")
            with mlflow.start_span("056-recorded-reference-extraction", span_type="CHAIN") as span:
                span.set_inputs(
                    {
                        "song_id": item["song_id"],
                        "source": item["music_url"],
                        "windows_locked_before_inference": item["windows"],
                        "execution_lock_sha256": sha(root / "execution-lock.json"),
                    }
                )
                span.set_outputs(read(part))
                span.set_attributes(
                    {
                        "observation_type": "recorded_output",
                        "reference_inference_executed": True,
                        "query_inference_executed": False,
                        "model_training": False,
                        "independent_test": False,
                    }
                )
            traces.append(mlflow.get_last_active_trace_id())
        with mlflow.start_span("056-reference-condition-comparison", span_type="CHAIN") as summary:
            summary.set_inputs(
                {"source_dataset_id": dataset_id, "comparison_sha256": sha(root / "comparison.json")}
            )
            summary.set_outputs(
                {
                    "baseline": result["baseline"]["metrics"],
                    "music": result["music"]["metrics"],
                    "case_changes": result["case_changes"],
                    "service_approved": False,
                }
            )
            summary.set_attributes(
                {
                    "observation_type": "recorded_output",
                    "inference_executed": False,
                    "labels_reused": True,
                    "independent_test": False,
                }
            )
        summary_trace = mlflow.get_last_active_trace_id()
        mlflow.flush_trace_async_logging()
        trace = mlflow.get_trace(summary_trace)
        assert trace is not None
        issue = mlflow.genai.create_issue(
            "056: 참조 구간 개선과 대조곡 점수 회귀 — 독립 검증 전",
            severity=IssueSeverity.MEDIUM,
            description="metadata 연결 기준 top1은6/8→7/8, 기존cosine정책 채움4/8→5/8. "
            "재보정cosine채움6/8·방송분리5/8은 같은12개 개발자료 결과다. "
            "Candy/RUDE 점수하락·raw 방송분리정밀도4/5를 함께 보존한다. "
            "플랫폼/codec/참조구간이 함께 바뀐 탐색조건이며 원인확정·서비스95%입증이 아니다.",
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
            source=AssessmentSource(source_type=AssessmentSourceType.CODE, source_id="tracksync-056"),
            evidence=IssueEvidence(
                summary="개선/회귀·고정정책/재보정을 구분한 보정자료 재사용 결과.",
                primary_span_id=summary.span_id,
                steps=[
                    IssueEvidenceStep(
                        span_id=summary.span_id,
                        text="metadata top1=7/8; cosine refit fill=6/8; "
                        "raw source-holdout precision=4/5; independent=false",
                        highlights=["independent=false"],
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
        assert snapshot() == before, "parent MLflow evidence changed"
        saved = {
            "run_id": active.info.run_id,
            "experiment_id": experiment.experiment_id,
            "source_dataset_id": dataset_id,
            "reference_traces": traces,
            "summary_trace": summary_trace,
            "issue_id": issue.issue_id,
            "input_sha256": checksum,
            "parents_unchanged": True,
            "new_datasets": 0,
            "new_query_inferences": 0,
            "new_reference_vectors": 12,
            "url": f"{DEV_MLFLOW_URI}/#/experiments/{experiment.experiment_id}/runs/{active.info.run_id}",
        }
    write_once(receipt_path, saved)
    return {**saved, "reused": False}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=DEFAULT_ROOT)
    print(json.dumps(publish(parser.parse_args().root)))
