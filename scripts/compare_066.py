"""Compare the fixed expansion only after every planned source has succeeded."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import numpy.typing as npt
from audit_049 import Document, read, write_once
from embed_062 import key, score
from embed_066 import verify_part
from prepare_058 import sha
from prepare_066 import ROOT, verify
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


def source_status(root: Path, plan: list[Document]) -> list[Document]:
    errors = {read(path)["song_id"]: read(path) for path in (root / "errors").glob("*.json")}
    result = []
    for item in plan:
        identity = item["song_id"]
        path = root / "parts" / (identity + ".npz")
        if path.exists():
            verify_part(root, item)
            result.append({"song_id": identity, "status": "success", "npz_sha256": sha(path)})
        elif identity in errors:
            result.append({"song_id": identity, "status": "failed", "error": errors[identity]})
        else:
            result.append({"song_id": identity, "status": "pending"})
    return result


def combine_arrays(
    base: npt.NDArray[np.float32],
    ids: list[str],
    norms: npt.NDArray[np.float64],
    additions: list[tuple[npt.NDArray[np.float32], str]],
) -> tuple[npt.NDArray[np.float32], list[str], npt.NDArray[np.float64]]:
    assert base.dtype == np.float32 and np.isfinite(base).all()
    assert np.array_equal(np.linalg.norm(base.astype(np.float64), axis=1), norms) and (norms > 0).all()
    assert len(ids) == len(base) and not set(ids) & {identity for _, identity in additions}
    vectors, result_ids = [base.copy()], list(ids)
    for raw, identity in additions:
        assert raw.dtype == np.float32 and raw.shape == (2, base.shape[1]) and np.isfinite(raw).all()
        vectors.append(raw.copy())
        result_ids.extend([identity] * 2)
    combined = np.concatenate(vectors)
    combined_norms = np.linalg.norm(combined.astype(np.float64), axis=1)
    assert np.array_equal(combined[: len(base)], base) and np.array_equal(combined_norms[: len(base)], norms)
    assert (combined_norms > 0).all()
    return combined, result_ids, combined_norms


def compare(root: Path = ROOT) -> Document:
    verify(root)
    sources = read(root / "source-plan.json")["sources"]
    statuses = source_status(root, sources)
    assert all(row["status"] != "pending" for row in statuses), "all planned sources must be terminal"
    conditions = {
        "manifest_sha256": sha(root / "manifest.json"),
        "execution_sha256": sha(root / "execution-lock.json"),
        "source_statuses": statuses,
        "code_sha256": sha(Path(__file__)),
    }
    receipt_path = root / "comparison-receipt.json"
    if receipt_path.exists():
        receipt = read(receipt_path)
        assert receipt["conditions"] == conditions
        assert all(sha(root / name) == digest for name, digest in receipt["outputs"].items())
        return {**read(root / "comparison.json"), "reused": True}
    write_once(root / "comparison-lock.json", conditions)
    result = {
        "role": "posthoc_development_reference_expansion",
        "source_statuses": statuses,
        "new_reference_vectors": 2 * sum(row["status"] == "success" for row in statuses),
        "new_query_inferences": 0,
        "original_human_labels_modified": False,
        "threshold_refitted": False,
        "service_approved": False,
        "independent_evaluation": False,
    }
    if any(row["status"] != "success" for row in statuses):
        assert not (root / "references.npz").exists()
        result.update(
            {
                "status": "source_access_incomplete",
                "comparison_executed": False,
                "planned_reference_songs": 408,
                "planned_reference_rows": 816,
                "reference_index_complete": False,
                "rank_metrics": None,
                "fixed_policy": None,
            }
        )
    else:
        with np.load(root / "base-references.npz", allow_pickle=False) as data:
            base, ids, norms = data["raw"].copy(), data["ids"].tolist(), data["norms"].copy()
        additions = []
        for source in sources:
            with np.load(root / "parts" / (source["song_id"] + ".npz"), allow_pickle=False) as data:
                additions.append((data["raw"].copy(), source["song_id"]))
        combined, expanded_ids, combined_norms = combine_arrays(base, ids, norms, additions)
        assert combined.shape == (816, 1024) and len(set(expanded_ids)) == 408
        np.savez_compressed(
            root / "references.npz", raw=combined, ids=np.asarray(expanded_ids), norms=combined_norms
        )
        gold = read(root / "inputs/diagnosis064.json")
        mappings = {source["source_human_candidate"]["identity"]: source["song_id"] for source in sources}
        threshold = read(root / "condition.json")["threshold"]
        rows, cases, ranks, replay_checks = [], [], [], []
        for original in gold["rows"]:
            part = root / "inputs/queries" / (key(original["identity"]) + ".npz")
            with np.load(part, allow_pickle=False) as data:
                query = data["raw"]
                baseline = score(query, base, ids, threshold)
                expanded = score(query, combined, expanded_ids, threshold)
            stored = {
                "predicted_song_id": original["cosine_ranking"][0][0],
                "accepted": original["cosine_ranking"][0][1] >= threshold,
                "score": original["cosine_ranking"][0][1],
                "ranking": original["cosine_ranking"],
                "threshold": threshold,
            }
            replay_checks.append({"identity": original["identity"], **verify_replay(stored, baseline)})
            expected = mappings.get(original["identity"])
            kind = original["original_span"]["kind"]
            label = (
                CaseLabel.KNOWN
                if expected
                else CaseLabel.NON_SINGING
                if kind != "singing"
                else CaseLabel.OUTSIDE
            )
            case = CalibrationObservation(
                case_id=original["identity"],
                source_id=original["video_id"],
                predicted_song_id=expanded["predicted_song_id"],
                label=label,
                expected_song_id=expected,
                score=expanded["score"],
            )
            cases.append(case)
            rank = rank_of(expanded["ranking"], expected) if expected else None
            if expected:
                ranks.append(rank)
            rows.append(
                {
                    "identity": original["identity"],
                    "original_span": original["original_span"],
                    "original_strict_identity": original["strict_resolved"],
                    "expanded_expected_song_id": expected,
                    "membership_basis": "065 frozen official provider mapping; catalog universe changed",
                    "baseline405": baseline,
                    "expanded408": expanded,
                    "expanded_expected_rank": rank,
                }
            )
        fixed = threshold_summary(cases, ScoreDirection.HIGHER, threshold)
        accepted = tuple(
            AcceptedCase(**item.model_dump(exclude={"score"})) for item in cases if item.score >= threshold
        )
        gate = evaluate_precision(
            PrecisionEvidence(
                cases=accepted,
                reference_song_ids=tuple(sorted(set(expanded_ids))),
                role=EvidenceRole.DEVELOPMENT,
                consumed=True,
                labels_blind_and_sealed=True,
                policy_locked_before_test=True,
                probability_sampled=False,
                independence_attested=False,
                fixed_sample_size=True,
                provenance_verified=True,
            ),
            0.95,
        )
        result.update(
            {
                "status": "complete_development_comparison",
                "comparison_executed": True,
                "reference_index_complete": True,
                "reference_songs": 408,
                "reference_rows": 816,
                "base810_raw_and_norm_unchanged": True,
                "reference_sha256": sha(root / "references.npz"),
                "rows": rows,
                "baseline405_original": gold["approved"],
                "catalog_coverage": {
                    "labeled_singing": 3,
                    "baseline405_represented": 0,
                    "expanded408_represented": 3,
                },
                "rank_metrics": rank_metrics(ranks).model_dump(mode="json"),
                "fixed_policy": fixed.model_dump(mode="json"),
                "precision_gate": gate.model_dump(mode="json"),
                "baseline_replay_checks": replay_checks,
            }
        )
    write_once(root / "comparison.json", result)
    names = ["comparison.json", "comparison-lock.json"] + (
        ["references.npz"] if result["comparison_executed"] else []
    )
    write_once(
        receipt_path, {"conditions": conditions, "outputs": {name: sha(root / name) for name in names}}
    )
    return {**result, "reused": False}


if __name__ == "__main__":
    r = compare()
    print(
        json.dumps({key: value for key, value in r.items() if key not in ("rows", "baseline_replay_checks")}),
        flush=True,
    )
