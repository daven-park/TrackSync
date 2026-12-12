"""Calibrate the user-approved derived view and freeze an unvalidated next-data condition."""

from __future__ import annotations

import argparse
import json
from datetime import UTC, datetime
from pathlib import Path

from audit_049 import Document, read, write_once
from derive_061 import ROOT, verify
from evaluate_060 import analyze, cohort_summary
from prepare_058 import sha

EXCLUSIONS = Path("E:/TrackSync/experiments/review-058/inputs/source057/preparation-lock.json")


def compare(root: Path = ROOT) -> Document:
    verify(root)
    code = {
        str(Path(name).resolve()): sha(Path(name))
        for name in (
            "scripts/evaluate_061.py",
            "scripts/evaluate_060.py",
            "src/setlister/pipeline/calibration_policy.py",
            "src/setlister/pipeline/calibration_audit.py",
            "src/setlister/pipeline/recognition_eval.py",
        )
    }
    conditions = {
        "manifest_sha256": sha(root / "manifest.json"),
        "code": code,
        "exclusion_plan_sha256": sha(EXCLUSIONS),
        "target_empirical_precision": 0.95,
        "primary_view": "provider_id_derived",
        "primary_cohort": "pooled",
    }
    receipt_path = root / "evaluation-receipt.json"
    if receipt_path.exists():
        receipt = read(receipt_path)
        assert receipt["conditions"] == conditions
        assert all(sha(root / name) == digest for name, digest in receipt["outputs"].items()), (
            "output changed"
        )
        return {**receipt, "reused": True, "analysis_reexecuted": False}
    write_once(root / "analysis-lock.json", conditions)
    for name in code:
        path = Path(name)
        (root / "provenance" / path.name).write_bytes(path.read_bytes())
    (root / "provenance/exclusion-plan.json").write_bytes(EXCLUSIONS.read_bytes())
    source = read(root / "inputs/source-analysis.json")
    derived = read(root / "derived-labels.json")
    groups = read(root / "groups.json")["by_video_id"]
    catalog = read(root / "inputs/catalog-packet.json")["payload"]["catalog"]
    ids = sorted(row["song_id"] for row in catalog)
    reproduction = analyze(source["rows"], ids, groups)
    assert (
        reproduction["views"] == source["views"]
        and reproduction["primary_policy"] == source["primary_policy"]
    )
    cohorts = {
        name: cohort_summary(
            [row for row in derived["rows"] if name == "pooled" or row["cohort"] == name], ids, groups
        )
        for name in ("pooled", "prior054", "fresh058")
    }
    primary = cohorts["pooled"]["frontier"]["selected"]
    original_rows = {row["identity"]: row for row in source["rows"]}
    assert all(
        row["original_span"] == original_rows[row["identity"]]["original_span"]
        and all(
            row[name + "_ranking"] == original_rows[row["identity"]][name + "_ranking"]
            for name in ("raw", "cosine")
        )
        for row in derived["rows"]
    )
    exclusions = read(EXCLUSIONS)
    condition = {
        "created_at": datetime.now(UTC).isoformat(),
        "role": "unvalidated_development_candidate",
        "primary_view": "provider_id_derived",
        "threshold": primary["threshold"],
        "ready_for_new_validation": primary["threshold"] is not None,
        "distance": "l2_cosine",
        "acceptance": "top1_score_greater_or_equal",
        "score_aggregation": "per-song maximum over two reference vectors",
        "window_seconds": 20,
        "dtype": "float32",
        "seed": 33,
        "batch_size": 1,
        "catalog_ids": 405,
        "reference_vectors": 810,
        "reference_sha256": sha(root / "references.npz"),
        "model_plan_sha256": sha(root / "model-plan.json"),
        "derivation_sha256": sha(root / "derived-labels.json"),
        "decision_sha256": sha(root / "inputs/decision.json"),
        "development_video_ids": sorted(groups),
        "excluded_video_ids": sorted(set(exclusions["excluded_video_ids"]) | set(groups)),
        "excluded_performer_ids": sorted(
            set(exclusions["excluded_performer_ids"]) | {"유람", "고세구", "아이네"}
        ),
        "target_precision_goal": 0.95,
        "confidence_goal": 0.95,
        "development_host_holdout": cohorts["pooled"]["host_holdout"],
        "host_voice_independence_attested": False,
        "independent_evaluation": False,
        "service_approved": False,
        "candidate_not_applied_to_product": True,
    }
    result = {
        "role": "posthoc_exploratory_development",
        "primary_choice": {"view": "provider_id_derived", "cohort": "pooled"},
        "primary_policy": primary,
        "cohorts": cohorts,
        "original060_reproduced": True,
        "original060_primary_policy": source["primary_policy"],
        "identity_connections": derived["connections"],
        "outside_decisions": derived["outside_decisions"],
        "decision_sha256": sha(root / "inputs/decision.json"),
        "primary_interpretation_changed_after_user_decision": True,
        "metric_definition_changed_from_original_strict": True,
        "policy_fitted_on_consumed_development_data": True,
        "human_labels_modified": False,
        "new_human_labels": 0,
        "new_model_inferences": 0,
        "model_training": False,
        "new_reference_vectors": 0,
        "independent_evaluation": False,
        "service_approved": False,
        "new_independent_test_consumed": False,
    }
    write_once(root / "calibration.json", result)
    write_once(root / "validation-condition.json", condition)
    receipt = {
        "conditions": conditions,
        "outputs": {
            name: sha(root / name)
            for name in (
                "calibration.json",
                "validation-condition.json",
                "analysis-lock.json",
                "provenance/exclusion-plan.json",
            )
        },
        "service_approved": False,
    }
    write_once(receipt_path, receipt)
    return {**receipt, "reused": False, "analysis_reexecuted": True}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT)
    print(json.dumps(compare(parser.parse_args().root)))
