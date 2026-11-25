"""Explain sealed rejections while retaining raw labels, scores and the locked decision rule."""

from __future__ import annotations

import copy
import json
from pathlib import Path

import numpy as np
from audit_049 import Document, read, write_once
from derive_061 import provider_aliases
from embed_062 import key, score
from evaluate_054 import observations
from evaluate_058 import strict_identity
from prepare_058 import sha
from prepare_064 import ROOT, verify
from sample_062 import verify_replay

from setlister.catalog.models import CatalogEntry
from setlister.pipeline.calibration_identity import resolve_calibration_identity
from setlister.pipeline.calibration_policy import ScoreDirection, threshold_summary
from setlister.pipeline.label_review import ReviewDocument, ReviewSpan
from setlister.pipeline.precision_validation import (
    AcceptedCase,
    EvidenceRole,
    PrecisionEvidence,
    evaluate_precision,
)
from setlister.pipeline.recognition_eval import rank_of

THRESHOLD = 0.5815728306770325


def summarize(rows: list[Document], catalog_ids: list[str]) -> Document:
    data = observations(rows, "cosine_ranking")
    fixed = threshold_summary(data, ScoreDirection.HIGHER, THRESHOLD)
    accepted = tuple(
        AcceptedCase(**item.model_dump(exclude={"score"})) for item in data if item.score >= THRESHOLD
    )
    gate = evaluate_precision(
        PrecisionEvidence(
            cases=accepted,
            reference_song_ids=tuple(catalog_ids),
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
    known = [row for row in rows if row["resolved"]["kind"] == "known"]
    kinds = {
        name: sum(row["resolved"]["kind"] == name for row in rows)
        for name in ("known", "unknown", "non_singing", "unresolved", "ambiguous")
    }
    return {
        "kinds": kinds,
        "fixed_policy": fixed.model_dump(mode="json"),
        "known_rank_evaluable": bool(known),
        "known_rank_accuracy": sum(row["cosine_ranking"][0][0] == row["resolved"]["song_id"] for row in known)
        / len(known)
        if known
        else None,
        "outside_rejected": sum(
            row["resolved"]["kind"] == "unknown" and row["cosine_ranking"][0][1] < THRESHOLD for row in rows
        ),
        "non_singing_rejected": sum(
            row["resolved"]["kind"] == "non_singing" and row["cosine_ranking"][0][1] < THRESHOLD
            for row in rows
        ),
        "precision_gate": gate.model_dump(mode="json"),
    }


def diagnose(original: list[Document], catalog: list[CatalogEntry], plan: list[Document]) -> Document:
    aliases = provider_aliases(catalog, plan)
    rows = copy.deepcopy(original)
    strict_rows, connections, coverage = [], [], []
    for row in rows:
        span = ReviewSpan.model_validate(row["original_span"])
        row["strict_resolved"] = strict_identity(span)
        row["resolved"] = copy.deepcopy(row["strict_resolved"])
        if row["strict_resolved"]["kind"] == "unknown":
            derived = resolve_calibration_identity(span, catalog, aliases)
            row["resolved"] = derived.model_dump(mode="json")
            if derived.kind == "known":
                entry = next(item for item in catalog if item.song_id == derived.song_id)
                connections.append(
                    {
                        "identity": row["identity"],
                        "provider_namespace": "apple_itunes_track_id",
                        "track_id": entry.itunes_track_id,
                        "song_id": derived.song_id,
                        "evidence": derived.evidence,
                    }
                )
            elif derived.kind == "unknown":
                coverage.append(
                    {
                        "identity": row["identity"],
                        "human_title": span.title,
                        "human_artist": span.artist,
                        "status": "not_resolved_against_frozen_405_metadata",
                        "provider_identity_verified_for_new_reference": False,
                        "is_ground_truth_from_model": False,
                    }
                )
        row["cosine_expected_rank"] = (
            rank_of(row["cosine_ranking"], row["resolved"]["song_id"]) if row["resolved"]["song_id"] else None
        )
        strict_rows.append({**copy.deepcopy(row), "resolved": copy.deepcopy(row["strict_resolved"])})
    assert all(
        a["original_span"] == b["original_span"] and a["cosine_ranking"] == b["cosine_ranking"]
        for a, b in zip(rows, original, strict=True)
    )
    ids = [entry.song_id for entry in catalog]
    return {
        "role": "posthoc_development_diagnostic",
        "rows": rows,
        "strict": summarize(strict_rows, ids),
        "approved": summarize(rows, ids),
        "speech_kinds": {
            kind: sum(row["original_span"]["kind"] == kind for row in rows)
            for kind in ("singing", "talk", "bgm", "uncertain")
        },
        "by_selection": {
            reason: summarize([row for row in rows if row["selection_reason"] == reason], ids)
            for reason in sorted({row["selection_reason"] for row in rows})
        },
        "identity_connections": connections,
        "coverage_candidates": coverage,
        "original_spans_modified": False,
        "scores_or_ranking_modified": False,
        "threshold_refitted": False,
        "new_model_inferences": 0,
        "service_approved": False,
        "independent_evaluation": False,
    }


def compare(root: Path = ROOT) -> Document:
    verify(root)
    inputs = {
        "manifest_sha256": sha(root / "manifest.json"),
        "code": {
            str(path.resolve()): sha(path)
            for path in (
                Path(__file__),
                Path("scripts/derive_061.py"),
                Path("scripts/sample_062.py"),
                Path("src/setlister/pipeline/calibration_identity.py"),
                Path("src/setlister/pipeline/precision_validation.py"),
            )
        },
    }
    receipt_path = root / "analysis-receipt.json"
    if receipt_path.exists():
        receipt = read(receipt_path)
        assert receipt["inputs"] == inputs
        assert all(sha(root / name) == digest for name, digest in receipt["outputs"].items())
        return {**read(root / "diagnosis.json"), "reused": True}
    write_once(root / "analysis-lock.json", inputs)
    document = ReviewDocument.model_validate_json((root / "inputs/sealed-review.json").read_bytes())
    spans = {f"{chapter.video_id}:{chapter.chapter_index}": chapter.spans[0] for chapter in document.chapters}
    selected = read(root / "inputs/selection.json")["selected"]
    assert {row["item"]["identity"] for row in selected} == set(spans)
    catalog = [
        CatalogEntry.model_validate(row) for row in read(root / "inputs/packet.json")["payload"]["catalog"]
    ]
    plan = json.loads((root / "inputs/provider-plan.json").read_bytes())
    with np.load(root / "references.npz", allow_pickle=False) as data:
        reference, ids = data["raw"].copy(), data["ids"].tolist()
    assert reference.dtype == np.float32 and reference.shape == (810, 1024) and len(set(ids)) == 405
    rows, checks = [], []
    for value in selected:
        item = value["item"]
        part = root / "inputs/source063/private/queries" / (key(item["identity"]) + ".npz")
        with np.load(part, allow_pickle=False) as data:
            raw = data["raw"]
            assert raw.dtype == np.float32 and raw.shape == (1, 1024) and np.isfinite(raw).all()
            assert np.array_equal(np.linalg.norm(raw.astype(np.float64), axis=1), data["norms"])
            replay = score(raw, reference, ids, THRESHOLD)
        checks.append({"identity": item["identity"], **verify_replay(value, replay)})
        rows.append(
            {
                **copy.deepcopy(item),
                "original_span": spans[item["identity"]].model_dump(mode="json"),
                "cosine_ranking": copy.deepcopy(value["ranking"]),
                "selection_reason": value["selection_reason"],
                "query_sha256": sha(part),
            }
        )
    result = diagnose(rows, catalog, plan)
    result["numeric_replay"] = checks
    result["source_seal"] = read(root / "protocol.json")["source_seal"]
    write_once(root / "diagnosis.json", result)
    write_once(
        root / "coverage-candidates.json",
        {
            "candidates": result["coverage_candidates"],
            "requires_provider_verification": True,
            "automatic_catalog_expansion_performed": False,
        },
    )
    write_once(
        receipt_path,
        {
            "inputs": inputs,
            "outputs": {
                name: sha(root / name)
                for name in ("diagnosis.json", "coverage-candidates.json", "analysis-lock.json")
            },
        },
    )
    return {**result, "reused": False}


if __name__ == "__main__":
    result = compare()
    print(
        json.dumps(
            {
                key: value
                for key, value in result.items()
                if key
                in ("speech_kinds", "approved", "identity_connections", "coverage_candidates", "reused")
            }
        ),
        flush=True,
    )
