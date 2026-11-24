"""Compare fixed-budget Music references on consumed pilot queries, explicitly as development."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
from audit_049 import Document, read, write_once
from audit_059 import ROOT
from embed_045 import stem
from embed_056 import verify_part
from evaluate_054 import observations
from evaluate_056 import score_rows
from prepare_058 import sha
from prepare_059 import verify

from setlister.pipeline.calibration_policy import ScoreDirection, threshold_summary
from setlister.pipeline.recognition_eval import rank_metrics
from setlister.pipeline.reference_windows import replace_reference_rows

THRESHOLD = 0.6007872819900513


def apply_policy(rows: list[Document]) -> None:
    for row in rows:
        row["accepted"] = row["cosine_top5"][0][1] >= THRESHOLD
        row["predicted_song_id"] = row["cosine_top5"][0][0]
        row["correct_known"] = (
            row["accepted"]
            and row["resolved"]["kind"] == "known"
            and row["predicted_song_id"] == row["resolved"]["song_id"]
        )


def fixed_summary(rows: list[Document]) -> Document:
    data = observations(rows, "cosine_top5")
    policy = threshold_summary(data, ScoreDirection.HIGHER, THRESHOLD)
    kinds = {
        kind: sum(row["resolved"]["kind"] == kind for row in rows)
        for kind in ("known", "unknown", "non_singing", "unresolved")
    }
    singing = kinds["known"] + kinds["unknown"]
    return {
        "role": "posthoc_exploratory_development",
        "kinds": kinds,
        "fixed_policy": policy.model_dump(mode="json"),
        "rank": {
            name: rank_metrics(
                [row[name + "_expected_rank"] for row in rows if row["resolved"]["kind"] == "known"]
            ).model_dump(mode="json")
            for name in ("raw", "cosine")
        },
        "per_source": {
            source: threshold_summary(
                [row for row in data if row.source_id == source], ScoreDirection.HIGHER, THRESHOLD
            ).model_dump(mode="json")
            for source in sorted({row.source_id for row in data})
        },
        "all_declared_singing_correct_fill": policy.correct / singing if singing else None,
        "accepted_including_unresolved": policy.accepted_labeled + policy.excluded_accepted,
        "consumed_test_reused_as_development": True,
        "independent_evaluation": False,
        "service_approved": False,
        "threshold_refitted": False,
        "independent_precision_gate_evaluated": False,
    }


def compare(root: Path = ROOT) -> Document:
    from run_059 import bind

    verify(root)
    bind(root)
    plan = read(root / "source-plan.json")["sources"]
    parts = {}
    for item in plan:
        if item["status"] == "ready":
            verify_part(root, item)
            path = root / "parts" / (item["song_id"] + ".npz")
            parts[item["song_id"]] = {"npz": sha(path), "metadata": sha(path.with_suffix(".json"))}
    assert not list((root / "temporary").rglob("*"))
    conditions = {
        "manifest_sha256": sha(root / "manifest.json"),
        "pilot_execution_lock_sha256": sha(root / "pilot-execution-lock.json"),
        "extraction_lock_sha256": sha(root / "execution-lock.json"),
        "parts": parts,
        "evaluation_code_sha256": sha(Path(__file__)),
        "threshold": THRESHOLD,
    }
    receipt_path = root / "comparison-receipt.json"
    if receipt_path.exists():
        receipt = read(receipt_path)
        assert receipt["conditions"] == conditions
        for name, digest in receipt["outputs"].items():
            assert sha(root / name) == digest, "comparison output changed"
        return {**receipt, "reused": True, "scoring_reexecuted": False}
    write_once(root / "analysis-lock.json", conditions)
    base = root / "inputs/baseline058"
    original = read(base / "pilot-results.json")["rows"]
    queries = {}
    for row in original:
        path = base / "parts/test" / (stem(row["identity"]) + ".npz")
        assert sha(path) == row["query_sha256"]
        with np.load(path, allow_pickle=False) as data:
            queries[row["identity"]] = data["raw"].copy()
    with np.load(base / "references.npz", allow_pickle=False) as data:
        old, ids = data["raw"].copy(), data["ids"].tolist()
    assert old.shape == (810, 1024) and len(set(ids)) == 405 and len(queries) == 12
    baseline = score_rows(original, queries, old, ids)
    differences = {}
    for name in ("raw", "cosine"):
        error = 0.0
        for previous, reproduced in zip(original, baseline, strict=True):
            a, b = previous[name + "_ranking"], reproduced[name + "_ranking"]
            assert [row[0] for row in a] == [row[0] for row in b], "baseline ranking order changed"
            error = max(error, max(abs(x[1] - y[1]) for x, y in zip(a, b, strict=True)))
        assert error < (1e-10 if name == "raw" else 2e-6), "baseline scores changed"
        differences[name] = error
    replacements = {}
    for item in plan:
        if item["status"] == "ready":
            with np.load(root / "parts" / (item["song_id"] + ".npz"), allow_pickle=False) as data:
                replacements[item["song_id"]] = data["raw"].copy()
    reference = replace_reference_rows(old, ids, replacements)
    unchanged = [index for index, song_id in enumerate(ids) if song_id not in replacements]
    assert old[unchanged].tobytes() == reference[unchanged].tobytes()
    target = root / "references.npz"
    assert not target.exists(), "partial comparison requires investigation"
    np.savez_compressed(
        target, raw=reference, ids=np.asarray(ids), norms=np.linalg.norm(reference.astype(np.float64), axis=1)
    )
    changed = score_rows(original, queries, reference, ids)
    apply_policy(baseline)
    apply_policy(changed)
    assert all(
        row["original_span"] == previous["original_span"]
        for row, previous in zip(changed, original, strict=True)
    )
    case_changes = []
    for before, after in zip(baseline, changed, strict=True):
        song_id = before["resolved"]["song_id"]
        case_changes.append(
            {
                "identity": before["identity"],
                "resolved": before["resolved"],
                "before_accepted": before["accepted"],
                "after_accepted": after["accepted"],
                "before_correct_known": before["correct_known"],
                "after_correct_known": after["correct_known"],
                **{
                    name: {
                        "before_rank": before[name + "_expected_rank"],
                        "after_rank": after[name + "_expected_rank"],
                        "before_top1": before[name + "_top5"][0],
                        "after_top1": after[name + "_top5"][0],
                        "before_expected_score": dict(before[name + "_ranking"]).get(song_id),
                        "after_expected_score": dict(after[name + "_ranking"]).get(song_id),
                    }
                    for name in ("raw", "cosine")
                },
            }
        )
    result = {
        "role": "posthoc_exploratory_development",
        "synthetic": False,
        "consumed_test_reused_as_development": True,
        "target_selection_is_posthoc": True,
        "new_source_selection_used_query_scores": False,
        "new_query_inferences": 0,
        "new_reference_vectors": 2 * len(replacements),
        "new_human_labels": 0,
        "human_labels_rewritten": False,
        "model_training": False,
        "threshold_refitted": False,
        "independent_evaluation": False,
        "service_approved": False,
        "whole_segmentation_evaluated": False,
        "outside_accepts_are_confirmed_musical_errors": False,
        "replaced_song_ids": list(replacements),
        "unchanged_songs": len(set(ids) - set(replacements)),
        "unchanged_rows": len(unchanged),
        "catalog_ids": 405,
        "reference_rows": 810,
        "baseline_reproduction": {"ranking_reproduced": True, "max_absolute_score_difference": differences},
        "baseline": {"summary": fixed_summary(baseline), "rows": baseline},
        "music": {"summary": fixed_summary(changed), "rows": changed},
        "case_changes": case_changes,
        "held_sources": [item for item in plan if item["status"] != "ready"],
    }
    write_once(root / "comparison.json", result)
    receipt = {
        "conditions": conditions,
        "outputs": {
            name: sha(root / name) for name in ("comparison.json", "references.npz", "analysis-lock.json")
        },
        "service_approved": False,
    }
    write_once(receipt_path, receipt)
    return {**receipt, "reused": False, "scoring_reexecuted": True}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT)
    print(json.dumps(compare(parser.parse_args().root)))
