"""Publish calibration results separately from historical preparation and independent-test records."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path

from audit_049 import Document, read, sha, write_once
from evaluate_054 import compare
from mlflow_endpoint import DEV_MLFLOW_URI
from prepare_054 import DEFAULT_ROOT


def publish(root: Path) -> Document:
    os.environ["MLFLOW_DISABLE_TELEMETRY"] = "true"
    os.environ["MLFLOW_DISABLE_AGENT_HINT"] = "1"
    import mlflow
    from mlflow.entities import AssessmentSource, AssessmentSourceType
    from mlflow.entities.issue import IssueCategory, IssueSeverity
    from mlflow.entities.issue_evidence import IssueEvidence, IssueEvidenceStep
    from mlflow.genai.datasets import create_dataset, get_dataset
    from mlflow.tracking import MlflowClient

    assert compare(root)["reused"] is True
    result = read(root / "calibration-results.json")
    assert result["synthetic"] is False and result["windows"] == 12
    reserved = {"parents-before.json", "mlflow-input-manifest.json", "mlflow-receipt.json"}
    files = [
        (path, "experiment/" + path.relative_to(root).as_posix())
        for path in sorted(root.rglob("*"))
        if path.is_file() and path.relative_to(root).as_posix() not in reserved
    ]
    files += [(Path(__file__), "code/" + Path(__file__).name)]
    files += [(Path("scripts/evaluate_054.py"), "code/evaluate_054.py")]
    parent_paths = [
        Path(f"E:/TrackSync/experiments/review-{number}/mlflow-receipt.json")
        for number in ("046", "047", "049", "050", "052")
    ]
    parents = [read(path) for path in parent_paths]
    files += [(path, f"parent-receipts/{path.parent.name}/{path.name}") for path in parent_paths]
    inputs = {name: sha(path) for path, name in files}
    checksum = hashlib.sha256(json.dumps(inputs, sort_keys=True).encode()).hexdigest()
    mlflow.set_tracking_uri(DEV_MLFLOW_URI)
    client = MlflowClient()

    def snapshot() -> Document:
        return {
            "runs": {
                parent["run_id"]: client.get_run(parent["run_id"]).to_dictionary() for parent in parents
            },
            "datasets": {
                parent["dataset_id"]: get_dataset(dataset_id=parent["dataset_id"])
                .to_df()
                .to_json(orient="records")
                for parent in parents
                if "dataset_id" in parent
            },
            "issues": {
                parent["issue_id"]: mlflow.genai.get_issue(
                    parent["issue_id"], experiment_id="1"
                ).to_dictionary()
                for parent in parents
                if "issue_id" in parent
            },
        }

    before = snapshot()
    write_once(root / "parents-before.json", before)
    path = root / "mlflow-receipt.json"
    if path.exists():
        saved = read(path)
        assert saved["input_sha256"] == checksum and client.get_run(saved["run_id"]).info.status == "FINISHED"
        frame = get_dataset(dataset_id=saved["dataset_id"]).to_df()
        assert len(frame) == 12 and all(frame["expectations"].tolist())
        return {**saved, "reused": True}
    experiment = client.get_experiment_by_name("TrackSync/recognition-validation")
    assert experiment is not None
    mlflow.set_experiment(experiment_id=experiment.experiment_id)
    tags = {
        "source_spec": "054",
        "run_kind": "recorded_output",
        "dataset_role": "sealed_calibration_fit_not_independent",
        "independent_evaluation": "false",
        "service_approved": "false",
        "training": "false",
        "new_test_consumed": "false",
        "selection_and_measurement_share_labels": "true",
        "human_labels_rewritten": "false",
        "provider_mapping_locked_before_inference": "true",
        "mlflow.parentRunId": parents[-1]["run_id"],
        "parent_preparation_dataset_id": parents[-1]["dataset_id"],
        "input_sha256": checksum,
        "publisher_source_sha256": sha(Path(__file__)),
    }
    with mlflow.start_run(run_name="054-sealed-calibration-threshold-comparison", tags=tags) as active:
        mlflow.log_params(
            {
                "target_precision_goal": 0.95,
                "reference_songs": 405,
                "reference_vectors": 810,
                "legacy_cosine_threshold": 0.6362808346748352,
                "source_videos": 3,
                "source_channels": 1,
                "labels": "original human declaration plus separately frozen exact provider identity",
                "precision_gate_passed": False,
                "whole_segmentation_evaluated": False,
            }
        )
        metrics = {
            "calibration_windows": 12,
            "new_query_embeddings": 12,
            "new_reference_embeddings": 0,
            "metadata_identities_connected_before_inference": 1,
            "independent_test_evaluations": 0,
        }
        for interpretation in ("strict", "metadata"):
            summary = result[interpretation + "_summary"]
            for key, value in summary["kinds"].items():
                metrics[f"calibration_{interpretation}_{key}_windows"] = value
            for policy, values in summary["policies"].items():
                metrics.update(
                    {
                        f"calibration_{interpretation}_{policy}_{key}": value
                        for key, value in values.items()
                        if value is not None
                    }
                )
            for name in ("raw_known_rank", "cosine_known_rank"):
                metrics.update(
                    {
                        f"calibration_{interpretation}_{name}_{key}": value
                        for key, value in summary[name].items()
                    }
                )
        for name, frontier in result["frontiers"].items():
            metrics.update(
                {
                    f"calibration_metadata_fitted_{name}_{key}": value
                    for key, value in frontier["selected"].items()
                    if value is not None
                }
            )
        mlflow.log_metrics(metrics)
        dataset = create_dataset(
            name="tracksync_054_sealed_calibration_" + checksum[:12],
            experiment_id=experiment.experiment_id,
            tags=tags,
        )
        mlflow.set_tag("evaluation_dataset_id", dataset.dataset_id)
        records, traces = [], []
        for row in result["rows"]:
            record_inputs = {
                key: row[key] for key in ("identity", "video_id", "start", "end", "query_sha256")
            }
            expectations = {
                "original_span": row["original_span"],
                "strict_identity": row["strict_resolved"],
                "metadata_identity": row["resolved"],
                "label_packet_sha256": row["label_packet_sha256"],
                "source_review_sha256": read(root / "protocol.json")["source_seal"],
                "reviewer": row["reviewer"],
                "reviewed_at": row["reviewed_at"],
                "human_label_rewritten": False,
                "role": "calibration",
                "provider_mapping_before_inference": True,
            }
            records.append({"inputs": record_inputs, "expectations": expectations, "tags": tags})
            with mlflow.start_span("054-recorded-calibration-window", span_type="RETRIEVER") as span:
                span.set_inputs(record_inputs)
                span.set_outputs(row)
                span.set_attributes(
                    {
                        "observation_type": "recorded_output",
                        "inference_reexecuted_in_trace": False,
                        "trace_duration_is_inference_latency": False,
                        "role": "calibration",
                    }
                )
            traces.append(mlflow.get_last_active_trace_id())
        dataset.merge_records(records)
        frame = get_dataset(dataset_id=dataset.dataset_id).to_df()
        assert len(frame) == 12 and all(frame["expectations"].tolist())
        with mlflow.start_span("054-calibration-readiness", span_type="CHAIN") as readiness:
            readiness.set_inputs({"result_sha256": sha(root / "calibration-results.json")})
            readiness.set_outputs(
                {
                    "selected_policies": {
                        name: value["selected"] for name, value in result["frontiers"].items()
                    },
                    "gates": result["gates"],
                    "service_approved": False,
                }
            )
            readiness.set_attributes({"observation_type": "recorded_output", "inference_executed": False})
        trace_id = mlflow.get_last_active_trace_id()
        mlflow.flush_trace_async_logging()
        trace = mlflow.get_trace(trace_id)
        assert trace is not None
        issue = mlflow.genai.create_issue(
            "054: 보정 채움 4/8과 독립 정밀도 검증 보류",
            severity=IssueSeverity.MEDIUM,
            description="새 12창은 같은 채널의 보정 자료다. 원본 known7과 "
            "추론 전 제공자 완전일치 연결 known8을 분리했다. "
            "두 거리 모두 top1 6/8, 단일 임계값 후보와 기존 cosine의 올바른 채움은4/8이다. "
            "보정 수락4/4는 같은 자료의 선택값이며 독립95%증거가 아니다. 원본 라벨·참조·모델은 유지했다.",
            categories=[IssueCategory.CORRECTNESS],
            source_run_id=active.info.run_id,
            experiment_id=experiment.experiment_id,
            last_seen_timestamp=trace.info.request_time,
            metadata={
                "role": "calibration",
                "service_approved": "false",
                "raw_human_labels_preserved": "true",
            },
        )
        mlflow.log_issue(
            trace_id=trace_id,
            issue_id=issue.issue_id,
            run_id=active.info.run_id,
            source=AssessmentSource(source_type=AssessmentSourceType.CODE, source_id="tracksync-054"),
            evidence=IssueEvidence(
                summary="보정 정밀도와 독립 검증을 구분하고 단일 threshold의 채움 한계를 보존했다.",
                primary_span_id=readiness.span_id,
                steps=[
                    IssueEvidenceStep(
                        span_id=readiness.span_id,
                        text="metadata_known_top1=6/8; fitted_correct_fill=4/8; "
                        "independent_precision_gate=false",
                        highlights=["independent_precision_gate=false"],
                    )
                ],
            ),
        )
        mlflow.flush_trace_async_logging()
        for file, name in files:
            mlflow.log_artifact(str(file), artifact_path=Path(name).parent.as_posix())
        write_once(root / "mlflow-input-manifest.json", inputs)
        mlflow.log_artifact(str(root / "mlflow-input-manifest.json"))
        assert snapshot() == before, "historical MLflow evidence changed"
        saved = {
            "run_id": active.info.run_id,
            "experiment_id": experiment.experiment_id,
            "dataset_id": dataset.dataset_id,
            "dataset_rows": 12,
            "recorded_window_traces": traces,
            "readiness_trace": trace_id,
            "issue_id": issue.issue_id,
            "input_sha256": checksum,
            "parent_runs_datasets_issues_unchanged": True,
            "independent_evaluation": False,
            "training": False,
            "url": f"{DEV_MLFLOW_URI}/#/experiments/{experiment.experiment_id}/runs/{active.info.run_id}",
        }
    write_once(path, saved)
    return {**saved, "reused": False}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=DEFAULT_ROOT)
    print(json.dumps(publish(parser.parse_args().root)))
