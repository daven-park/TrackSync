"""Evaluate the sealed pilot with failure-inclusive denominators and a locked cosine rule."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Literal

import numpy as np
from audit_049 import Document, read, write_once
from embed_069 import key, pending_items, score
from prepare_058 import sha
from prepare_069 import ROOT, SEAL, verify
from sample_062 import verify_replay

from setlister.pipeline.calibration_policy import CalibrationObservation, ScoreDirection, threshold_summary
from setlister.pipeline.precision_validation import (
    AcceptedCase,
    CaseLabel,
    EvidenceRole,
    PrecisionEvidence,
    evaluate_precision,
)
from setlister.pipeline.recognition_eval import rank_metrics, rank_of

THRESHOLD = 0.5815728306770325


def summarize(rows: list[Document], view: Literal["strict", "derived"], ids: list[str]) -> Document:
    labels = {
        "known": CaseLabel.KNOWN,
        "unknown": CaseLabel.OUTSIDE,
        "non_singing": CaseLabel.NON_SINGING,
        "unresolved": CaseLabel.UNRESOLVED,
        "ambiguous": CaseLabel.UNRESOLVED,
    }
    observations, ranks = [], []
    successful = [row for row in rows if row["status"] == "success"]
    for row in successful:
        resolved = row[view]
        observations.append(
            CalibrationObservation(
                case_id=row["identity"],
                source_id=row["video_id"],
                predicted_song_id=row["predicted_song_id"],
                label=labels[resolved["kind"]],
                expected_song_id=resolved["song_id"],
                score=row["score"],
            )
        )
        if resolved["kind"] == "known":
            ranks.append(rank_of(row["ranking"], resolved["song_id"]))
    fixed = threshold_summary(observations, ScoreDirection.HIGHER, THRESHOLD)
    known = sum(row[view]["kind"] == "known" for row in rows)
    singing = sum(row["original_span"]["kind"] == "singing" for row in rows)
    accepted = tuple(
        AcceptedCase(**item.model_dump(exclude={"score"})) for item in observations if item.score >= THRESHOLD
    )
    gate = evaluate_precision(
        PrecisionEvidence(
            cases=accepted,
            reference_song_ids=tuple(ids),
            role=EvidenceRole.TEST,
            consumed=False,
            labels_blind_and_sealed=True,
            policy_locked_before_test=True,
            probability_sampled=False,
            independence_attested=False,
            fixed_sample_size=True,
            provenance_verified=True,
        ),
        0.95,
    )
    return {
        "total": len(rows),
        "successful": len(successful),
        "failed": len(rows) - len(successful),
        "kinds": {name: sum(row[view]["kind"] == name for row in rows) for name in labels},
        "fixed_policy_successful": fixed.model_dump(mode="json"),
        "known_total_including_failures": known,
        "known_failed": sum(row[view]["kind"] == "known" and row["status"] != "success" for row in rows),
        "known_correct_fill_including_failures": fixed.correct / known if known else None,
        "declared_singing_total": singing,
        "all_declared_singing_correct_fill": fixed.correct / singing if singing else None,
        "rank": rank_metrics(ranks).model_dump(mode="json"),
        "precision_gate": gate.model_dump(mode="json"),
    }


def evaluate(root: Path = ROOT) -> Document:
    frame = verify(root)
    assert not pending_items(root, frame["windows"])
    inference = read(root / "inference-receipt.json")
    assert inference["frame_count"] == 8 and inference["execution_sha256"] == sha(
        root / "execution-lock.json"
    )
    assert all(sha(root / name) == digest for name, digest in inference["results"].items())
    paths = [
        Path(__file__),
        Path("scripts/embed_069.py"),
        Path("scripts/sample_062.py"),
        Path("src/setlister/pipeline/precision_validation.py"),
        Path("src/setlister/pipeline/calibration_policy.py"),
    ]
    inputs = {
        "manifest_sha256": sha(root / "manifest.json"),
        "inference_sha256": sha(root / "inference-receipt.json"),
        "code": {str(p.resolve()): sha(p) for p in paths},
    }
    receipt_path = root / "evaluation-receipt.json"
    if receipt_path.exists():
        receipt = read(receipt_path)
        assert receipt["inputs"] == inputs
        assert all(sha(root / name) == digest for name, digest in receipt["outputs"].items())
        return {**read(root / "evaluation.json"), "reused": True}
    write_once(root / "evaluation-lock.json", inputs)
    threshold = read(root / "condition.json")["threshold"]
    assert threshold == THRESHOLD
    identities = {row["identity"]: row for row in read(root / "identity-plan.json")["rows"]}
    with np.load(root / "references.npz", allow_pickle=False) as data:
        reference, all_ids = data["raw"].copy(), data["ids"].tolist()
    ids = sorted(set(all_ids))
    assert reference.shape == (816, 1024) and len(ids) == 408
    rows, checks = [], []
    for item in frame["windows"]:
        recorded = read(root / "private/results" / (key(item["identity"]) + ".json"))
        row = {**recorded, **identities[item["identity"]], "video_id": item["video_id"]}
        if row["status"] == "success":
            with np.load(
                root / "private/parts" / (key(item["identity"]) + ".npz"), allow_pickle=False
            ) as part:
                replay = score(part["raw"], reference, all_ids, threshold)
            checks.append({"identity": row["identity"], **verify_replay(recorded, replay)})
            row["derived_expected_rank"] = (
                rank_of(row["ranking"], row["derived"]["song_id"]) if row["derived"]["song_id"] else None
            )
        rows.append(row)
    loads = [read(p) for p in (root / "provenance").glob("load-*.json")]
    timings = {
        "model_load_commands": len(loads),
        "model_load_seconds": sum(row["seconds"] for row in loads),
        "download_seconds": sum(row.get("download_seconds", 0) for row in rows),
        "decode_seconds": sum(row.get("decode_seconds", 0) for row in rows),
        "feature_and_embedding_seconds": sum(row.get("feature_and_embedding_seconds", 0) for row in rows),
        "query_attempt_seconds": sum(row["total_seconds"] for row in rows),
        "is_end_to_end_service_latency": False,
    }
    assert not list((root / "temporary").rglob("*"))
    result = {
        "role": "locked_fresh_source_pilot",
        "source_seal": SEAL,
        "rows": rows,
        "summary_strict": summarize(rows, "strict", ids),
        "summary_approved": summarize(rows, "derived", ids),
        "per_source": {
            video: summarize([row for row in rows if row["video_id"] == video], "derived", ids)
            for video in sorted({row["video_id"] for row in rows})
        },
        "replay_checks": checks,
        "phase_timings": timings,
        "query_attempts": len(rows),
        "new_query_vectors": sum(row["status"] == "success" for row in rows),
        "new_reference_vectors": 0,
        "model_training": False,
        "threshold_refitted": False,
        "original_human_labels_modified": False,
        "source_voice_identity_verified": False,
        "independent_global_precision_evaluation": False,
        "first_evaluation_consumed_now": True,
        "service_approved": False,
    }
    write_once(root / "evaluation.json", result)
    write_once(
        receipt_path,
        {
            "inputs": inputs,
            "outputs": {name: sha(root / name) for name in ("evaluation.json", "evaluation-lock.json")},
        },
    )
    return {**result, "reused": False}


if __name__ == "__main__":
    result = evaluate()
    print(json.dumps({k: v for k, v in result.items() if k not in ("rows", "replay_checks")}), flush=True)
