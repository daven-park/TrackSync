"""Publish a locked, still-unlabeled fresh-performer pilot; no prediction or evaluation is invented."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path

from audit_049 import Document, read, sha, write_once
from mlflow_endpoint import DEV_MLFLOW_URI
from packet_068 import validate
from prepare_068_recovered import ROOT as DEFAULT_ROOT


def publish(root: Path) -> Document:
    os.environ["MLFLOW_DISABLE_TELEMETRY"] = "true"
    os.environ["MLFLOW_DISABLE_AGENT_HINT"] = "1"
    import mlflow
    from mlflow.entities import AssessmentSource, AssessmentSourceType
    from mlflow.entities.issue import IssueCategory, IssueSeverity
    from mlflow.entities.issue_evidence import IssueEvidence, IssueEvidenceStep
    from mlflow.genai.datasets import create_dataset, get_dataset
    from mlflow.tracking import MlflowClient

    packet = validate(root)
    assert not packet.payload.synthetic and len(packet.payload.chapters) == 8
    assert all(video.assigned_split == "test" for video in packet.payload.videos)
    frozen = read(root / "packet-manifest.json")
    files = [(root / name, "preparation/" + name) for name in frozen["files"]]
    files += [(root / "packet-manifest.json", "preparation/packet-manifest.json")]
    files += [
        (root / name, "catalog-aliases/" + name)
        for name in (
            "catalog-search-aliases.json",
            "catalog-search-source.json",
            "catalog-search-manifest.json",
        )
    ]
    files += [
        (Path(name), "code/" + Path(name).name)
        for name in (
            __file__,
            "scripts/blind_068.html",
            "scripts/review_068_server.py",
            "scripts/prepare_068_recovered.py",
            "scripts/discover_068_recovered.py",
            "scripts/packet_068.py",
            "scripts/prepare_068.py",
            "scripts/discover_068.py",
            "scripts/sample_062.py",
        )
    ]
    parent_paths = [
        Path(f"E:/TrackSync/experiments/review-{number}/mlflow-receipt.json")
        for number in (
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
            "066",
            "067",
        )
    ]
    files += [(path, f"parent-receipts/{path.parent.name}/{path.name}") for path in parent_paths]
    receipt_path = root / "mlflow-receipt.json"
    inputs = {name: sha(path) for path, name in files}
    checksum = hashlib.sha256(json.dumps(inputs, sort_keys=True).encode()).hexdigest()
    mlflow.set_tracking_uri(DEV_MLFLOW_URI)
    client = MlflowClient()
    parents = [read(path) for path in parent_paths]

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
    receipt_path = root / "mlflow-receipt.json"
    if receipt_path.exists():
        saved = read(receipt_path)
        assert saved["input_sha256"] == checksum, "published preparation changed"
        assert client.get_run(saved["run_id"]).info.status == "FINISHED"
        assert client.get_run(saved["run_id"]).data.tags["input_sha256"] == saved["input_sha256"]
        frame = get_dataset(dataset_id=saved["dataset_id"]).to_df()
        assert len(frame) == 8 and all(not value for value in frame["expectations"].tolist())
        return {**saved, "reused": True}
    assert not (root / "reviews.jsonl").exists(), "initial publication must precede human review"
    experiment = client.get_experiment_by_name("TrackSync/recognition-validation")
    assert experiment is not None
    mlflow.set_experiment(experiment_id=experiment.experiment_id)
    tags = {
        "source_spec": "068",
        "run_kind": "collection_preparation",
        "dataset_role": "fresh_prescore_labels_pending",
        "synthetic": "false",
        "recognition_scored": "false",
        "independent_evaluation": "false",
        "eligible_for_independent_test": "false",
        "service_approved": "false",
        "training": "false",
        "inference_executed": "false",
        "source_labels_are_gold": "false",
        "mlflow.parentRunId": parents[-1]["run_id"],
        "precision_goal_source": "explicit_user_choice_not_current_performance",
        "input_sha256": checksum,
    }
    with mlflow.start_run(run_name="068-fresh-prescore-review-preparation", tags=tags) as active:
        mlflow.log_params(
            {
                "target_precision_goal": 0.95,
                "window_seconds": 20,
                "reference_songs": 408,
                "packet_sha256": packet.packet_sha256,
                "sampling_is_population_representative": False,
                "source_channels": 2,
                "source_chapter_hints_are_gold": False,
                "threshold_locked_before_new_labels": read(root / "condition.json")["threshold"],
                "reference_condition_sha256": read(root / "condition.json")["reference_sha256"],
                "new_policy_is_service_approved": False,
            }
        )
        mlflow.log_metrics(
            {
                "planned_windows": 8,
                "planned_listening_seconds": 160,
                "source_videos": 2,
                "human_labels_at_packet_creation": 0,
                "new_inferences": 0,
                "reused_query_vectors": 0,
                "primary_evaluations_added": 0,
            }
        )
        dataset = create_dataset(
            name="tracksync_068_fresh_prescore_pending_" + checksum[:12],
            experiment_id=experiment.experiment_id,
            tags=tags,
        )
        records, traces = [], []
        for chapter in packet.payload.chapters:
            inputs_row = {
                "video_id": chapter.video_id,
                "chapter_index": chapter.chapter_index,
                "start": chapter.start,
                "end": chapter.end,
                "packet_sha256": packet.packet_sha256,
            }
            records.append({"inputs": inputs_row, "tags": {"assigned_split": "test", "labels": "pending"}})
            with mlflow.start_span("068-locked-window-preparation", span_type="CHAIN") as span:
                span.set_inputs(inputs_row)
                span.set_outputs(
                    {
                        "review_status": "pending",
                        "recognition_scored": False,
                        "predictions_exposed_to_reviewer": False,
                    }
                )
                span.set_attributes(
                    {
                        "observation_type": "collection_preparation",
                        "inference_executed": False,
                        "trace_duration_is_inference_latency": False,
                        "source_hint_is_gold": False,
                    }
                )
            traces.append(mlflow.get_last_active_trace_id())
        with mlflow.start_span("068-fresh-prescore-readiness", span_type="CHAIN") as summary:
            summary.set_inputs({"packet_sha256": packet.packet_sha256})
            summary.set_outputs(
                {
                    "labels_pending": 8,
                    "fresh_sources": 2,
                    "random_chapters_per_source": 4,
                    "recognition_scored": False,
                    "independent_evaluation": False,
                    "service_approved": False,
                }
            )
            summary.set_attributes(
                {
                    "observation_type": "posthoc_diagnostic_preparation",
                    "inference_executed": False,
                    "trace_duration_is_inference_latency": False,
                }
            )
        summary_trace = mlflow.get_last_active_trace_id()
        mlflow.flush_trace_async_logging()
        trace = mlflow.get_trace(summary_trace)
        assert trace is not None
        issue = mlflow.genai.create_issue(
            "068: 새 방송8구간의 점수 산출 전 청취 대기",
            severity=IssueSeverity.MEDIUM,
            description="408곡816행과 모델/임계값을 잠그고 새2방송의 named chapter4개씩을 뽑았다. "
            "원래 source 실패와 게임 서버 후보는 보존/제외했다. 새8구간은 추론/점수/정답0이다. "
            "실제 가창/가창자 독립성은 미확인이며 아직95% 서비스 정밀도 근거가 아니다.",
            categories=[IssueCategory.CORRECTNESS],
            source_run_id=active.info.run_id,
            experiment_id=experiment.experiment_id,
            last_seen_timestamp=trace.info.request_time,
            metadata={"role": "fresh_prescore_review_preparation", "service_approved": "false"},
        )
        mlflow.log_issue(
            trace_id=summary_trace,
            issue_id=issue.issue_id,
            run_id=active.info.run_id,
            source=AssessmentSource(source_type=AssessmentSourceType.CODE, source_id="tracksync-068"),
            evidence=IssueEvidence(
                summary="새방송2개·8구간·점수0·정답0·청취대기·서비스승인false.",
                primary_span_id=summary.span_id,
                steps=[
                    IssueEvidenceStep(
                        span_id=summary.span_id,
                        text="labels=0; fresh_windows=8; inference=0; service_approved=false",
                        highlights=["labels=0", "service_approved=false"],
                    )
                ],
            ),
        )
        dataset.merge_records(records)
        frame = get_dataset(dataset_id=dataset.dataset_id).to_df()
        assert len(frame) == 8 and all(not value for value in frame["expectations"].tolist())
        mlflow.flush_trace_async_logging()
        for file, name in files:
            mlflow.log_artifact(str(file), artifact_path=str(Path(name).parent).replace("\\", "/"))
        mlflow.log_artifact(str(root / "parents-before.json"), artifact_path="parent-preservation")
        write_once(root / "mlflow-input-manifest.json", inputs)
        mlflow.log_artifact(str(root / "mlflow-input-manifest.json"))
        assert snapshot() == before, "parent MLflow evidence changed"
        saved = {
            "run_id": active.info.run_id,
            "experiment_id": experiment.experiment_id,
            "dataset_id": dataset.dataset_id,
            "dataset_rows": 8,
            "expectations_count": 0,
            "preparation_traces": traces,
            "summary_trace": summary_trace,
            "issue_id": issue.issue_id,
            "service_approved": False,
            "packet_sha256": packet.packet_sha256,
            "input_sha256": checksum,
            "parent_runs_datasets_issues_unchanged": True,
            "independent_evaluation": False,
            "new_inferences": 0,
            "reused_query_vectors": 0,
            "url": f"{DEV_MLFLOW_URI}/#/experiments/{experiment.experiment_id}/runs/{active.info.run_id}",
        }
    write_once(receipt_path, saved)
    return {**saved, "reused": False}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=DEFAULT_ROOT)
    print(json.dumps(publish(parser.parse_args().root)))
