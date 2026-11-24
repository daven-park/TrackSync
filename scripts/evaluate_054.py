"""Compare complete sealed calibration vectors; preserve strict and exact-provider interpretations."""

from __future__ import annotations

import argparse
import copy
import json
from pathlib import Path

import numpy as np
from audit_049 import Document, read, sha, write_once
from embed_045 import query_items, stem, verify_part
from evaluate_045 import rows_for, summarize
from prepare_054 import DEFAULT_ROOT
from review_036 import ReviewPacket
from run_054 import prepare_run_lock

from setlister.pipeline.blind_pilot import fit_raw_rule
from setlister.pipeline.calibration_policy import (
    CalibrationObservation,
    ScoreDirection,
    calibration_frontier,
    threshold_summary,
)
from setlister.pipeline.precision_validation import (
    AcceptedCase,
    CaseLabel,
    EvidenceRole,
    PrecisionEvidence,
    evaluate_precision,
)
from setlister.pipeline.recognition_eval import rank_of


def query_manifest(root: Path) -> Document:
    queries = {}
    synthetic = read(root / "protocol.json")["synthetic"]
    for item in query_items(root, "calibration"):
        path = root / "parts/calibration" / f"{stem(str(item['identity']))}.npz"
        verify_part(path, root)
        metadata = read(path.with_suffix(".json"))
        assert metadata["identity"] == item["identity"]
        with np.load(path, allow_pickle=False) as data:
            assert data["raw"].dtype == np.float32 and data["raw"].shape == (1, 1024)
        if not synthetic:
            assert metadata["raw_audio_retained"] is False and 19.5 <= metadata["decoded_duration"] <= 20.05
        queries[str(item["identity"])] = {
            "npz_sha256": sha(path),
            "metadata_sha256": sha(path.with_suffix(".json")),
        }
    assert not list((root / "temporary").rglob("*")), "temporary audio remains"
    return queries


def raw_rule(rows: list[Document]):
    known = [row for row in rows if row["resolved"]["kind"] == "known"]
    negative = [row for row in rows if row["resolved"]["kind"] in ("unknown", "non_singing")]
    return fit_raw_rule(
        [row["raw_top5"][0][1] for row in known],
        [row["raw_top5"][0][1] for row in negative],
        [row["raw_expected_rank"] == 1 for row in known],
    )


def observations(rows: list[Document], key: str) -> list[CalibrationObservation]:
    labels = {
        "known": CaseLabel.KNOWN,
        "unknown": CaseLabel.OUTSIDE,
        "non_singing": CaseLabel.NON_SINGING,
        "unresolved": CaseLabel.UNRESOLVED,
        "ambiguous": CaseLabel.UNRESOLVED,
    }
    return [
        CalibrationObservation(
            case_id=row["identity"],
            source_id=row["video_id"],
            predicted_song_id=row[key][0][0],
            expected_song_id=row["resolved"]["song_id"],
            label=labels[row["resolved"]["kind"]],
            score=float(row[key][0][1]),
        )
        for row in rows
    ]


