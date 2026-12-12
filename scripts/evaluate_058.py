"""Consume the sealed pilot using only its preregistered cosine rule and strict declarations."""

from __future__ import annotations

import argparse
import json
from collections.abc import Sequence
from pathlib import Path

import numpy as np
from audit_049 import Document, read, write_once
from embed_045 import query_items, stem, verify_part
from evaluate_054 import observations
from evaluate_056 import score_rows
from prepare_058 import DEFAULT_ROOT, sha, verify
from review_036 import ReviewPacket

from setlister.pipeline.calibration_policy import ScoreDirection, threshold_summary
from setlister.pipeline.label_review import ReviewDocument, ReviewKind, ReviewSpan, ReviewTarget
from setlister.pipeline.precision_validation import (
    AcceptedCase,
    EvidenceRole,
    PrecisionEvidence,
    evaluate_precision,
)
from setlister.pipeline.recognition_eval import rank_metrics

THRESHOLD = 0.6007872819900513


def strict_identity(span: ReviewSpan) -> Document:
    if span.kind == ReviewKind.UNCERTAIN or span.target == ReviewTarget.UNRESOLVED:
        kind = "unresolved"
    elif span.kind != ReviewKind.SINGING:
        kind = "non_singing"
    elif span.target == ReviewTarget.CATALOG_SONG:
        kind = "known"
    else:
        kind = "unknown"
    return {
        "kind": kind,
        "song_id": span.expected_song_id if kind == "known" else None,
        "source_target": span.target.value,
        "evidence": "strict_original_human_declaration",
    }


def summaries(
    rows: list[Document], catalog_ids: Sequence[str], prior_sources: Sequence[str] = ()
) -> Document:
    data = observations(rows, "cosine_top5")
    summary = threshold_summary(data, ScoreDirection.HIGHER, THRESHOLD)
    accepted = tuple(
        AcceptedCase(**row.model_dump(exclude={"score"})) for row in data if row.score >= THRESHOLD
    )
    gate = evaluate_precision(
        PrecisionEvidence(
            cases=accepted,
            reference_song_ids=tuple(catalog_ids),
            role=EvidenceRole.TEST,
            development_source_ids=tuple(prior_sources),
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
    kinds = {
        kind: sum(row["resolved"]["kind"] == kind for row in rows)
        for kind in ("known", "unknown", "non_singing", "unresolved")
    }
    singing = kinds["known"] + kinds["unknown"]
    return {
        "kinds": kinds,
        "fixed_policy": summary.model_dump(mode="json"),
        "declared_singing_total": singing,
        "all_declared_singing_correct_fill": summary.correct / singing if singing else None,
        "accepted_including_unresolved": summary.accepted_labeled + summary.excluded_accepted,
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
        "precision_gate": gate.model_dump(mode="json"),
        "service_approved": False,
        "threshold_refitted": False,
        "independent_evaluation": False,
    }


def compare(root: Path) -> Document:
    from run_058 import lock

    verify(root)
    lock(root)
    protocol = read(root / "protocol.json")
    assert protocol["threshold"] == THRESHOLD
    parts = {}
    for item in query_items(root, "test"):
        path = root / "parts/test" / (stem(str(item["identity"])) + ".npz")
        verify_part(path, root)
        metadata = read(path.with_suffix(".json"))
        assert metadata["identity"] == item["identity"] and metadata["raw_audio_retained"] is False
        assert 19.5 <= metadata["decoded_duration"] <= 20.05
        with np.load(path, allow_pickle=False) as data:
            assert data["raw"].dtype == np.float32 and data["raw"].shape == (1, 1024)
        parts[str(item["identity"])] = {"npz": sha(path), "metadata": sha(path.with_suffix(".json"))}
    assert len(parts) == 12 and not list((root / "temporary").rglob("*"))
    conditions = {
        "input_sha256": sha(root / "manifest.json"),
        "configuration_lock_sha256": sha(root / "configuration-lock.json"),
        "parts": parts,
        "evaluation_code_sha256": sha(Path(__file__)),
    }
    receipt_path = root / "evaluation-receipt.json"
    if receipt_path.exists():
        receipt = read(receipt_path)
        assert receipt["conditions"] == conditions
        for name, digest in receipt["outputs"].items():
            assert sha(root / name) == digest, "evaluation output changed"
        return {**receipt, "reused": True, "scoring_reexecuted": False}
    write_once(root / "analysis-lock.json", conditions)
    packet = ReviewPacket.model_validate_json((root / "inputs/packet.json").read_bytes())
    document = ReviewDocument.model_validate_json((root / "inputs/test.sealed.json").read_bytes())
    seeds, queries = [], {}
    for chapter in document.chapters:
        span = chapter.spans[0]
        identity = f"{chapter.video_id}:{chapter.chapter_index}"
        path = root / "parts/test" / (stem(identity) + ".npz")
        with np.load(path, allow_pickle=False) as data:
            queries[identity] = data["raw"].copy()
        resolved = strict_identity(span)
        seeds.append(
            {
                "identity": identity,
                "video_id": chapter.video_id,
                "chapter_index": chapter.chapter_index,
                "start": span.start,
                "end": span.end,
                "original_span": span.model_dump(mode="json"),
                "resolved": resolved,
                "strict_resolved": resolved,
                "query_sha256": sha(path),
            }
        )
    with np.load(root / "references.npz", allow_pickle=False) as data:
        raw, ids = data["raw"].copy(), data["ids"].tolist()
    assert set(ids) == {song.song_id for song in packet.payload.catalog} and raw.shape == (810, 1024)
    rows = score_rows(seeds, queries, raw, ids)
    for row in rows:
        row["accepted"] = row["cosine_top5"][0][1] >= THRESHOLD
        row["predicted_song_id"] = row["cosine_top5"][0][0]
        row["correct_known"] = (
            row["accepted"]
            and row["resolved"]["kind"] == "known"
            and row["predicted_song_id"] == row["resolved"]["song_id"]
        )
    prior = read(root / "inputs/source057/preparation-lock.json")["excluded_video_ids"]
    result = {
        "role": "locked_new_source_pilot",
        "synthetic": protocol["synthetic"],
        "windows": len(rows),
        "summary": summaries(rows, sorted(set(ids)), prior),
        "rows": rows,
        "reference_sha256": sha(root / "references.npz"),
        "source_seal": protocol["source_seal"],
        "threshold": THRESHOLD,
        "threshold_refitted": False,
        "labels_changed": False,
        "new_test_consumed": True,
        "test_already_consumed_before_run": False,
        "model_training": False,
        "new_reference_inferences": 0,
        "service_approved": False,
        "independent_evaluation": False,
        "whole_segmentation_evaluated": False,
        "outside_accepts_are_confirmed_musical_errors": False,
    }
    write_once(root / "pilot-results.json", result)
    write_once(
        root / "consumed-test.json",
        {
            "packet_sha256": packet.packet_sha256,
            "source_seal": protocol["source_seal"],
            "result_sha256": sha(root / "pilot-results.json"),
            "used_as": "locked_new_source_pilot",
            "do_not_reuse_as_new_test": True,
        },
    )
    receipt = {
        "conditions": conditions,
        "outputs": {
            name: sha(root / name)
            for name in ("pilot-results.json", "analysis-lock.json", "consumed-test.json")
        },
        "service_approved": False,
    }
    write_once(receipt_path, receipt)
    return {**receipt, "reused": False, "scoring_reexecuted": True}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=DEFAULT_ROOT)
    print(json.dumps(compare(parser.parse_args().root)))
