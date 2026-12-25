"""Publish the locked primary test separately from post-test identity proposals."""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path

from assist_037 import write_json
from diagnose_042 import read_json, sha
from evaluate_045 import fingerprint
from evaluate_047 import query_checksums, validate_lock
from mlflow_endpoint import DEV_MLFLOW_URI
from prepare_045 import verify_root
from prepare_047 import CALIBRATION, DEFAULT_ROOT, SOURCE

AUDIT = Path("E:/TrackSync/experiments/review-047-identity-audit/proposal.json")


def publish(root: Path) -> None:
    os.environ["MLFLOW_DISABLE_TELEMETRY"] = "true"
    os.environ["MLFLOW_DISABLE_AGENT_HINT"] = "1"
    import mlflow
    from mlflow.entities import AssessmentSource, AssessmentSourceType
    from mlflow.entities.assessment import IssueReference
    from mlflow.entities.issue import IssueCategory, IssueSeverity
    from mlflow.entities.issue_evidence import IssueEvidence, IssueEvidenceStep
    from mlflow.genai.datasets import create_dataset, get_dataset
    from mlflow.tracking import MlflowClient

    verify_root(root)
    lock = validate_lock(root)
    result = read_json(root / "test-results.json")
    receipt = read_json(root / "test-evaluation-receipt.json")
    assert receipt["evaluations"] == 1 and receipt["result_sha256"] == sha(root / "test-results.json")
    assert receipt["inputs"]["queries"] == query_checksums(root)
    assert receipt["inputs"]["lock_sha256"] == sha(root / "configuration-lock.json")
    assert result["independent_test_consumed"] and not result["eligible_for_reuse_as_independent_test"]
    audit = read_json(AUDIT)
    assert audit["primary_result_sha256"] == sha(root / "test-results.json")
    assert all(not p["used_to_change_primary_evaluation"] for p in audit["proposals"])
    pending = len(audit["proposals"])
    files = sorted(p for p in root.rglob("*") if p.is_file() and not p.name.startswith("mlflow-"))
    manifest = {p.relative_to(root).as_posix(): sha(p) for p in files}
    manifest["post_test_identity_proposal"] = sha(AUDIT)
    manifest["publisher_code"] = sha(Path(__file__))
    checksum = fingerprint(manifest)
    mlflow.set_tracking_uri(DEV_MLFLOW_URI)
    client = MlflowClient()
    path = root / "mlflow-receipt.json"
    if path.exists():
        saved = read_json(path)
        assert saved["input_sha256"] == checksum
        assert client.get_run(saved["run_id"]).info.status == "FINISHED"
        assert len(get_dataset(dataset_id=saved["dataset_id"]).to_df()) == 5
        print(json.dumps({**saved, "reused": True}), flush=True)
        return
    parent = read_json(SOURCE / "mlflow-receipt.json")
    calibration = read_json(CALIBRATION / "mlflow-receipt.json")
    preparation_before = get_dataset(dataset_id=parent["dataset_id"]).to_df()
    assert len(preparation_before) == 5 and all(not x for x in preparation_before["expectations"].tolist())
    preparation_snapshot = preparation_before[["inputs", "expectations"]].to_json()
    experiment = client.get_experiment_by_name("TrackSync/recognition-validation")
    assert experiment is not None
    mlflow.set_experiment(experiment_id=experiment.experiment_id)
    tags = {
        "source_spec": "047",
        "dataset_role": "sealed_independent_test_primary_strict_metadata",
        "synthetic": "false",
        "run_kind": "recorded_output",
        "training": "false",
        "service_approved": "false",
        "independent_test_consumed": "true",
        "eligible_for_reuse_as_independent_test": "false",
        "parent_analysis_run": parent["run_id"],
        "parent_preparation_dataset": parent["dataset_id"],
        "calibration_role": "reused_already_scored_development",
        "calibration_dataset_id": calibration["datasets"]["calibration"],
        "primary_identity_rule": "strict_as_locked_no_posthoc_corrections",
        "unknown_scope": "human_declared_outside_without_exact_metadata_match",
        "post_test_identity_confirmation_status_at_publication": "pending",
        "unknown_accepts_are_confirmed_musical_false_positives": "false_pending_identity_QA",
        "input_sha256": checksum,
    }
    with mlflow.start_run(
        experiment_id=experiment.experiment_id, run_name="047-sealed-test-strict-metadata-primary", tags=tags
    ) as run:
        mlflow.log_params(
            {
                "raw_rule_reason": lock["raw_rule"]["reason"],
                "raw_reject_all": lock["raw_rule"]["reject_all"],
                "secondary_threshold": lock["secondary_threshold"],
                "reference_songs": 405,
                "metadata_proposals_pending_at_publication": pending,
                "configuration_lock_sha256": sha(root / "configuration-lock.json"),
                "scope": "5 selected 20s windows, same performer, metadata enriched",
            }
        )
        summary = result["summary"]
        metrics = {"test_windows": summary["windows"], "new_query_embeddings": 5, "primary_evaluations": 1}
        metrics.update({f"test_{kind}_windows": count for kind, count in summary["kinds"].items()})
        for name in ("raw_known_rank", "cosine_known_rank"):
            metrics.update(
                {f"strict_primary_{name}_{key}": v for key, v in summary[name].items() if v is not None}
            )
        for policy, values in summary["policies"].items():
            metrics.update(
                {f"strict_primary_{policy}_{key}": v for key, v in values.items() if v is not None}
            )
        mlflow.log_metrics(metrics)
        dataset = create_dataset(
            name="tracksync_047_sealed_primary_" + checksum[:12],
            experiment_id=experiment.experiment_id,
            tags=tags,
        )
        records, traces = [], []
        for row in result["rows"]:
            inputs = {key: row[key] for key in ("identity", "video_id", "start", "end", "query_sha256")}
            expectations = {
                key: row[key]
                for key in ("original_span", "resolved", "reviewer", "reviewed_at", "label_packet_sha256")
            }
            expectations["source"] = "sealed_human_declaration_then_locked_strict_mapping"
            expectations["listened_independently"] = True
            expectations["predictions_seen"] = False
            records.append({"inputs": inputs, "expectations": expectations, "tags": tags})
            with mlflow.start_span("047-recorded-test-window", span_type="RETRIEVER") as span:
                span.set_inputs(inputs)
                span.set_outputs(row)
                span.set_attributes(
                    {
                        "observation_type": "recorded_output",
                        "inference_reexecuted_in_trace": False,
                        "trace_duration_is_inference_latency": False,
                        "primary_label_scope": "strict_as_locked",
                    }
                )
            traces.append(mlflow.get_last_active_trace_id())
        dataset.merge_records(records)
        frame = get_dataset(dataset_id=dataset.dataset_id).to_df()
        assert len(frame) == 5 and all(frame["expectations"].tolist())
        with mlflow.start_span("047-readiness-and-identity-QA", span_type="CHAIN") as readiness:
            readiness.set_inputs({"primary_result_sha256": sha(root / "test-results.json")})
            readiness.set_outputs(
                {
                    "service_approved": False,
                    "raw_rule": lock["raw_rule"],
                    "metadata_confirmation_pending": pending,
                    "unknown_accepts_are_not_confirmed_semantic_errors": True,
                }
            )
            readiness.set_attributes({"observation_type": "recorded_output", "inference_executed": False})
        trace_id = mlflow.get_last_active_trace_id()
        mlflow.flush_trace_async_logging()
        trace = mlflow.get_trace(trace_id)
        assert trace is not None
        issue = mlflow.genai.create_issue(
            "047: 문자열 정체 확인과 자동 채움 검증 보류",
            severity=IssueSeverity.MEDIUM,
            description=(
                "고정한 문자열 대조 기준으로 known 1개, 목록 밖 선언 4개다. "
                "두 입력은 철자·악센트 차이로 곡 정체 확인을 기다린다. "
                "cosine이 수락한 목록 밖 선언 1개를 실제 곡 오수락으로 단정하지 않는다. "
                "원본 판정과 최초 결과는 유지했다. known 1개는 raw 13위, cosine 5위다. "
                "raw 정책은 보정 거리 겹침으로 모두 거절한다. 서비스 승인 근거는 부족하다."
            ),
            categories=[IssueCategory.CORRECTNESS],
            source_run_id=run.info.run_id,
            experiment_id=experiment.experiment_id,
            last_seen_timestamp=trace.info.request_time,
            metadata={"origin": "post_test_metadata_QA_and_readiness", "primary_result_unchanged": "true"},
        )
        mlflow.log_issue(
            trace_id=trace_id,
            issue_id=issue.issue_id,
            run_id=run.info.run_id,
            source=AssessmentSource(source_type=AssessmentSourceType.CODE, source_id="tracksync-047"),
            evidence=IssueEvidence(
                summary="원본 판정과 최초 결과를 보존하고, 입력한 곡의 정체를 확인 중이다.",
                primary_span_id=readiness.span_id,
                steps=[
                    IssueEvidenceStep(
                        span_id=readiness.span_id,
                        text="raw_reject_all=true; identity_confirmation_pending=2",
                        highlights=["identity_confirmation_pending=2"],
                    )
                ],
            ),
        )
        mlflow.flush_trace_async_logging()
        updated = mlflow.get_trace(trace_id)
        assert updated is not None and any(
            isinstance(x, IssueReference) and x.issue_id == issue.issue_id for x in updated.info.assessments
        )
        for file in files:
            relative = file.relative_to(root)
            mlflow.log_artifact(
                str(file), artifact_path=(Path("primary-evidence") / relative.parent).as_posix()
            )
        mlflow.log_artifact(str(AUDIT), artifact_path="post-test-metadata-proposal-not-gold")
        mlflow.log_artifact(__file__, artifact_path="code")
        write_json(root / "mlflow-input-manifest.json", manifest)
        mlflow.log_artifact(str(root / "mlflow-input-manifest.json"))
        after = get_dataset(dataset_id=parent["dataset_id"]).to_df()
        assert after[["inputs", "expectations"]].to_json() == preparation_snapshot
        saved = {
            "run_id": run.info.run_id,
            "dataset_id": dataset.dataset_id,
            "dataset_rows": 5,
            "recorded_window_traces": traces,
            "readiness_trace": trace_id,
            "issue_id": issue.issue_id,
            "parent_preparation_dataset_unchanged": True,
            "reused_calibration_dataset_id": calibration["datasets"]["calibration"],
            "post_test_identity_proposals_not_used_as_gold": pending,
            "input_sha256": checksum,
            "url": f"{DEV_MLFLOW_URI}/#/experiments/{experiment.experiment_id}/runs/{run.info.run_id}",
        }
        write_json(path, saved)
        print(json.dumps(saved), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=DEFAULT_ROOT)
    publish(parser.parse_args().root)