def compare(root: Path) -> Document:
    assert (root / "run-control-lock.json").exists(), "locked extraction required"
    prepare_run_lock(root)
    protocol = read(root / "protocol.json")
    queries = query_manifest(root)
    assert len(queries) == protocol["windows"]
    conditions = {
        "pre_inference_lock_sha256": sha(root / "pre-inference-lock.json"),
        "run_control_lock_sha256": sha(root / "run-control-lock.json"),
        "identity_resolution_sha256": sha(root / "identity-resolution.json"),
        "queries": queries,
        "evaluation_code_sha256": sha(Path(__file__)),
    }
    path, receipt_path = root / "calibration-results.json", root / "calibration-comparison-receipt.json"
    if receipt_path.exists():
        receipt = read(receipt_path)
        assert receipt["conditions"] == conditions and receipt["result_sha256"] == sha(path)
        assert receipt["analysis_lock_sha256"] == sha(root / "analysis-lock.json")
        return {**receipt, "reused": True, "scoring_reexecuted": False}
    write_once(root / "analysis-lock.json", conditions)
    strict_rows = rows_for(root, "calibration")
    mappings = {row["identity"]: row for row in read(root / "identity-resolution.json")["rows"]}
    strict_rule = raw_rule(strict_rows)
    strict_summary = summarize(strict_rows, strict_rule, protocol["secondary_threshold"])
    rows = copy.deepcopy(strict_rows)
    for row in rows:
        mapping = mappings[row["identity"]]
        assert mapping["original_span"] == row["original_span"] and mapping["strict"] == row["resolved"]
        row["label_packet_sha256"] = protocol["packet_sha256"]
        row["strict_resolved"] = row["resolved"]
        row["resolved"] = mapping["metadata_resolved"]
        song_id = row["resolved"]["song_id"]
        for direction in ("raw", "cosine"):
            row[direction + "_expected_rank"] = (
                rank_of(row[direction + "_ranking"], song_id) if song_id else None
            )
    metadata_rule = raw_rule(rows)
    metadata_summary = summarize(rows, metadata_rule, protocol["secondary_threshold"])
    packet = ReviewPacket.model_validate_json((root / "inputs/packet.json").read_bytes())
    sources = tuple(video.video_id for video in packet.payload.videos)
    frontiers, gates, grouped = {}, {}, {}
    for name, direction, key in (
        ("raw", ScoreDirection.LOWER, "raw_top5"),
        ("cosine", ScoreDirection.HIGHER, "cosine_top5"),
    ):
        data = observations(rows, key)
        frontier = calibration_frontier(data, direction, protocol["target_precision_goal"])
        frontiers[name] = frontier.model_dump(mode="json")
        threshold = frontier.selected.threshold
        accepted = tuple(
            AcceptedCase(**row.model_dump(exclude={"score"}))
            for row in data
            if threshold is not None
            and (row.score <= threshold if direction == ScoreDirection.LOWER else row.score >= threshold)
        )
        evidence = PrecisionEvidence(
            cases=accepted,
            reference_song_ids=tuple(song.song_id for song in packet.payload.catalog),
            role=EvidenceRole.CALIBRATION,
            calibration_source_ids=sources,
            consumed=True,
            labels_blind_and_sealed=True,
            policy_locked_before_test=False,
            probability_sampled=False,
            independence_attested=False,
            fixed_sample_size=True,
            provenance_verified=True,
        )
        gates[name] = evaluate_precision(evidence, protocol["target_precision_goal"]).model_dump(mode="json")
        grouped[name] = {
            source: threshold_summary(
                [row for row in data if row.source_id == source], direction, threshold
            ).model_dump(mode="json")
            for source in sources
        }
    assert all(not gate["precision_gate_passed"] for gate in gates.values())
    result = {
        "role": "calibration",
        "synthetic": protocol["synthetic"],
        "windows": len(rows),
        "service_approved": False,
        "independent_evaluation": False,
        "training": False,
        "new_test_consumed": False,
        "strict_rule": strict_rule.model_dump(mode="json"),
        "metadata_rule": metadata_rule.model_dump(mode="json"),
        "strict_summary": strict_summary,
        "metadata_summary": metadata_summary,
        "strict_rows": strict_rows,
        "rows": rows,
        "frontiers": frontiers,
        "gates": gates,
        "per_source_selected_policy": grouped,
        "whole_segmentation_evaluated": False,
        "selection_and_measurement_share_calibration_labels": True,
        "unknown_accepts_are_confirmed_musical_errors": False,
    }
    write_once(path, result)
    receipt = {
        "conditions": conditions,
        "result_sha256": sha(path),
        "analysis_lock_sha256": sha(root / "analysis-lock.json"),
        "windows": len(rows),
        "service_approved": False,
    }
    write_once(receipt_path, receipt)
    return {**receipt, "reused": False, "scoring_reexecuted": True}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=DEFAULT_ROOT)
    print(json.dumps(compare(parser.parse_args().root)))
