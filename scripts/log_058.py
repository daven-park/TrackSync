"""Publish immutable sealed pilot evidence as a new labeled child of the blind preparation."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path

from audit_049 import Document, read, write_once
from embed_045 import stem
from evaluate_058 import compare
from mlflow_endpoint import DEV_MLFLOW_URI
from prepare_058 import DEFAULT_ROOT, sha


def publish(root: Path) -> Document:
    os.environ["MLFLOW_DISABLE_TELEMETRY"] = "true"
    os.environ["MLFLOW_DISABLE_AGENT_HINT"] = "1"
    import mlflow
    from mlflow.entities import AssessmentSource, AssessmentSourceType
    from mlflow.entities.issue import IssueCategory, IssueSeverity
    from mlflow.entities.issue_evidence import IssueEvidence, IssueEvidenceStep
    from mlflow.genai.datasets import create_dataset, get_dataset
    from mlflow.tracking import MlflowClient

    assert compare(root)["reused"]
    result = read(root / "pilot-results.json")
    assert not result["synthetic"] and not result["threshold_refitted"]
    assert not result["service_approved"] and result["new_test_consumed"]
    reserved = {"parents-before.json", "mlflow-input-manifest.json", "mlflow-receipt.json"}
    files = [
        (p, "pilot/" + p.relative_to(root).as_posix())
        for p in sorted(root.rglob("*"))
        if p.is_file() and p.relative_to(root).as_posix() not in reserved
    ]
    files.append((Path(__file__), "code/" + Path(__file__).name))
    parent_paths = [
        Path(f"E:/TrackSync/experiments/review-{number}/mlflow-receipt.json")
        for number in ("046", "047", "049", "050", "052", "054", "055", "056", "057")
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
    protocol = read(root / "protocol.json")
    document = read(root / "inputs/test.sealed.json")
    tags = {
        "source_spec": "058",
        "run_kind": "recorded_output",
        "dataset_role": "locked_new_source_pilot",
        "independent_evaluation": "false",
        "service_approved": "false",
        "training": "false",
        "threshold_refitted": "false",
        "human_label_rewritten": "false",
        "new_test_consumed": "true",
        "mlflow.parentRunId": parents[-1]["run_id"],
        "preparation_dataset_id": parents[-1]["dataset_id"],
        "input_sha256": checksum,
        "publisher_source_sha256": sha(Path(__file__)),
    }
    with mlflow.start_run(run_name="058-sealed-locked-new-source-pilot", tags=tags) as active:
        mlflow.log_params(
            {
                "cosine_threshold": result["threshold"],
                "target_precision_goal": 0.95,
                "reference_songs": 405,
                "reference_vectors": 810,
                "source_videos": 2,
                "probability_sampled": False,
                "independence_attested": False,
                "whole_segmentation_evaluated": False,
                "labels": "strict original human declarations; outside never remapped",
                "test_reuse_as_fresh_evidence_allowed": False,
            }
        )
        metrics = {"new_query_inferences": 12, "new_reference_inferences": 0, "new_datasets": 1}

        def collect(prefix: str, value: object) -> None:
            if isinstance(value, dict):
                for key, item in value.items():
                    collect(prefix + "_" + str(key), item)
            elif isinstance(value, (float, int)) and not isinstance(value, bool):
                metrics[prefix] = value

        collect("pilot", result["summary"])
        mlflow.log_metrics(metrics)
        dataset = create_dataset(
            name="tracksync_058_sealed_locked_pilot_" + checksum[:12],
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
                "strict_identity": row["resolved"],
                "label_packet_sha256": document["packet_sha256"],
                "source_seal": protocol["source_seal"],
                "reviewer": document["reviewer"],
                "reviewed_at": document["reviewed_at"],
                "listened_independently": document["listened_independently"],
                "predictions_seen": document["predictions_seen"],
                "human_label_rewritten": False,
                "role": "test",
            }
            records.append({"inputs": record_inputs, "expectations": expectations, "tags": tags})
            metadata = read(root / "parts/test" / (stem(row["identity"]) + ".json"))
            with mlflow.start_span("058-recorded-sealed-query", span_type="RETRIEVER") as span:
                span.set_inputs(record_inputs)
                span.set_outputs({"result": row, "extraction": metadata})
                span.set_attributes(
                    {
                        "observation_type": "recorded_output",
                        "query_inference_executed": True,
                        "inference_reexecuted_in_trace": False,
                        "trace_duration_is_inference_latency": False,
                        "model_training": False,
                        "role": "locked_new_source_pilot",
                    }
                )
            traces.append(mlflow.get_last_active_trace_id())
        dataset.merge_records(records)
        frame = get_dataset(dataset_id=dataset.dataset_id).to_df()
        assert len(frame) == 12 and all(frame["expectations"].tolist())
        with mlflow.start_span("058-fixed-policy-readiness", span_type="CHAIN") as readiness:
            readiness.set_inputs({"result_sha256": sha(root / "pilot-results.json")})
            readiness.set_outputs(result["summary"])
            readiness.set_attributes(
                {
                    "observation_type": "recorded_output",
                    "inference_executed": False,
                    "service_approved": False,
                }
            )
        summary_trace = mlflow.get_last_active_trace_id()
        mlflow.flush_trace_async_logging()
        trace = mlflow.get_trace(summary_trace)
        assert trace is not None
        policy = result["summary"]["fixed_policy"]
        issue = mlflow.genai.create_issue(
            "058: 새 방송 잠금 평가 결과와 95% 승인 보류",
            severity=IssueSeverity.MEDIUM,
            description="봉인된12창·2방송에 기존 cosine 임계값을 그대로 적용했다. "
            f"정답수락={policy['correct']}/{policy['accepted_labeled']}; "
            f"목록내 정답채움={policy['known_correct_fill']}. "
            "outside 원문·오수락·미수락을 보존하며 임계값을 재보정하지 않았다. "
            "알려진5창은4곡이고 교체6곡과 겹치지 않는다. "
            "단서표집·군집·독립성 미확정으로 서비스95% 승인은 불가하다.",
            categories=[IssueCategory.CORRECTNESS],
            source_run_id=active.info.run_id,
            experiment_id=experiment.experiment_id,
            last_seen_timestamp=trace.info.request_time,
            metadata={"role": "locked_new_source_pilot", "service_approved": "false"},
        )
        mlflow.log_issue(
            trace_id=summary_trace,
            issue_id=issue.issue_id,
            run_id=active.info.run_id,
            source=AssessmentSource(source_type=AssessmentSourceType.CODE, source_id="tracksync-058"),
            evidence=IssueEvidence(
                summary="고정 정책·원문 봉인과 소규모 파일럿의 한계를 함께 보존한다.",
                primary_span_id=readiness.span_id,
                steps=[
                    IssueEvidenceStep(
                        span_id=readiness.span_id,
                        text="service_approved=false; threshold_refitted=false",
                        highlights=["service_approved=false"],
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
            "dataset_id": dataset.dataset_id,
            "dataset_rows": 12,
            "recorded_window_traces": traces,
            "summary_trace": summary_trace,
            "issue_id": issue.issue_id,
            "input_sha256": checksum,
            "parents_unchanged": True,
            "service_approved": False,
            "independent_evaluation": False,
            "url": f"{DEV_MLFLOW_URI}/#/experiments/{experiment.experiment_id}/runs/{active.info.run_id}",
        }
    write_once(receipt_path, saved)
    return {**saved, "reused": False}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=DEFAULT_ROOT)
    print(json.dumps(publish(parser.parse_args().root)))
