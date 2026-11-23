"""Fit only calibration, freeze its conditions, then score the blind test once."""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
from assist_037 import write_json
from diagnose_042 import read_json, sha
from embed_045 import query_items, stem, verify_part
from prepare_045 import DEFAULT_ROOT, verify_root
from pydantic import JsonValue
from review_036 import ReviewPacket
from spike_033 import normalized

from setlister.pipeline.blind_pilot import PilotRule, ResolvedKind, fit_raw_rule, resolve_identity
from setlister.pipeline.label_review import ReviewDocument, validate_review
from setlister.pipeline.raw_distance import raw_song_scores
from setlister.pipeline.recognition_eval import rank_metrics, rank_of, song_scores


def fingerprint(value: JsonValue) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def condition(root: Path) -> dict[str, JsonValue]:
    assert sha(root / "references.npz") == read_json(root / "reference-manifest.json")["reference_sha256"], (
        "reference index changed after extraction"
    )
    code = [
        Path(__file__).resolve(),
        Path("src/setlister/pipeline/blind_pilot.py").resolve(),
        Path("src/setlister/pipeline/raw_distance.py").resolve(),
        Path("src/setlister/pipeline/recognition_eval.py").resolve(),
        Path("scripts/spike_033.py").resolve(),
    ]
    queries = {}
    for item in query_items(root, "calibration"):
        path = root / "parts/calibration" / f"{stem(item['identity'])}.npz"
        verify_part(path, root)
        queries[path.name] = {"npz": sha(path), "metadata": sha(path.with_suffix(".json"))}
    return {
        "protocol_sha256": sha(root / "protocol.json"),
        "input_manifest_sha256": sha(root / "manifest.json"),
        "reference_sha256": sha(root / "references.npz"),
        "embedding_code_sha256": sha(root / "embedding-code.json"),
        "calibration_review_sha256": sha(root / "inputs/calibration.json"),
        "test_review_sha256": sha(root / "inputs/test.sealed.json"),
        "calibration_queries": queries,
        "code": {str(p): sha(p) for p in code},
    }


def validate_lock(root: Path) -> dict[str, JsonValue]:
    path = root / "configuration-lock.json"
    assert path.is_file(), "blind test requires a calibration configuration lock"
    receipt = read_json(root / "configuration-lock-receipt.json")
    assert receipt["lock_sha256"] == sha(path), "configuration lock changed"
    lock = read_json(path)
    assert lock["condition"] == condition(root), "locked scientific inputs/code changed"
    assert lock["calibration_results_sha256"] == sha(root / "calibration-results.json")
    assert lock["service_approved"] is False
    return lock


def rows_for(root: Path, split: str) -> list[dict[str, JsonValue]]:
    if split == "test":
        validate_lock(root)
    packet = ReviewPacket.model_validate_json((root / "inputs/packet.json").read_text(encoding="utf-8"))
    roles = {v.video_id: v.assigned_split for v in packet.payload.videos}
    path = root / "inputs" / ("calibration.json" if split == "calibration" else "test.sealed.json")
    document = ReviewDocument.model_validate_json(path.read_text(encoding="utf-8"))
    chapters = [c for c in packet.payload.chapters if roles[c.video_id] == split]
    validate_review(document, packet.packet_sha256, chapters, {s.song_id for s in packet.payload.catalog})
    with np.load(root / "references.npz", allow_pickle=False) as data:
        reference, ids = data["raw"].copy(), data["ids"].tolist()
    assert set(ids) == {s.song_id for s in packet.payload.catalog}
    cosine_reference = normalized(reference)
    rows = []
    for chapter in document.chapters:
        assert len(chapter.spans) == 1
        span = chapter.spans[0]
        identity = f"{chapter.video_id}:{chapter.chapter_index}"
        path = root / "parts" / split / f"{stem(identity)}.npz"
        verify_part(path, root)
        metadata = read_json(path.with_suffix(".json"))
        assert metadata["identity"] == identity
        with np.load(path, allow_pickle=False) as data:
            query = data["raw"].copy()
        assert len(query) == 1
        resolved = resolve_identity(span, packet.payload.catalog)
        raw_scores = raw_song_scores(query, reference, ids)
        cos_scores = song_scores(normalized(query), cosine_reference, ids)
        rows.append(
            {
                "identity": identity,
                "video_id": chapter.video_id,
                "chapter_index": chapter.chapter_index,
                "start": span.start,
                "end": span.end,
                "original_span": span.model_dump(mode="json"),
                "resolved": resolved.model_dump(mode="json"),
                "reviewer": document.reviewer,
                "reviewed_at": document.reviewed_at.isoformat(),
                "query_sha256": sha(path),
                "raw_ranking": raw_scores,
                "cosine_ranking": cos_scores,
                "raw_top5": raw_scores[:5],
                "cosine_top5": cos_scores[:5],
                "raw_expected_rank": rank_of(raw_scores, resolved.song_id) if resolved.song_id else None,
                "cosine_expected_rank": rank_of(cos_scores, resolved.song_id) if resolved.song_id else None,
            }
        )
    return rows


