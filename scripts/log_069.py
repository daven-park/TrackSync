"""Append sealed pilot gold and fixed evaluation without rewriting prior collections."""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path

from audit_049 import Document, read, write_once
from evaluate_069 import evaluate as compare
from mlflow_endpoint import DEV_MLFLOW_URI
from prepare_058 import sha
from prepare_069 import ROOT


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
            "064",
            "065-bilingual",
            "066",
            "067",
            "068-recovered",
        )
    ]
    parents = [read(path) for path in paths]
    reserved = {"parents-before.json", "mlflow-input-manifest.json", "mlflow-receipt.json"}
    files = [
        (path, "evaluation/" + path.relative_to(root).as_posix())
        for path in sorted(root.rglob("*"))
        if path.is_file() and path.relative_to(root).as_posix() not in reserved
    ]
    files.append((Path(__file__), "code/" + Path(__file__).name))
    files += [
        (Path(name), "code/" + Path(name).name)
        for name in ("scripts/prepare_069.py", "scripts/embed_069.py", "scripts/evaluate_069.py")
    ]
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
        "source_spec": "069",
        "run_kind": "recorded_locked_fresh_pilot",
        "dataset_role": "fresh_label_blind_locked_pilot",
        "independent_evaluation": "false",
        "service_approved": "false",
        "model_training": "false",
        "labels_from_model": "false",
        "human_labels_rewritten": "false",
        "mlflow.parentRunId": parents[-1]["run_id"],
        "input_sha256": checksum,
        "source_unreviewed_dataset_id": parents[-1]["dataset_id"],
    }
    with mlflow.start_run(run_name="069-sealed-fresh-pilot-evaluation", tags=tags) as active:
        mlflow.log_params(
            {
                "threshold": 0.5815728306770325,
                "reference_songs": 408,
                "reference_vectors": 816,
                "source_seal": result["source_seal"],
                "evidence_role": "locked_fresh_source_pilot",
                "precision_is_defined": result["summary_approved"]["fixed_policy_successful"][
                    "observed_precision"
                ]
                is not None,
            }
        )
        kinds = result["summary_approved"]["kinds"]
        mlflow.log_metrics(
            {
                "sealed_human_windows": 8,
                "known": kinds["known"],
                "outside": kinds["unknown"],
                "non_singing": kinds["non_singing"],
                "accepted": result["summary_approved"]["fixed_policy_successful"]["accepted_labeled"],
                "outside_rejected": kinds["unknown"]
                - result["summary_approved"]["fixed_policy_successful"]["outside_accepts"],
                "non_singing_rejected": kinds["non_singing"]
                - result["summary_approved"]["fixed_policy_successful"]["non_singing_accepts"],
                "new_model_inferences": result["new_query_vectors"],
                "new_query_vectors": result["new_query_vectors"],
                "new_reference_vectors": 0,
                "agent_created_human_labels": 0,
                "identity_connections": 0,
                "correct": result["summary_approved"]["fixed_policy_successful"]["correct"],
                "known_correct_fill": result["summary_approved"]["known_correct_fill_including_failures"],
                "observed_precision": result["summary_approved"]["fixed_policy_successful"][
                    "observed_precision"
                ],
                "precision_gate_passed": 0,
                "coverage_candidates": kinds["unknown"],
            }
        )
        dataset = create_dataset(
            name="tracksync_069_sealed_fresh_pilot_" + checksum[:12],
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
                        "chapter_index": row["item"]["chapter_index"],
                        "start": row["item"]["start"],
                        "end": row["item"]["end"],
                        "query_sha256": row.get("npz_sha256"),
                    },
                    "expectations": {
                        "original_span": row["original_span"],
                        "strict_identity": row["strict"],
                        "review_sha256": result["source_seal"],
                    },
                    "tags": {
                        "role": "locked_fresh_source_pilot",
                        "label_source": "sealed_human_attestation",
                    },
                }
            )
            with mlflow.start_span("069-recorded-locked-pilot", span_type="RETRIEVER") as span:
                span.set_inputs(
                    {
                        "identity": row["identity"],
                        "video_id": row["video_id"],
                        "query_sha256": row.get("npz_sha256"),
                    }
                )
                span.set_outputs(row)
                span.set_attributes(
                    {
                        "inference_executed": False,
                        "recorded_inference_outputs": True,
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
        with mlflow.start_span("069-locked-pilot-summary", span_type="CHAIN") as summary:
            summary.set_inputs(
                {"source_seal": result["source_seal"], "evaluation_sha256": sha(root / "evaluation.json")}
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
                    "known_rank_evaluable": bool(result["summary_approved"]["rank"]["n"]),
                    "service_approved": False,
                    "independent_evaluation": False,
                }
            )
        trace_id = mlflow.get_last_active_trace_id()
        mlflow.flush_trace_async_logging()
        trace = mlflow.get_trace(trace_id)
        assert trace is not None
        issue = mlflow.genai.create_issue(
            "069: 새 파일럿2건 정답 수락·서비스95% 근거 부족",
            severity=IssueSeverity.MEDIUM,
            description="새봉인8구간을 고정408/816과 임계값으로 평가했다. 목록내2/2정답채움, "
            "목록밖4/말소리2는모두거절했다. 전체가창채움2/6, 수락정밀도2/2다. "
            "단측이항p=.9025·표본/독립성한계로95%게이트는미통과다. 학습/조건보정0.",
            categories=[IssueCategory.CORRECTNESS],
            source_run_id=active.info.run_id,
            experiment_id=experiment.experiment_id,
            last_seen_timestamp=trace.info.request_time,
            metadata={"role": "locked_fresh_source_pilot", "service_approved": "false"},
        )
        mlflow.log_issue(
            trace_id=trace_id,
            issue_id=issue.issue_id,
            run_id=active.info.run_id,
            source=AssessmentSource(source_type=AssessmentSourceType.CODE, source_id="tracksync-069"),
            evidence=IssueEvidence(
                summary="known2/accepted2/correct2, 전체가창2/6, 서비스95%승인false.",
                primary_span_id=summary.span_id,
                steps=[
                    IssueEvidenceStep(
                        span_id=summary.span_id,
                        text="known=2; accepted=2; correct=2; p_value=.9025; service_approved=false",
                        highlights=["correct=2", "service_approved=false"],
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
            "query_traces": traces,
            "summary_trace": trace_id,
            "issue_id": issue.issue_id,
            "source_unreviewed_dataset_id": parents[-1]["dataset_id"],
            "source_seal": result["source_seal"],
            "input_sha256": checksum,
            "parents_unchanged": True,
            "new_model_inferences": result["new_query_vectors"],
            "new_query_vectors": result["new_query_vectors"],
            "service_approved": False,
            "independent_evaluation": False,
            "url": f"{DEV_MLFLOW_URI}/#/experiments/{experiment.experiment_id}/runs/{active.info.run_id}",
        }
    write_once(receipt_path, saved)
    return {**saved, "reused": False}


if __name__ == "__main__":
    print(json.dumps(publish()), flush=True)
