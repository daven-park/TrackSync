"""Compare a separate reference condition on unchanged, already consumed calibration queries."""

from __future__ import annotations

import argparse
import copy
import json
from pathlib import Path

import numpy as np
import numpy.typing as npt
from audit_049 import Document, read, sha, write_once
from embed_045 import stem
from evaluate_054 import observations
from prepare_056 import DEFAULT_ROOT, bind_execution, verify
from spike_033 import normalized

from setlister.pipeline.calibration_audit import source_holdout
from setlister.pipeline.calibration_policy import ScoreDirection, calibration_frontier, threshold_summary
from setlister.pipeline.raw_distance import raw_song_scores
from setlister.pipeline.recognition_eval import rank_metrics, rank_of, song_scores
from setlister.pipeline.reference_windows import replace_reference_rows

FIXED_RAW = 1.0432654102842878
FIXED_COSINE = 0.7248935699462891
LEGACY_COSINE = 0.6362808346748352


def score_rows(
    original: list[Document],
    queries: dict[str, npt.NDArray[np.float32]],
    reference: npt.NDArray[np.float32],
    ids: list[str],
) -> list[Document]:
    assert set(queries) == {row["identity"] for row in original}
    output = copy.deepcopy(original)
    cosine_reference = normalized(reference)
    for row in output:
        for stale in ("raw_pilot", "legacy_cosine"):
            row.pop(stale, None)
        query = queries[row["identity"]]
        assert query.shape == (1, reference.shape[1])
        rankings = {
            "raw": raw_song_scores(query, reference, ids),
            "cosine": song_scores(normalized(query), cosine_reference, ids),
        }
        for direction, ranked in rankings.items():
            row[direction + "_ranking"] = [list(item) for item in ranked]
            row[direction + "_top5"] = [list(item) for item in ranked[:5]]
            song_id = row["resolved"]["song_id"]
            row[direction + "_expected_rank"] = rank_of(ranked, song_id) if song_id else None
    return output


def analyze(rows: list[Document]) -> Document:
    output = {}
    for view in ("strict", "metadata"):
        cases = copy.deepcopy(rows)
        if view == "strict":
            for row in cases:
                row["resolved"] = row["strict_resolved"]
        metrics = {}
        for name, direction, threshold in (
            ("raw", ScoreDirection.LOWER, FIXED_RAW),
            ("cosine", ScoreDirection.HIGHER, FIXED_COSINE),
        ):
            key = name + "_top5"
            data = observations(cases, key)
            known_ranks = [
                rank_of(row[name + "_ranking"], row["resolved"]["song_id"])
                for row in cases
                if row["resolved"]["kind"] == "known"
            ]
            metrics[name] = {
                "known_rank": rank_metrics(known_ranks).model_dump(mode="json"),
                "fixed_054_policy": threshold_summary(data, direction, threshold).model_dump(mode="json"),
                "refitted_calibration": calibration_frontier(data, direction).model_dump(mode="json"),
                "source_holdout": source_holdout(data, direction).model_dump(mode="json"),
            }
            if name == "cosine":
                metrics[name]["legacy_fixed_policy"] = threshold_summary(
                    data, direction, LEGACY_COSINE
                ).model_dump(mode="json")
        output[view] = metrics
    return output


def baseline(
    root: Path,
) -> tuple[list[Document], dict[str, npt.NDArray[np.float32]], npt.NDArray[np.float32], list[str], Document]:
    base = root / "inputs/baseline054"
    original = read(base / "calibration-results.json")["rows"]
    queries = {}
    for row in original:
        path = base / "parts/calibration" / (stem(row["identity"]) + ".npz")
        assert sha(path) == row["query_sha256"]
        with np.load(path, allow_pickle=False) as part:
            queries[row["identity"]] = part["raw"].copy()
    with np.load(base / "references.npz", allow_pickle=False) as part:
        raw, ids = part["raw"].copy(), part["ids"].tolist()
    reproduced = score_rows(original, queries, raw, ids)
    differences = {}
    for name in ("raw", "cosine"):
        error = 0.0
        for before, after in zip(original, reproduced, strict=True):
            old, new = before[name + "_ranking"], after[name + "_ranking"]
            assert [item[0] for item in old] == [item[0] for item in new], "baseline ranking changed"
            error = max(error, max(abs(a[1] - b[1]) for a, b in zip(old, new, strict=True)))
        assert error < (1e-10 if name == "raw" else 2e-6), "baseline score changed"
        differences[name] = error
    evidence = {
        "ranking_reproduced": True,
        "max_absolute_score_difference": differences,
        "query_count": len(queries),
        "reference_count": len(ids),
        "catalog_ids": len(set(ids)),
        "new_query_inferences": 0,
    }
    return reproduced, queries, raw, ids, evidence


