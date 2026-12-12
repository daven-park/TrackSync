"""Audit stored calibration scores and frozen preview evidence without new inference or labels."""

from __future__ import annotations

import argparse
import json
import shutil
from pathlib import Path

import numpy as np
from audit_049 import Document, read, sha, write_once
from embed_045 import stem
from evaluate_054 import observations
from review_036 import ReviewPacket

from setlister.pipeline.calibration_audit import ConfidenceObservation, confidence_dominators, source_holdout
from setlister.pipeline.calibration_policy import ScoreDirection

DEFAULT_ROOT = Path("E:/TrackSync/experiments/review-055")
SOURCE = Path("E:/TrackSync/experiments/review-054")
REFERENCES = Path("E:/TrackSync/experiments/review-045")


def generate(root: Path, source: Path = SOURCE, reference_parts: Path = REFERENCES) -> Document:
    manifest_path = root / "manifest.json"
    if manifest_path.exists():
        manifest = read(manifest_path)
        assert manifest["source_root"] == str(source.resolve())
        assert manifest["reference_parts_root"] == str(reference_parts.resolve())
        for name, digest in manifest["inputs"].items():
            assert sha(Path(name)) == digest, "audit input changed"
        for name, digest in manifest["files"].items():
            assert sha(root / name) == digest, "audit frozen copy changed"
        receipt = read(root / "receipt.json")
        assert receipt["manifest_sha256"] == sha(manifest_path)
        assert receipt["result_sha256"] == sha(root / "audit.json"), "audit result changed"
        return {**receipt, "reused": True}
    assert not root.exists(), "audit root must be new or completely prepared"
    result = read(source / "calibration-results.json")
    receipt = read(source / "calibration-comparison-receipt.json")
    assert sha(source / "calibration-results.json") == receipt["result_sha256"]
    assert sha(source / "analysis-lock.json") == receipt["analysis_lock_sha256"]
    assert read(source / "analysis-lock.json") == receipt["conditions"]
    assert result["role"] == "calibration" and result["service_approved"] is False
    for identity, values in receipt["conditions"]["queries"].items():
        part = source / "parts/calibration" / (stem(identity) + ".npz")
        assert (
            sha(part) == values["npz_sha256"] and sha(part.with_suffix(".json")) == values["metadata_sha256"]
        )
    if not result["synthetic"]:
        assert result["windows"] == 12
        assert (
            read(source / "mlflow-input-manifest.json")["experiment/calibration-results.json"]
            == receipt["result_sha256"]
        )
    inputs = {str(path.resolve()): sha(path) for path in source.rglob("*") if path.is_file()}
    code = [
        Path(__file__),
        Path("src/setlister/pipeline/calibration_audit.py"),
        Path("src/setlister/pipeline/calibration_policy.py"),
    ]
    inputs.update({str(path.resolve()): sha(path) for path in code})
    packet = ReviewPacket.model_validate_json((source / "inputs/packet.json").read_bytes())
    catalog = {song.song_id: song for song in packet.payload.catalog}
    rows = result["rows"]
    assert len(catalog) >= 2 and all(len(row["cosine_top5"]) >= 2 for row in rows), "two candidates required"
    data = observations(rows, "cosine_top5")
    confidence = [
        ConfidenceObservation(
            **row.model_dump(),
            raw_distance=float(original["raw_top5"][0][1]),
            cosine_margin=float(original["cosine_top5"][0][1] - original["cosine_top5"][1][1]),
        )
        for row, original in zip(data, rows, strict=True)
    ]
    witnesses = confidence_dominators(confidence, list(catalog))
    correct = [row for row in rows if row["resolved"]["kind"] == "known" and row["cosine_expected_rank"] == 1]
    full_policy = result["frontiers"]["cosine"]["selected"]
    cross_source = {
        "raw": source_holdout(observations(rows, "raw_top5"), ScoreDirection.LOWER).model_dump(mode="json"),
        "cosine": source_holdout(data, ScoreDirection.HIGHER).model_dump(mode="json"),
    }
    previews, preview_files = [], []
    with np.load(source / "references.npz", allow_pickle=False) as index:
        vectors, ids = index["raw"], index["ids"]
        for song_id in sorted(
            {row["resolved"]["song_id"] for row in rows if row["resolved"]["kind"] == "known"}
        ):
            part = reference_parts / "parts/refs" / (stem(song_id) + ".npz")
            metadata_path = part.with_suffix(".json")
            metadata = read(metadata_path)
            assert metadata["npz_sha256"] == sha(part)
            with np.load(part, allow_pickle=False) as original:
                assert np.array_equal(original["raw"], vectors[ids == song_id]), (
                    "reference part does not match frozen index"
                )
                windows = original["windows"].tolist() if "windows" in original.files else None
            preview_files.extend([part, metadata_path])
            full = catalog[song_id].duration_seconds
            previews.append(
                {
                    "song_id": song_id,
                    "title": catalog[song_id].title,
                    "artist": catalog[song_id].artist,
                    "preview_duration_seconds": metadata["decoded_duration"],
                    "full_metadata_duration_seconds": full,
                    "duration_fraction": metadata["decoded_duration"] / full if full > 0 else None,
                    "windows": windows,
                    "preview_offset_known": False,
                    "audio_content_listened_by_agent": False,
                    "cause_confirmed": False,
                }
            )
    inputs.update({str(path.resolve()): sha(path) for path in preview_files})
    output = {
        "role": "calibration_reuse_group_diagnostic",
        "synthetic": result["synthetic"],
        "windows": len(rows),
        "source_result_sha256": receipt["result_sha256"],
        "independent_evaluation": False,
        "service_approved": False,
        "new_model_inferences": 0,
        "new_human_labels": 0,
        "new_reference_vectors": 0,
        "strict_known": result["strict_summary"]["kinds"]["known"],
        "metadata_known": result["metadata_summary"]["kinds"]["known"],
        "cross_source": cross_source,
        "confidence": {
            "witnesses": [w.model_dump(mode="json") for w in witnesses],
            "correct_top1": len(correct),
            "conditional_zero_error_monotone_fill_upper_bound": len(correct) - len(witnesses),
            "scope": "raw lower, cosine higher, cosine top1-top2 margin higher; "
            "conditional on declared calibration labels",
            "not_a_bound_for_arbitrary_models": True,
        },
        "known_rank_errors": [
            row["identity"]
            for row in rows
            if row["resolved"]["kind"] == "known" and row["cosine_expected_rank"] != 1
        ],
        "correct_top1_rejected": [
            row["identity"] for row in correct if row["cosine_top5"][0][1] < full_policy["threshold"]
        ]
        if full_policy["threshold"] is not None
        else [row["identity"] for row in correct],
        "reference_previews": previews,
        "original_human_labels_modified": False,
    }
    root.mkdir(parents=True)
    (root / "inputs").mkdir()
    (root / "provenance").mkdir()
    for name in (
        "calibration-results.json",
        "calibration-comparison-receipt.json",
        "protocol.json",
        "identity-resolution.json",
        "analysis-lock.json",
        "reference-plan.json",
        "reference-manifest.json",
    ):
        shutil.copy2(source / name, root / "inputs" / name)
    for path in code:
        shutil.copy2(path, root / "provenance" / path.name)
    for path in preview_files:
        folder = root / "inputs/reference-parts"
        folder.mkdir(exist_ok=True)
        shutil.copy2(path, folder / path.name)
    assert all(sha(Path(name)) == digest for name, digest in inputs.items()), "source changed during audit"
    write_once(
        manifest_path,
        {
            "source_root": str(source.resolve()),
            "reference_parts_root": str(reference_parts.resolve()),
            "inputs": inputs,
            "files": {
                path.relative_to(root).as_posix(): sha(path) for path in root.rglob("*") if path.is_file()
            },
        },
    )
    write_once(root / "audit.json", output)
    saved = {
        "manifest_sha256": sha(manifest_path),
        "result_sha256": sha(root / "audit.json"),
        "new_inferences": 0,
    }
    write_once(root / "receipt.json", saved)
    return {**saved, "reused": False}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=DEFAULT_ROOT)
    parser.add_argument("--source", type=Path, default=SOURCE)
    parser.add_argument("--reference-parts-root", type=Path, default=REFERENCES)
    args = parser.parse_args()
    print(json.dumps(generate(args.root, args.source, args.reference_parts_root)))
