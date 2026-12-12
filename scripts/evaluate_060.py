"""Fit explicitly developmental proposals while retaining strict labels and host separation."""

from __future__ import annotations

import argparse
import copy
import json
from pathlib import Path

import numpy as np
from audit_049 import Document, read, write_once
from embed_045 import stem
from evaluate_054 import observations
from evaluate_056 import score_rows
from prepare_058 import sha
from prepare_060 import ROOT, verify

from setlister.pipeline.calibration_audit import ConfidenceObservation, confidence_dominators, source_holdout
from setlister.pipeline.calibration_policy import ScoreDirection, calibration_frontier, threshold_summary
from setlister.pipeline.recognition_eval import rank_metrics

FIXED = 0.6007872819900513


def cohort_summary(rows: list[Document], catalog_ids: list[str], groups: dict[str, str]) -> Document:
    data = observations(rows, "cosine_top5")
    grouped = [
        case.model_copy(update={"source_id": groups[row["video_id"]]})
        for case, row in zip(data, rows, strict=True)
    ]
    frontier = calibration_frontier(data, ScoreDirection.HIGHER, 0.95)
    holdout = source_holdout(grouped, ScoreDirection.HIGHER, 0.95)
    assert all(fold.held_source_id not in fold.training_source_ids for fold in holdout.folds)
    confidence = [
        ConfidenceObservation(
            **case.model_dump(),
            raw_distance=float(row["raw_top5"][0][1]),
            cosine_margin=float(row["cosine_top5"][0][1] - row["cosine_top5"][1][1]),
        )
        for case, row in zip(grouped, rows, strict=True)
    ]
    witnesses = confidence_dominators(confidence, catalog_ids)
    host_count = len({groups[row["video_id"]] for row in rows})
    return {
        "kinds": {
            kind: sum(row["resolved"]["kind"] == kind for row in rows)
            for kind in ("known", "unknown", "non_singing", "unresolved")
        },
        "fixed_policy": threshold_summary(data, ScoreDirection.HIGHER, FIXED).model_dump(mode="json"),
        "frontier": frontier.model_dump(mode="json"),
        "host_holdout": holdout.model_dump(mode="json"),
        "host_groups": host_count,
        "host_holdout_meaningful": host_count >= 2,
        "rank": {
            name: rank_metrics(
                [row[name + "_expected_rank"] for row in rows if row["resolved"]["kind"] == "known"]
            ).model_dump(mode="json")
            for name in ("raw", "cosine")
        },
        "confidence_dominance": [row.model_dump(mode="json") for row in witnesses],
        "role": "posthoc_exploratory_development",
        "independent_evaluation": False,
        "service_approved": False,
    }


def analyze(rows: list[Document], catalog_ids: list[str], groups: dict[str, str]) -> Document:
    views = {}
    for view in ("strict", "metadata"):
        cases = copy.deepcopy(rows)
        if view == "strict":
            for row in cases:
                row["resolved"] = row["strict_resolved"]
        views[view] = {
            cohort: cohort_summary(
                [row for row in cases if cohort == "pooled" or row["cohort"] == cohort], catalog_ids, groups
            )
            for cohort in ("pooled", "prior054", "fresh058")
        }
    primary = views["strict"]["pooled"]["frontier"]["selected"]
    secondary = views["metadata"]["pooled"]["frontier"]["selected"]
    disagreements = [
        {
            "identity": row["identity"],
            "video_id": row["video_id"],
            "cohort": row["cohort"],
            "original_span": row["original_span"],
            "strict_identity": row["strict_resolved"],
            "frozen_metadata_identity": row["resolved"],
        }
        for row in rows
        if row["strict_resolved"]["kind"] != row["resolved"]["kind"]
        or row["strict_resolved"]["song_id"] != row["resolved"]["song_id"]
    ]
    needed = bool(
        disagreements
        and primary["threshold"] != secondary["threshold"]
        and secondary["correct"] > primary["correct"]
    )
    proposals = (
        [
            {
                "identity": row["identity"],
                "video_id": row["video_id"],
                "start": row["original_span"]["start"],
                "end": row["original_span"]["end"],
                "original_span": row["original_span"],
                "catalog_song_id_from_frozen_metadata": row["frozen_metadata_identity"]["song_id"],
                "identity_evidence": row["frozen_metadata_identity"].get("evidence", ""),
                "model_output_excluded": True,
                "new_label_generated": False,
            }
            for row in disagreements
        ]
        if needed
        else []
    )
    return {
        "role": "posthoc_exploratory_development",
        "views": views,
        "primary_choice": {"view": "strict", "cohort": "pooled"},
        "primary_policy": primary,
        "metadata_sensitivity_policy": secondary,
        "label_disagreements": disagreements,
        "membership_decision_needed": needed,
        "review_proposals": proposals,
        "policy_fitted_in_this_run": True,
        "model_training": False,
        "new_model_inferences": 0,
        "new_human_labels": 0,
        "human_labels_rewritten": False,
        "new_reference_vectors": 0,
        "independent_evaluation": False,
        "service_approved": False,
        "new_independent_test_consumed": False,
        "independent_precision_gate_evaluated": False,
        "host_groups_are_metadata_proxies": True,
    }