def compare(root: Path) -> Document:
    from embed_056 import verify_part

    manifest = verify(root)
    bind_execution(root)
    plan = read(root / "source-plan.json")["sources"]
    parts = {}
    for item in plan:
        if item["status"] == "ready":
            path = root / "parts" / (item["song_id"] + ".npz")
            verify_part(root, item)
            parts[path.name] = {"npz": sha(path), "metadata": sha(path.with_suffix(".json"))}
    conditions = {
        "manifest_sha256": sha(root / "manifest.json"),
        "execution_lock_sha256": sha(root / "execution-lock.json"),
        "parts": parts,
        "evaluation_code_sha256": sha(Path(__file__)),
    }
    receipt_path = root / "comparison-receipt.json"
    if receipt_path.exists():
        receipt = read(receipt_path)
        assert receipt["conditions"] == conditions
        for name, digest in receipt["outputs"].items():
            assert sha(root / name) == digest, "comparison artifact changed"
        return {**receipt, "reused": True, "scoring_reexecuted": False}
    write_once(root / "analysis-lock.json", conditions)
    rows, queries, old_reference, ids, reproduction = baseline(root)
    assert len(rows) == 12 and old_reference.shape == (810, 1024) and len(set(ids)) == 405
    replacements = {}
    for item in plan:
        if item["status"] == "ready":
            with np.load(root / "parts" / (item["song_id"] + ".npz"), allow_pickle=False) as part:
                replacements[item["song_id"]] = part["raw"].copy()
    reference = replace_reference_rows(old_reference, ids, replacements)
    untouched = [i for i, identity in enumerate(ids) if identity not in replacements]
    assert reference[untouched].tobytes() == old_reference[untouched].tobytes()
    target = root / "references.npz"
    if target.exists():
        with np.load(target, allow_pickle=False) as part:
            assert np.array_equal(part["raw"], reference) and part["ids"].tolist() == ids
    else:
        np.savez_compressed(
            target,
            raw=reference,
            norms=np.linalg.norm(reference.astype(np.float64), axis=1),
            ids=np.asarray(ids),
        )
    changed = score_rows(rows, queries, reference, ids)
    case_changes = []
    for before, after in zip(rows, changed, strict=True):
        case_changes.append(
            {
                "identity": before["identity"],
                "resolved": before["resolved"],
                **{
                    name: {
                        "before_rank": before[name + "_expected_rank"],
                        "after_rank": after[name + "_expected_rank"],
                        "before_top1": before[name + "_top5"][0],
                        "after_top1": after[name + "_top5"][0],
                    }
                    for name in ("raw", "cosine")
                },
            }
        )
    result = {
        "role": "posthoc_exploratory_development",
        "synthetic": manifest["synthetic"],
        "exploratory_development": True,
        "independent_evaluation": False,
        "service_approved": False,
        "model_training": False,
        "new_human_labels": 0,
        "new_query_inferences": 0,
        "new_reference_vectors": len(replacements) * 2,
        "replaced_song_ids": list(replacements),
        "unchanged_songs": len(set(ids) - set(replacements)),
        "unchanged_rows": len(untouched),
        "reference_rows": len(ids),
        "catalog_ids": len(set(ids)),
        "baseline_reproduction": reproduction,
        "baseline": {"rows": rows, "metrics": analyze(rows)},
        "music": {"rows": changed, "metrics": analyze(changed)},
        "case_changes": case_changes,
        "held_sources": [item for item in plan if item["status"] != "ready"],
        "source_selection_is_posthoc": True,
        "selection_and_measurement_share_calibration_labels": True,
        "whole_segmentation_evaluated": False,
        "performer_count": 1,
        "unknown_accepts_are_confirmed_musical_errors": False,
    }
    write_once(root / "comparison.json", result)
    receipt = {
        "conditions": conditions,
        "outputs": {
            name: sha(root / name) for name in ("comparison.json", "references.npz", "analysis-lock.json")
        },
        "service_approved": False,
        "independent_evaluation": False,
    }
    write_once(receipt_path, receipt)
    return {**receipt, "reused": False, "scoring_reexecuted": True}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=DEFAULT_ROOT)
    parser.add_argument("--baseline-only", action="store_true")
    arguments = parser.parse_args()
    if arguments.baseline_only:
        verify(arguments.root)
        evidence = baseline(arguments.root)[-1]
        write_once(arguments.root / "baseline-reproduction.json", evidence)
        print(json.dumps(evidence))
    else:
        print(json.dumps(compare(arguments.root)))
