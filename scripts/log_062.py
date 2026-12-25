"""Preserve a scored but unreviewed finite accepted frame without certifying service accuracy."""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path

from audit_049 import Document, read, write_once
from blind_044 import verify_packet
from mlflow_endpoint import DEV_MLFLOW_URI
from prepare_058 import sha
from prepare_062 import ROOT
from sample_062 import prepare


def publish(root: Path = ROOT) -> Document:
    os.environ["MLFLOW_DISABLE_TELEMETRY"] = "true"
    os.environ["MLFLOW_DISABLE_AGENT_HINT"] = "1"
    import mlflow
    from mlflow.entities import AssessmentSource, AssessmentSourceType
    from mlflow.entities.issue import IssueCategory, IssueSeverity
    from mlflow.entities.issue_evidence import IssueEvidence, IssueEvidenceStep
    from mlflow.genai.datasets import create_dataset, get_dataset
    from mlflow.tracking import MlflowClient

    plan = prepare(root)
    assert plan["reused"]
    frame = read(root / "frame.json")
    packet_root = root / "review/batch-01"
    packet = verify_packet(packet_root) if plan["batch_size"] else None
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
        )
    ]
    parents = [read(path) for path in paths]
    inventory = root / "publication-files.json"
    if not inventory.exists():
        assert not (packet_root / "reviews.jsonl").exists(), "publication must precede human review"
        reserved = {
            "publication-files.json",
            "parents-before.json",
            "mlflow-input-manifest.json",
            "mlflow-receipt.json",
        }
        write_once(
            inventory,
            sorted(
                p.relative_to(root).as_posix()
                for p in root.rglob("*")
                if p.is_file() and p.relative_to(root).as_posix() not in reserved
            ),
        )
    files = [
        (root / name, "preparation/" + name) for name in [*json.loads(inventory.read_bytes()), inventory.name]
    ]
    code = [
        Path(name)
        for name in (
            __file__,
            "scripts/review_062_server.py",
            "scripts/blind_044.html",
            "scripts/sample_062.py",
            "scripts/embed_062.py",
            "scripts/prepare_062.py",
            "scripts/discover_062.py",
        )
    ]
    files += [(path, "code/" + path.name) for path in code]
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
        if saved.get("dataset_id"):
            pending = get_dataset(dataset_id=saved["dataset_id"]).to_df()
            assert len(pending) == plan["batch_size"] and all(not x for x in pending["expectations"].tolist())
        return {**saved, "reused": True}
    experiment = client.get_experiment_by_name("TrackSync/recognition-validation")
    assert experiment is not None
    mlflow.set_experiment(experiment_id=experiment.experiment_id)
    tags = {
        "source_spec": "062",
        "run_kind": "recorded_fresh_inference_preparation",
        "dataset_role": "unreviewed_finite_accepted_sample",
        "label_status": "unreviewed",
        "recognition_scored": "true",
        "independent_evaluation": "false",
        "service_approved": "false",
        "model_training": "false",
        "human_labels_rewritten": "false",
        "mlflow.parentRunId": parents[-1]["run_id"],
        "input_sha256": checksum,
        "source_identity_voice_attested": "false",
    }
    with mlflow.start_run(run_name="062-fresh-finite-accepted-frame-review", tags=tags) as active:
        mlflow.log_params(
            {
                "threshold": read(root / "condition.json")["threshold"],
                "reference_songs": 405,
                "reference_rows": 810,
                "window_seconds": 20,
                "precision_goal": 0.95,
                "confidence_goal": 0.95,
                "population_scope": plan["scope"],
                "human_labels_pending": plan["batch_size"],
                "reviewer_predictions_exposed": False,
            }
        )
        metrics = {
            key: plan[key]
            for key in (
                "frame_count",
                "success_count",
                "failed_count",
                "accepted_count",
                "required_all_correct",
                "batch_size",
            )
        }
        metrics.update(
            {
                "new_query_vectors": plan["success_count"],
                "new_reference_vectors": 0,
                "new_human_labels": 0,
                "model_training": 0,
                "source_channels": len(frame["sources"]),
                "emitted_acceptance_rate": plan["accepted_count"] / plan["frame_count"],
            }
        )
        mlflow.log_metrics(metrics)
        dataset_id = None
        if packet:
            dataset = create_dataset(
                name="tracksync_062_unreviewed_accepted_" + checksum[:12],
                experiment_id=experiment.experiment_id,
                tags=tags,
            )
            dataset.merge_records(
                [
                    {
                        "inputs": {
                            "identity": f"{c.video_id}:{c.chapter_index}",
                            "video_id": c.video_id,
                            "chapter_index": c.chapter_index,
                            "start": c.start,
                            "end": c.end,
                            "packet_sha256": packet.packet_sha256,
                        },
                        "tags": {
                            "labels": "pending",
                            "assigned_split": "test",
                            "sampling": "fixed_finite_frame_srs",
                        },
                    }
                    for c in packet.payload.chapters
                ]
            )
            dataset_id = dataset.dataset_id
            pending = get_dataset(dataset_id=dataset_id).to_df()
            assert len(pending) == plan["batch_size"] and all(not x for x in pending["expectations"].tolist())
        traces = []
        for path in sorted((root / "private/results").glob("*.json")):
            row = read(path)
            with mlflow.start_span("062-recorded-fresh-query", span_type="RETRIEVER") as span:
                span.set_inputs(row["item"])
                span.set_outputs(row)
                span.set_attributes(
                    {
                        "observation_type": "recorded_fresh_query_inference",
                        "inference_executed_prior_to_logging": row["status"] == "success",
                        "inference_executed_by_this_trace": False,
                        "trace_duration_is_inference_latency": False,
                        "human_label_present": False,
                        "source_hint_is_gold": False,
                    }
                )
            traces.append(mlflow.get_last_active_trace_id())
        with mlflow.start_span("062-finite-frame-review-plan", span_type="CHAIN") as summary:
            summary.set_inputs(
                {
                    "condition_sha256": sha(root / "condition.json"),
                    "frame_sha256": sha(root / "frame-lock.json"),
                    "sample_sha256": sha(root / "private/sample-plan.json"),
                }
            )
            summary.set_outputs(
                {key: value for key, value in plan.items() if key not in ("sample", "reused")}
            )
            summary.set_attributes(
                {
                    "label_status": "unreviewed",
                    "service_approved": False,
                    "independent_evaluation": False,
                    "source_voice_identity_verified": False,
                }
            )
        trace_id = mlflow.get_last_active_trace_id()
        mlflow.flush_trace_async_logging()
        trace = mlflow.get_trace(trace_id)
        assert trace is not None
        issue = mlflow.genai.create_issue(
            "062: 새 수락 프레임의 독립 청취와 모집단 범위 확인 대기",
            severity=IssueSeverity.MEDIUM,
            description="고정 조건으로 공개 타임라인 프레임을 추론했다. "
            "수락 표본은 무복원 추출했으나 사람 정답은 아직 없다. "
            "게임/같이보기/다른 가창자가 포함될 수 있어 실제 가창자 독립성과 운영 전체 대표성은 미확인이다. "
            "BGM/재생/토크는 독립 청취로 구분해야 하며 관측 수락률은 정밀도가 아니다. "
            "전체 표본 봉인 전 유한 프레임 인증도 하지 않는다.",
            categories=[IssueCategory.CORRECTNESS],
            source_run_id=active.info.run_id,
            experiment_id=experiment.experiment_id,
            last_seen_timestamp=trace.info.request_time,
            metadata={"label_status": "unreviewed", "service_approved": "false"},
        )
        mlflow.log_issue(
            trace_id=trace_id,
            issue_id=issue.issue_id,
            run_id=active.info.run_id,
            source=AssessmentSource(source_type=AssessmentSourceType.CODE, source_id="tracksync-062"),
            evidence=IssueEvidence(
                summary="새 query 추론·고정 수락 모집단·미검수 표본과 source metadata 한계를 보존한다.",
                primary_span_id=summary.span_id,
                steps=[
                    IssueEvidenceStep(
                        span_id=summary.span_id,
                        text=f"accepted={plan['accepted_count']}; labels=0; service_approved=false",
                        highlights=["labels=0", "service_approved=false"],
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
        assert snapshot() == before
        saved = {
            "run_id": active.info.run_id,
            "experiment_id": experiment.experiment_id,
            "dataset_id": dataset_id,
            "dataset_rows": plan["batch_size"],
            "expectations_count": 0,
            "query_traces": traces,
            "summary_trace": trace_id,
            "issue_id": issue.issue_id,
            "input_sha256": checksum,
            "parents_unchanged": True,
            "label_status": "unreviewed",
            "service_approved": False,
            "independent_evaluation": False,
            "url": f"{DEV_MLFLOW_URI}/#/experiments/{experiment.experiment_id}/runs/{active.info.run_id}",
        }
    if not dataset_id:
        saved.pop("dataset_id")
    write_once(receipt_path, saved)
    return {**saved, "reused": False}


if __name__ == "__main__":
    print(json.dumps(publish()), flush=True)