def summarize(
    rows: list[dict[str, JsonValue]], rule: PilotRule, secondary_threshold: float
) -> dict[str, JsonValue]:
    kinds = {kind.value: sum(r["resolved"]["kind"] == kind for r in rows) for kind in ResolvedKind}
    known = [r for r in rows if r["resolved"]["kind"] == ResolvedKind.KNOWN]
    identities = {
        (
            r["resolved"]["song_id"]
            if r["resolved"]["kind"] == "known"
            else (r["original_span"]["title"], r["original_span"]["artist"])
        )
        for r in rows
        if r["resolved"]["kind"] in ("known", "unknown")
    }
    metrics = {}
    for policy in ("raw_pilot", "legacy_cosine"):
        correct = wrong = known_rejected = unknown_accepts = non_singing_accepts = excluded_accepts = 0
        accepted = 0
        for row in rows:
            if policy == "raw_pilot":
                top = row["raw_top5"][0]
                accept = rule.threshold is not None and top[1] <= rule.threshold
            else:
                top = row["cosine_top5"][0]
                accept = top[1] >= secondary_threshold
            row[policy] = {"accepted": accept, "song_id": top[0] if accept else None}
            kind = row["resolved"]["kind"]
            if kind in ("unresolved", "ambiguous"):
                excluded_accepts += accept
                continue
            accepted += accept
            if kind == "known":
                correct += accept and top[0] == row["resolved"]["song_id"]
                wrong += accept and top[0] != row["resolved"]["song_id"]
                known_rejected += not accept
            elif kind == "unknown":
                unknown_accepts += accept
            else:
                non_singing_accepts += accept
        metrics[policy] = {
            "accepted_labeled": accepted,
            "correct_known": correct,
            "wrong_known": wrong,
            "known_rejected": known_rejected,
            "unknown_false_accepts": unknown_accepts,
            "non_singing_false_accepts": non_singing_accepts,
            "excluded_window_accepts": excluded_accepts,
            "observed_precision": correct / accepted if accepted else None,
            "known_correct_fill": correct / len(known) if known else None,
            "unknown_false_accept_rate": unknown_accepts / kinds["unknown"] if kinds["unknown"] else None,
            "non_singing_false_accept_rate": non_singing_accepts / kinds["non_singing"]
            if kinds["non_singing"]
            else None,
        }
    return {
        "windows": len(rows),
        "kinds": kinds,
        "distinct_declared_song_identities": len(identities),
        "raw_known_rank": rank_metrics([r["raw_expected_rank"] for r in known]).model_dump(mode="json"),
        "cosine_known_rank": rank_metrics([r["cosine_expected_rank"] for r in known]).model_dump(mode="json"),
        "policies": metrics,
        "service_approved": False,
        "whole_segmentation_evaluated": False,
    }