def compare(root: Path = ROOT) -> Document:
    verify(root)
    code = {
        str(Path(name).resolve()): sha(Path(name))
        for name in (
            "scripts/evaluate_060.py",
            "scripts/evaluate_056.py",
            "scripts/evaluate_054.py",
            "scripts/spike_033.py",
            "src/setlister/pipeline/calibration_policy.py",
            "src/setlister/pipeline/calibration_audit.py",
            "src/setlister/pipeline/raw_distance.py",
            "src/setlister/pipeline/recognition_eval.py",
        )
    }
    conditions = {
        "manifest_sha256": sha(root / "manifest.json"),
        "code": code,
        "primary_view": "strict",
        "primary_cohort": "pooled",
        "target_precision": 0.95,
    }
    receipt_path = root / "analysis-receipt.json"
    if receipt_path.exists():
        receipt = read(receipt_path)
        assert receipt["conditions"] == conditions
        assert all(sha(root / name) == digest for name, digest in receipt["outputs"].items()), (
            "analysis output changed"
        )
        return {**receipt, "reused": True, "analysis_reexecuted": False}
    write_once(root / "analysis-lock.json", conditions)
    for name in code:
        shutil_source = Path(name)
        target = root / "provenance" / shutil_source.name
        target.write_bytes(shutil_source.read_bytes())
    prior = read(root / "inputs/prior-results.json")["rows"]
    original_fresh = read(root / "inputs/fresh-comparison.json")["music"]["rows"]
    cohorts = read(root / "cohorts.json")["cases"]
    keys = (
        "identity",
        "video_id",
        "chapter_index",
        "start",
        "end",
        "original_span",
        "strict_resolved",
        "resolved",
        "query_sha256",
    )
    seeds = [
        {**{key: row[key] for key in keys}, "cohort": cohorts[row["identity"]]["cohort"]}
        for row in prior + original_fresh
    ]
    queries = {}
    for row in seeds:
        path = root / "queries" / (stem(row["identity"]) + ".npz")
        assert sha(path) == row["query_sha256"]
        with np.load(path, allow_pickle=False) as data:
            queries[row["identity"]] = data["raw"].copy()
    with np.load(root / "references.npz", allow_pickle=False) as data:
        reference, ids = data["raw"].copy(), data["ids"].tolist()
    scored = score_rows(seeds, queries, reference, ids)
    fresh = {row["identity"]: row for row in scored if row["cohort"] == "fresh058"}
    errors = {}
    for name in ("raw", "cosine"):
        error = 0.0
        for row in original_fresh:
            old, new = row[name + "_ranking"], fresh[row["identity"]][name + "_ranking"]
            assert [case[0] for case in old] == [case[0] for case in new]
            error = max(error, max(abs(a[1] - b[1]) for a, b in zip(old, new, strict=True)))
        assert error < (1e-10 if name == "raw" else 2e-6)
        errors[name] = error
    result = analyze(scored, sorted(set(ids)), read(root / "groups.json")["by_video_id"])
    provider = {
        row["song_id"]: row for row in json.loads((root / "inputs/prior-provider-plan.json").read_bytes())
    }
    catalog = {row["song_id"]: row for row in read(root / "inputs/prior-packet.json")["payload"]["catalog"]}
    for proposal in result["review_proposals"]:
        song_id = proposal["catalog_song_id_from_frozen_metadata"]
        proposal["catalog_entry"] = catalog[song_id]
        proposal["same_provider_id_metadata"] = provider[song_id]["provider_metadata"]
        proposal["frozen_identity_resolution_sha256"] = sha(root / "inputs/prior-identity-resolution.json")
    result.update(
        {
            "rows": scored,
            "windows": 24,
            "reference_songs": 405,
            "reference_vectors": 810,
            "reference_sha256": sha(root / "references.npz"),
            "fresh059_reproduction": {"ranking_reproduced": True, "max_absolute_score_difference": errors},
        }
    )
    write_once(root / "policy-analysis.json", result)
    write_once(
        root / "review-proposal.json",
        {
            "role": "posthoc_catalog_membership_review_proposal",
            "model_output_excluded": True,
            "new_labels": 0,
            "items": result["review_proposals"],
        },
    )
    receipt = {
        "conditions": conditions,
        "outputs": {
            name: sha(root / name)
            for name in ("policy-analysis.json", "review-proposal.json", "analysis-lock.json")
        },
        "service_approved": False,
    }
    write_once(receipt_path, receipt)
    return {**receipt, "reused": False, "analysis_reexecuted": True}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT)
    print(json.dumps(compare(parser.parse_args().root)))
