"""Link a stored-score development diagnostic to its unchanged sealed calibration dataset."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path

from audit_049 import Document, read, sha, write_once
from audit_055 import DEFAULT_ROOT, generate
from mlflow_endpoint import DEV_MLFLOW_URI


def publish(root: Path) -> Document:
    os.environ["MLFLOW_DISABLE_TELEMETRY"] = "true"
    os.environ["MLFLOW_DISABLE_AGENT_HINT"] = "1"
    import mlflow
    from mlflow.entities import AssessmentSource, AssessmentSourceType
    from mlflow.entities.issue import IssueCategory, IssueSeverity
    from mlflow.entities.issue_evidence import IssueEvidence, IssueEvidenceStep
    from mlflow.genai.datasets import get_dataset
    from mlflow.tracking import MlflowClient

    manifest = read(root / "manifest.json")
    assert generate(root, Path(manifest["source_root"]), Path(manifest["reference_parts_root"]))["reused"]
    audit = read(root / "audit.json")
    assert audit["synthetic"] is False and audit["windows"] == 12
    reserved = {"parents-before.json", "mlflow-input-manifest.json", "mlflow-receipt.json"}
    files = [
        (path, "diagnosis/" + path.relative_to(root).as_posix())
        for path in sorted(root.rglob("*"))
        if path.is_file() and path.relative_to(root).as_posix() not in reserved
    ]
    files += [(Path(__file__), "code/" + Path(__file__).name)]
    parent_paths = [
        Path(f"E:/TrackSync/experiments/review-{n}/mlflow-receipt.json")
        for n in ("046", "047", "049", "050", "052", "054")
    ]
    parents = [read(path) for path in parent_paths]
    files += [(path, f"parent-receipts/{path.parent.name}/{path.name}") for path in parent_paths]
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
    parent = parents[-1]
    tags = {
        "source_spec": "055",
        "run_kind": "recorded_output",
        "dataset_role": "calibration_reuse_group_diagnostic",
        "independent_evaluation": "false",
        "service_approved": "false",
        "new_inferences": "0",
        "new_datasets": "0",
        "training": "false",
        "cause_confirmed": "false",
        "mlflow.parentRunId": parent["run_id"],
        "source_dataset_id": parent["dataset_id"],
        "input_sha256": checksum,
        "publisher_source_sha256": sha(Path(__file__)),
    }
    with mlflow.start_run(run_name="055-source-holdout-and-confidence-limit-diagnostic", tags=tags) as active:
        mlflow.log_params(
            {
                "source_videos": 3,
                "source_channels": 1,
                "source_dataset_id": parent["dataset_id"],
                "new_human_labels": 0,
                "new_reference_vectors": 0,
                "preview_offset_known": False,
                "confidence_scope": "raw distance, cosine, cosine top1-top2 margin; monotone rules only",
            }
        )
        metrics = {
            "source_windows": 12,
            "new_inferences": 0,
            "new_datasets": 0,
            "confidence_dominated_correct_top1": len(audit["confidence"]["witnesses"]),
            "conditional_zero_error_monotone_bound": audit["confidence"][
                "conditional_zero_error_monotone_fill_upper_bound"
            ],
        }
        for name, result in audit["cross_source"].items():
            for key in (
                "correct",
                "accepted_labeled",
                "known_total",
                "observed_precision",
                "known_correct_fill",
            ):
                if result[key] is not None:
                    metrics["calibration_source_holdout_" + name + "_" + key] = result[key]
        mlflow.log_metrics(metrics)
        traces = []
        for name, result in audit["cross_source"].items():
            for fold in result["folds"]:
                with mlflow.start_span("055-recorded-source-heldout-fold", span_type="CHAIN") as span:
                    span.set_inputs(
                        {
                            "distance": name,
                            "source_dataset_id": parent["dataset_id"],
                            "training_case_ids": fold["training_case_ids"],
                            "held_case_ids": fold["held_case_ids"],
                        }
                    )
                    span.set_outputs(fold)
                    span.set_attributes(
                        {
                            "observation_type": "recorded_output",
                            "inference_executed": False,
                            "independent_test": False,
                            "source_split_is_still_calibration_reuse": True,
                        }
                    )
                traces.append(mlflow.get_last_active_trace_id())
        with mlflow.start_span("055-confidence-and-next-condition", span_type="CHAIN") as summary:
            summary.set_inputs(
                {"audit_sha256": sha(root / "audit.json"), "source_dataset_id": parent["dataset_id"]}
            )
            summary.set_outputs(
                {
                    "confidence": audit["confidence"],
                    "reference_previews": audit["reference_previews"],
                    "service_approved": False,
                }
            )
            summary.set_attributes({"observation_type": "recorded_output", "inference_executed": False})
        summary_trace = mlflow.get_last_active_trace_id()
        mlflow.flush_trace_async_logging()
        trace = mlflow.get_trace(summary_trace)
        assert trace is not None
        issue = mlflow.genai.create_issue(
            "055: 신뢰도 규칙의 조건부 채움 한계와 새 조건 검토",
            severity=IssueSeverity.MEDIUM,
            description="같은12개 보정자료의 방송분리 진단에서 두거리 모두3/8채움·수락3/3이다. "
            "정답top1 2개는 오답보다 세신뢰도특징이 모두 불리하다. "
            "세특징 단조규칙의 무오류채움 상한은 이자료와선언기준에서4/8이다. "
            "참조preview는29.976초이며원곡offset/실패원인은미확인이다. "
            "원래라벨과모델/참조를유지하고새데이터조건을별도로검토한다.",
            categories=[IssueCategory.CORRECTNESS],
            source_run_id=active.info.run_id,
            experiment_id=experiment.experiment_id,
            last_seen_timestamp=trace.info.request_time,
            metadata={
                "role": "calibration_reuse_diagnostic",
                "service_approved": "false",
                "cause_confirmed": "false",
            },
        )
        mlflow.log_issue(
            trace_id=summary_trace,
            issue_id=issue.issue_id,
            run_id=active.info.run_id,
            source=AssessmentSource(source_type=AssessmentSourceType.CODE, source_id="tracksync-055"),
            evidence=IssueEvidence(
                summary="보정 재사용의 source분리와 단조신뢰도 규칙의 조건부한계를 보존했다.",
                primary_span_id=summary.span_id,
                steps=[
                    IssueEvidenceStep(
                        span_id=summary.span_id,
                        text="source_holdout_fill=3/8; conditional_monotone_bound=4/8; independent=false",
                        highlights=["independent=false"],
                    )
                ],
            ),
        )
        mlflow.flush_trace_async_logging()
        for file, name in files:
            mlflow.log_artifact(str(file), artifact_path=Path(name).parent.as_posix())
        mlflow.log_artifact(str(root / "parents-before.json"), artifact_path="parent-preservation")
        write_once(root / "mlflow-input-manifest.json", inputs)
        mlflow.log_artifact(str(root / "mlflow-input-manifest.json"))
        assert snapshot() == before, "parent MLflow evidence changed"
        saved = {
            "run_id": active.info.run_id,
            "experiment_id": experiment.experiment_id,
            "source_dataset_id": parent["dataset_id"],
            "fold_traces": traces,
            "summary_trace": summary_trace,
            "issue_id": issue.issue_id,
            "input_sha256": checksum,
            "new_datasets": 0,
            "new_inferences": 0,
            "parents_unchanged": True,
            "url": f"{DEV_MLFLOW_URI}/#/experiments/{experiment.experiment_id}/runs/{active.info.run_id}",
        }
    write_once(receipt_path, saved)
    return {**saved, "reused": False}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=DEFAULT_ROOT)
    print(json.dumps(publish(parser.parse_args().root)))
