"""Reuse calibration in its original context and consume the new sealed test only after locking."""

from __future__ import annotations

import argparse
import json
import shutil
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
from assist_037 import write_json
from diagnose_042 import read_json, sha
from embed_045 import query_items, stem, verify_part
from evaluate_045 import fingerprint, rows_for, summarize
from prepare_045 import verify_root
from prepare_047 import CALIBRATION, DEFAULT_ROOT
from pydantic import JsonValue
from review_036 import ReviewPacket
from spike_033 import normalized

from setlister.pipeline.blind_pilot import PilotRule, fit_raw_rule, resolve_identity
from setlister.pipeline.label_review import ReviewDocument, validate_review
from setlister.pipeline.raw_distance import raw_song_scores
from setlister.pipeline.recognition_eval import rank_of, song_scores


def condition(root: Path) -> dict[str, JsonValue]:
    return {
        "manifest_sha256": sha(root / "manifest.json"),
        "protocol_sha256": sha(root / "protocol.json"),
        "reference_sha256": sha(root / "references.npz"),
        "embedding_code_sha256": sha(root / "embedding-code.json"),
        "calibration_review_sha256": sha(root / "inputs/calibration.json"),
        "calibration_context_sha256": sha(root / "inputs/calibration-context-packet.json"),
        "test_review_sha256": sha(root / "inputs/test.sealed.json"),
        "evaluation_code_sha256": sha(Path(__file__)),
    }


def validate_lock(root: Path) -> dict[str, JsonValue]:
    path = root / "configuration-lock.json"
    assert path.is_file(), "new test requires a new calibration configuration lock"
    receipt = read_json(root / "configuration-lock-receipt.json")
    assert sha(path) == receipt["lock_sha256"], "lock changed"
    lock = read_json(path)
    assert lock["condition"] == condition(root), "locked scientific inputs/code changed"
    assert lock["calibration_results_sha256"] == sha(root / "calibration-results.json")
    assert lock["calibration_comparison_sha256"] == sha(root / "calibration-comparison.json")
    assert lock["service_approved"] is False
    return lock


def calibrate(root: Path) -> None:
    verify_root(root)
    if (root / "configuration-lock.json").exists():
        validate_lock(root)
        print(json.dumps({"reused": True, "test_parsed": False}), flush=True)
        return
    rows = rows_for(CALIBRATION, "calibration")
    positives = [r for r in rows if r["resolved"]["kind"] == "known"]
    negatives = [r for r in rows if r["resolved"]["kind"] in ("unknown", "non_singing")]
    rule = fit_raw_rule(
        [r["raw_top5"][0][1] for r in positives],
        [r["raw_top5"][0][1] for r in negatives],
        [r["raw_expected_rank"] == 1 for r in positives],
    )
    protocol = read_json(root / "protocol.json")
    summary = summarize(rows, rule, protocol["secondary_threshold"])
    historical = read_json(CALIBRATION / "calibration-results.json")
    assert summary == historical["summary"] and rule.model_dump(mode="json") == historical["rule"]
    canonical = json.loads(json.dumps(rows))
    assert len(canonical) == len(historical["rows"])
    maximum_error = 0.0
    for current, old in zip(canonical, historical["rows"], strict=True):
        assert current.keys() == old.keys()
        for key in current:
            if key in ("raw_ranking", "cosine_ranking", "raw_top5", "cosine_top5"):
                assert [v[0] for v in current[key]] == [v[0] for v in old[key]]
                left, right = np.asarray([v[1] for v in current[key]]), np.asarray([v[1] for v in old[key]])
                assert np.allclose(left, right, atol=1e-6, rtol=1e-7)
                maximum_error = max(maximum_error, float(np.abs(left - right).max()))
            else:
                assert current[key] == old[key]
    context = ReviewPacket.model_validate_json(
        (root / "inputs/calibration-context-packet.json").read_text(encoding="utf-8")
    )
    for row in rows:
        row["label_packet_sha256"] = context.packet_sha256
    write_json(
        root / "calibration-comparison.json",
        {
            "source_spec": "045",
            "already_seen_calibration": True,
            "labels_ids_ranks_summary_rule_unchanged": True,
            "max_distance_absolute_difference": maximum_error,
            "atol": 1e-6,
            "rtol": 1e-7,
            "new_test_parsed": False,
        },
    )
    write_json(
        root / "calibration-results.json",
        {
            "split": "calibration",
            "synthetic": protocol.get("synthetic", False),
            "role": "reused_already_scored_development",
            "summary": summary,
            "rows": rows,
            "rule": rule.model_dump(mode="json"),
        },
    )
    scientific = condition(root)
    lock = {
        "created_at": datetime.now(UTC).isoformat(),
        "condition": scientific,
        "protocol_sha256": scientific["protocol_sha256"],
        "reference_sha256": scientific["reference_sha256"],
        "embedding_code_sha256": scientific["embedding_code_sha256"],
        "raw_rule": rule.model_dump(mode="json"),
        "secondary_threshold": protocol["secondary_threshold"],
        "test_labels_parsed_at_lock_creation": False,
        "calibration_results_sha256": sha(root / "calibration-results.json"),
        "calibration_comparison_sha256": sha(root / "calibration-comparison.json"),
        "service_approved": False,
    }
    write_json(root / "configuration-lock.json", lock)
    write_json(
        root / "configuration-lock-receipt.json",
        {
            "lock_sha256": sha(root / "configuration-lock.json"),
            "condition_sha256": fingerprint(scientific),
        },
    )
    shutil.copy2(__file__, root / "provenance/evaluate_047.py")
    validate_lock(root)
    print(
        json.dumps(
            {
                "calibration_summary": summary,
                "rule": lock["raw_rule"],
                "lock_sha256": sha(root / "configuration-lock.json"),
                "test_parsed": False,
            }
        ),
        flush=True,
    )