def calibrate(root: Path) -> None:
    verify_root(root)
    synthetic = read_json(root / "protocol.json").get("synthetic", False)
    if (root / "configuration-lock.json").exists():
        lock = validate_lock(root)
        print(json.dumps({"reused": True, "test_parsed": False, "raw_rule": lock["raw_rule"]}), flush=True)
        return
    scientific = condition(root)
    rows = rows_for(root, "calibration")
    positives = [r for r in rows if r["resolved"]["kind"] == "known"]
    negatives = [r for r in rows if r["resolved"]["kind"] in ("unknown", "non_singing")]
    rule = fit_raw_rule(
        [r["raw_top5"][0][1] for r in positives],
        [r["raw_top5"][0][1] for r in negatives],
        [r["raw_expected_rank"] == 1 for r in positives],
    )
    threshold = read_json(root / "protocol.json")["secondary_threshold"]
    summary = summarize(rows, rule, threshold)
    write_json(
        root / "calibration-results.json",
        {
            "split": "calibration",
            "synthetic": synthetic,
            "summary": summary,
            "rows": rows,
            "rule": rule.model_dump(mode="json"),
        },
    )
    lock = {
        "created_at": datetime.now(UTC).isoformat(),
        "condition": scientific,
        "protocol_sha256": scientific["protocol_sha256"],
        "reference_sha256": scientific["reference_sha256"],
        "embedding_code_sha256": scientific["embedding_code_sha256"],
        "raw_rule": rule.model_dump(mode="json"),
        "secondary_threshold": threshold,
        "test_labels_parsed_at_lock_creation": False,
        "calibration_results_sha256": sha(root / "calibration-results.json"),
        "service_approved": False,
    }
    write_json(root / "configuration-lock.json", lock)
    write_json(
        root / "configuration-lock-receipt.json",
        {"lock_sha256": sha(root / "configuration-lock.json"), "condition_sha256": fingerprint(scientific)},
    )
    shutil.copy2(__file__, root / "provenance/evaluate_045.py")
    validate_lock(root)
    print(
        json.dumps(
            {
                "split": "calibration",
                "synthetic": synthetic,
                "summary": summary,
                "raw_rule": rule.model_dump(mode="json"),
                "lock_sha256": sha(root / "configuration-lock.json"),
                "test_parsed": False,
            }
        ),
        flush=True,
    )


def evaluate_test(root: Path) -> None:
    verify_root(root)
    synthetic = read_json(root / "protocol.json").get("synthetic", False)
    lock = validate_lock(root)
    queries = {}
    for item in query_items(root, "test"):
        path = root / "parts/test" / f"{stem(item['identity'])}.npz"
        verify_part(path, root)
        queries[path.name] = {"npz": sha(path), "metadata": sha(path.with_suffix(".json"))}
    inputs = {
        "lock_sha256": sha(root / "configuration-lock.json"),
        "queries": queries,
        "test_review_sha256": sha(root / "inputs/test.sealed.json"),
    }
    result_path = root / "test-results.json"
    receipt_path = root / "test-evaluation-receipt.json"
    if receipt_path.exists():
        receipt = read_json(receipt_path)
        assert receipt["inputs"] == inputs, "consumed test inputs changed"
        assert receipt["result_sha256"] == sha(result_path), "test result changed"
        print(json.dumps({"reused": True, "scoring_reexecuted": False, "result_sha256": sha(result_path)}))
        return
    access_path = root / "test-access.json"
    if access_path.exists():
        assert read_json(access_path)["inputs"] == inputs, "test was accessed under different conditions"
    else:
        write_json(
            access_path,
            {
                "opened_at": datetime.now(UTC).isoformat(),
                "inputs": inputs,
                "lock_created_before_access": True,
            },
        )
    rows = rows_for(root, "test")
    rule = PilotRule.model_validate(lock["raw_rule"])
    summary = summarize(rows, rule, lock["secondary_threshold"])
    write_json(
        result_path,
        {
            "split": "test",
            "synthetic": synthetic,
            "summary": summary,
            "rows": rows,
            "configuration_lock_sha256": inputs["lock_sha256"],
            "independent_test_consumed": True,
            "eligible_for_reuse_as_independent_test": False,
        },
    )
    write_json(
        receipt_path,
        {
            "inputs": inputs,
            "result_sha256": sha(result_path),
            "evaluations": 1,
            "completed_at": datetime.now(UTC).isoformat(),
        },
    )
    print(
        json.dumps(
            {
                "split": "test",
                "synthetic": synthetic,
                "summary": summary,
                "result_sha256": sha(result_path),
                "evaluations": 1,
            }
        ),
        flush=True,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=DEFAULT_ROOT)
    parser.add_argument("--stage", choices=["calibrate", "test"], required=True)
    options = parser.parse_args()
    (calibrate if options.stage == "calibrate" else evaluate_test)(options.root)
