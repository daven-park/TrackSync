"""Preserve sealed, locked pilot evidence without changing its labels or decisions."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path

from assist_037 import write_json
from diagnose_042 import read_json, sha
from embed_045 import query_items, stem, verify_part
from evaluate_045 import validate_lock
from mlflow_endpoint import DEV_MLFLOW_URI
from prepare_045 import DEFAULT_ROOT, SOURCE, verify_root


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
    test_receipt = read_json(root / "test-evaluation-receipt.json")
    assert test_receipt["result_sha256"] == sha(root / "test-results.json")
    assert test_receipt["evaluations"] == 1
    assert test_receipt["inputs"]["lock_sha256"] == sha(root / "configuration-lock.json")
    for split in ("calibration", "test"):
        for row in query_items(root, split):
            path = root / "parts" / split / f"{stem(row['identity'])}.npz"
            verify_part(path, root)
            if split == "test":
                assert test_receipt["inputs"]["queries"][path.name] == {
                    "npz": sha(path),
                    "metadata": sha(path.with_suffix(".json")),
                }
    for row in read_json(root / "reference-plan.json"):
        verify_part(root / "parts/refs" / f"{stem(row['song_id'])}.npz", root)
    assert not list((root / "temporary").iterdir())
    assert not [p for p in root.rglob("*") if p.suffix in {".wav", ".m4a", ".mp3", ".opus", ".webm", ".mp4"}]
    files = sorted(p for p in root.rglob("*") if p.is_file() and not p.name.startswith("mlflow-"))
    manifest = {p.relative_to(root).as_posix(): sha(p) for p in files}
    manifest["publisher_code"] = sha(Path(__file__))
    fingerprint = hashlib.sha256(json.dumps(manifest, sort_keys=True).encode()).hexdigest()
    mlflow.set_tracking_uri(DEV_MLFLOW_URI)
    client = MlflowClient()
    parent = read_json(SOURCE / "mlflow-receipt.json")
    preparation = get_dataset(dataset_id=parent["dataset_id"]).to_df()
    assert len(preparation) == 12 and all(not v for v in preparation["expectations"].tolist())
    preparation_before = preparation[["inputs", "expectations"]].to_json()
    receipt_path = root / "mlflow-receipt.json"
    if receipt_path.exists():
        receipt = read_json(receipt_path)
        assert receipt["input_sha256"] == fingerprint, "published pilot evidence changed"
        assert client.get_run(receipt["run_id"]).info.status == "FINISHED"
        for dataset_id in receipt["datasets"].values():
            assert len(get_dataset(dataset_id=dataset_id).to_df()) == 6
        print(json.dumps({**receipt, "reused": True}), flush=True)
        return
    experiment = client.get_experiment_by_name("TrackSync/recognition-validation")
    assert experiment is not None
    mlflow.set_experiment(experiment_id=experiment.experiment_id)
    tags = {
        "source_spec": "045",
        "dataset_role": "independent_pilot_20s_scope",
        "run_kind": "recorded_output",
        "synthetic": "false",
        "training": "false",
        "service_approved": "false",
        "independent_test_consumed": "true",
        "eligible_for_reuse_as_independent_test": "false",
        "parent_analysis_run": parent["run_id"],
        "parent_dataset_id": parent["dataset_id"],
        "input_sha256": fingerprint,
        "configuration_lock_sha256": sha(root / "configuration-lock.json"),
        "unknown_definition": "human_declared_outside_without_exact_metadata_match",
        "operating_point_comparison": "calibration_fitted_raw_vs_historical_cosine",
        "whole_segmentation_evaluated": "false",
    }
    with mlflow.start_run(
        experiment_id=experiment.experiment_id, run_name="045-sealed-raw-blind-pilot", tags=tags
    ) as run:
        mlflow.log_params(
            {
                "reference_songs": 405,
                "reference_windows": 810,
                "query_window_seconds": 20,
                "raw_distance": "squared_euclidean_divided_by_dimension",
                "raw_reject_all": lock["raw_rule"]["reject_all"],
                "raw_rule_reason": lock["raw_rule"]["reason"],
                "raw_threshold": str(lock["raw_rule"]["threshold"]),
                "cosine_threshold": 0.6362808346748352,
                "human_attestation": "independently_listened_and_predictions_unseen",
                "identity_mapping": "unique_exact_normalized_title_artist_only",
            }
        )
        datasets, traces = {}, []
        for split in ("calibration", "test"):
            result = read_json(root / f"{split}-results.json")
            assert result["synthetic"] is False
            summary = result["summary"]
            metrics = {f"{split}_windows": summary["windows"]}
            metrics.update({f"{split}_{key}_windows": v for key, v in summary["kinds"].items()})
            metrics[f"{split}_distinct_declared_song_identities"] = summary[
                "distinct_declared_song_identities"
            ]
            for name in ("raw_known_rank", "cosine_known_rank"):
                metrics.update({f"{split}_{name}_{k}": v for k, v in summary[name].items() if v is not None})
            for policy, values in summary["policies"].items():
                metrics.update({f"{split}_{policy}_{k}": v for k, v in values.items() if v is not None})
            mlflow.log_metrics(metrics)
            dataset = create_dataset(
                name=f"tracksync_045_{split}_sealed_{fingerprint[:12]}",
                experiment_id=experiment.experiment_id,
                tags={**tags, "assigned_split": split, "human_declared": "true"},
            )
            records = []
            for row in result["rows"]:
                inputs = {k: row[k] for k in ("identity", "video_id", "start", "end", "query_sha256")}
                expectations = {
                    "original_span": row["original_span"],
                    "resolved": row["resolved"],
                    "reviewer": row["reviewer"],
                    "reviewed_at": row["reviewed_at"],
                    "independent_listening_attested": True,
                    "predictions_seen": False,
                    "excluded_from_accuracy": row["resolved"]["kind"] in ("unresolved", "ambiguous"),
                }
                records.append({"inputs": inputs, "expectations": expectations, "tags": tags})
                with mlflow.start_span("045-recorded-pilot-window", span_type="RETRIEVER") as span:
                    span.set_inputs(inputs)
                    span.set_outputs(row)
                    span.set_attributes(
                        {
                            "observation_type": "recorded_output",
                            "inference_reexecuted_in_trace": False,
                            "trace_duration_is_inference_latency": False,
                            "assigned_split": split,
                            "gold_scope": "human_declared_20s_window",
                        }
                    )
                traces.append(mlflow.get_last_active_trace_id())
            dataset.merge_records(records)
            frame = get_dataset(dataset_id=dataset.dataset_id).to_df()
            assert len(frame) == 6 and all(frame["expectations"].tolist())
            datasets[split] = dataset.dataset_id
        with mlflow.start_span("045-readiness-evidence", span_type="CHAIN") as readiness:
            readiness.set_inputs({"configuration_lock_sha256": tags["configuration_lock_sha256"]})
            readiness.set_outputs(
                {"service_approved": False, "test_known_windows": 0, "raw_rule": lock["raw_rule"]}
            )
            readiness.set_attributes({"observation_type": "recorded_output", "inference_executed": False})
        readiness_id = mlflow.get_last_active_trace_id()
        mlflow.flush_trace_async_logging()
        trace = mlflow.get_trace(readiness_id)
        assert trace is not None
        issue = mlflow.genai.create_issue(
            "045: 양성 test 부족과 보정 거리 겹침으로 서비스 승인 보류",
            severity=IssueSeverity.MEDIUM,
            description=(
                "test known=0이므로 곡 식별 정확도 분모가 없다. calibration known=1의 거리 1.482480과 "
                "outside 선언 창의 최소 거리 1.479797이 겹쳐 사전 규칙이 reject_all로 고정됐다. "
                "test 밖 선언 2창/비가창 3창 수락 0은 100% 정확도의 근거가 아니다. "
                "원본 선언/정답/고정 카탈로그를 고치지 않았다. 추가 양성 검증은 새 독립 자료로 진행해야 한다."
            ),
            categories=[IssueCategory.CORRECTNESS],
            source_run_id=run.info.run_id,
            experiment_id=experiment.experiment_id,
            last_seen_timestamp=trace.info.request_time,
            metadata={"origin": "deterministic_pilot_readiness", "service_approved": "false"},
        )
        mlflow.log_issue(
            trace_id=readiness_id,
            issue_id=issue.issue_id,
            run_id=run.info.run_id,
            source=AssessmentSource(source_type=AssessmentSourceType.CODE, source_id="tracksync-045"),
            evidence=IssueEvidence(
                summary="보정 거리 겹침·test 양성 0: 독립 서비스 정확도 미확정",
                primary_span_id=readiness.span_id,
                steps=[
                    IssueEvidenceStep(
                        span_id=readiness.span_id,
                        text="test_known_windows=0; reject_all=true",
                        highlights=["test_known_windows=0", "reject_all=true"],
                    )
                ],
            ),
        )
        mlflow.flush_trace_async_logging()
        linked = mlflow.get_trace(readiness_id)
        assert linked is not None and any(
            isinstance(item, IssueReference) and item.issue_id == issue.issue_id
            for item in linked.info.assessments
        )
        for path in files:
            relative = path.relative_to(root)
            mlflow.log_artifact(str(path), artifact_path=(Path("evidence") / relative.parent).as_posix())
        write_json(root / "mlflow-input-manifest.json", manifest)
        mlflow.log_artifact(str(root / "mlflow-input-manifest.json"))
        mlflow.log_artifact(__file__, artifact_path="code")
        preparation_after = get_dataset(dataset_id=parent["dataset_id"]).to_df()
        assert preparation_after[["inputs", "expectations"]].to_json() == preparation_before
        receipt = {
            "run_id": run.info.run_id,
            "input_sha256": fingerprint,
            "datasets": datasets,
            "dataset_rows": {"calibration": 6, "test": 6},
            "recorded_window_traces": traces,
            "readiness_trace": readiness_id,
            "issue_id": issue.issue_id,
            "parent_preparation_dataset_unchanged": True,
            "service_approved": False,
            "independent_test_consumed": True,
            "url": f"{DEV_MLFLOW_URI}/#/experiments/{experiment.experiment_id}/runs/{run.info.run_id}",
        }
        write_json(receipt_path, receipt)
        print(json.dumps(receipt), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=DEFAULT_ROOT)
    publish(parser.parse_args().root)