def query_checksums(root: Path) -> dict[str, JsonValue]:
    queries = {}
    for item in query_items(root, "test"):
        path = root / "parts/test" / f"{stem(item['identity'])}.npz"
        verify_part(path, root)
        queries[path.name] = {"npz": sha(path), "metadata": sha(path.with_suffix(".json"))}
    return queries


def test_rows(root: Path) -> list[dict[str, JsonValue]]:
    validate_lock(root)
    packet = ReviewPacket.model_validate_json((root / "inputs/packet.json").read_text(encoding="utf-8"))
    document = ReviewDocument.model_validate_json(
        (root / "inputs/test.sealed.json").read_text(encoding="utf-8")
    )
    digest = validate_review(
        document, packet.packet_sha256, packet.payload.chapters, {s.song_id for s in packet.payload.catalog}
    )
    assert (
        digest == read_json(root / "inputs/split-manifest.json")["files"]["test"]["canonical_review_sha256"]
    )
    with np.load(root / "references.npz", allow_pickle=False) as data:
        references, ids = data["raw"].copy(), data["ids"].tolist()
    assert set(ids) == {s.song_id for s in packet.payload.catalog}
    cosine_references = normalized(references)
    chapters = {(c.video_id, c.chapter_index): c for c in packet.payload.chapters}
    rows = []
    for chapter in document.chapters:
        assert len(chapter.spans) == 1
        span = chapter.spans[0]
        expected = chapters[(chapter.video_id, chapter.chapter_index)]
        assert span.start == expected.start and span.end == expected.end
        identity = f"{chapter.video_id}:{chapter.chapter_index}"
        path = root / "parts/test" / f"{stem(identity)}.npz"
        verify_part(path, root)
        assert read_json(path.with_suffix(".json"))["identity"] == identity
        with np.load(path, allow_pickle=False) as data:
            query = data["raw"].copy()
        assert query.dtype == np.float32 and query.shape == (1, 1024)
        resolved = resolve_identity(span, packet.payload.catalog)
        raw = raw_song_scores(query, references, ids)
        cosine = song_scores(normalized(query), cosine_references, ids)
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
                "label_packet_sha256": document.packet_sha256,
                "query_sha256": sha(path),
                "raw_ranking": raw,
                "cosine_ranking": cosine,
                "raw_top5": raw[:5],
                "cosine_top5": cosine[:5],
                "raw_expected_rank": rank_of(raw, resolved.song_id) if resolved.song_id else None,
                "cosine_expected_rank": rank_of(cosine, resolved.song_id) if resolved.song_id else None,
            }
        )
    return rows


def evaluate_test(root: Path) -> None:
    verify_root(root)
    lock = validate_lock(root)
    inputs = {
        "lock_sha256": sha(root / "configuration-lock.json"),
        "queries": query_checksums(root),
        "test_review_sha256": sha(root / "inputs/test.sealed.json"),
    }
    receipt_path, result_path = root / "test-evaluation-receipt.json", root / "test-results.json"
    if receipt_path.exists():
        receipt = read_json(receipt_path)
        assert receipt["inputs"] == inputs and receipt["evaluations"] == 1
        assert receipt["result_sha256"] == sha(result_path)
        print(
            json.dumps({"reused": True, "scoring_reexecuted": False, "result_sha256": sha(result_path)}),
            flush=True,
        )
        return
    access = root / "test-access.json"
    if access.exists():
        assert read_json(access)["inputs"] == inputs, "test was opened under different conditions"
    else:
        write_json(
            access,
            {
                "opened_at": datetime.now(UTC).isoformat(),
                "inputs": inputs,
                "lock_created_before_access": True,
            },
        )
    rows = test_rows(root)
    summary = summarize(rows, PilotRule.model_validate(lock["raw_rule"]), lock["secondary_threshold"])
    write_json(
        result_path,
        {
            "split": "test",
            "synthetic": read_json(root / "protocol.json").get("synthetic", False),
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
        json.dumps({"test_summary": summary, "evaluations": 1, "result_sha256": sha(result_path)}), flush=True
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=DEFAULT_ROOT)
    parser.add_argument("--stage", choices=["calibrate", "test"], required=True)
    options = parser.parse_args()
    (calibrate if options.stage == "calibrate" else evaluate_test)(options.root)
