"""Freeze a verified human seal as calibration, retaining the original model and reference bytes."""

from __future__ import annotations

import argparse
import json
import shutil
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
from audit_049 import Document, read, sha, write_once
from blind_044_server import BlindStore
from embed_045 import bind_code
from prepare_045 import verify_root

from setlister.pipeline.label_review import ReviewDocument, validate_review

DEFAULT_ROOT = Path("E:/TrackSync/experiments/review-054")
SOURCE = Path("E:/TrackSync/experiments/review-052")
REFERENCE = Path("E:/TrackSync/experiments/review-047")
PACKET = "deea05e8310f4ff4ab663c3b86d1f1b2759545d74eff15d074097c7f2351fe6c"
SEAL = "97e12c6eaf29f4d4cdfd790d7a5a71a852b6947a50bae1921e4ab858df5e2d26"


def verify_input_lock(root: Path) -> None:
    verify_root(root)
    lock_path = root / "pre-inference-lock.json"
    assert sha(lock_path) == read(root / "pre-inference-lock-receipt.json")["lock_sha256"]
    lock = read(lock_path)
    assert lock["manifest_sha256"] == sha(root / "manifest.json")
    assert lock["protocol_sha256"] == sha(root / "protocol.json")
    assert lock["calibration_review_file_sha256"] == sha(root / "inputs/calibration.json")
    assert lock["service_approved"] is False and lock["role"] == "calibration"


def prepare(root: Path, source: Path = SOURCE, reference: Path = REFERENCE) -> Document:
    if (root / "manifest.json").exists():
        verify_input_lock(root)
        protocol = read(root / "protocol.json")
        assert protocol["source_root"] == str(source.resolve())
        assert protocol["reference_root"] == str(reference.resolve())
        return {"reused": True, "windows": protocol["windows"], "synthetic": protocol["synthetic"]}
    assert not root.exists(), "calibration root must be new or completely prepared"
    store = BlindStore(source)
    packet = store.packet
    assert store.state()["ready_to_seal"], "complete single-reviewer listening seal required"
    assert all(video.assigned_split == "calibration" for video in packet.payload.videos)
    document = store.export()
    digest = validate_review(document, packet.packet_sha256, packet.payload.chapters, store.catalog_ids)
    sealed = source / "sealed" / digest
    manifest = read(sealed / "manifest.json")
    assert manifest["review_sha256"] == digest and manifest["packet_sha256"] == packet.packet_sha256
    assert manifest["synthetic"] == packet.payload.synthetic and manifest["recognition_scored"] is False
    assert manifest["protocol_sha256"] == sha(source / "protocol.json")
    assert ReviewDocument.model_validate_json((sealed / "review.json").read_bytes()) == document
    assert json.loads((sealed / "packet.json").read_bytes()) == packet.model_dump(mode="json")
    assert all(len(chapter.spans) == 1 for chapter in document.chapters)
    if not packet.payload.synthetic:
        assert digest == SEAL and packet.packet_sha256 == PACKET
        assert len(packet.payload.chapters) == 12 and len(packet.payload.catalog) == 405
    reference_manifest = read(reference / "reference-manifest.json")
    assert sha(reference / "references.npz") == reference_manifest["reference_sha256"]
    with np.load(reference / "references.npz", allow_pickle=False) as data:
        assert data["raw"].dtype == np.float32 and data["raw"].shape[1] == 1024
        assert np.isfinite(data["raw"]).all()
        assert set(data["ids"].tolist()) == store.catalog_ids
        assert np.allclose(np.linalg.norm(data["raw"].astype(np.float64), axis=1), data["norms"])
        if not packet.payload.synthetic:
            assert data["raw"].shape == (810, 1024)
    model = read(reference / "model-plan.json")
    external = dict(model["official_files"])
    for name in ("checkpoint", "configuration"):
        assert sha(Path(model[name])) == model[name + "_sha256"]
        external[model[name]] = model[name + "_sha256"]
    code = [
        Path(__file__).resolve(),
        Path("scripts/evaluate_045.py").resolve(),
        Path("scripts/prepare_045.py").resolve(),
        Path("scripts/spike_033.py").resolve(),
        Path("src/setlister/pipeline/calibration_policy.py").resolve(),
        Path("src/setlister/pipeline/precision_validation.py").resolve(),
        Path("src/setlister/pipeline/blind_pilot.py").resolve(),
        Path("src/setlister/pipeline/raw_distance.py").resolve(),
        Path("src/setlister/pipeline/recognition_eval.py").resolve(),
        Path("src/setlister/pipeline/label_review.py").resolve(),
    ]
    for file in code:
        external[str(file)] = sha(file)
    for name in ("references.npz", "reference-manifest.json", "reference-plan.json", "model-plan.json"):
        external[str((reference / name).resolve())] = sha(reference / name)
    source_checksums = {str(file.resolve()): sha(file) for file in source.rglob("*") if file.is_file()}
    root.mkdir(parents=True)
    (root / "inputs").mkdir()
    (root / "provenance").mkdir()
    for file in code:
        shutil.copy2(file, root / "provenance" / file.name)
    for name in ("references.npz", "reference-manifest.json", "reference-plan.json", "model-plan.json"):
        shutil.copy2(reference / name, root / name)
    for old, new in (
        (source / "review-data.json", "packet.json"),
        (sealed / "review.json", "calibration.json"),
        (sealed / "manifest.json", "seal-manifest.json"),
        (sealed / "packet.json", "sealed-packet.json"),
        (source / "protocol.json", "source-protocol.json"),
        (source / "reviews.jsonl", "source-reviews.jsonl"),
    ):
        shutil.copy2(old, root / "inputs" / new)
    protocol = {
        "created_at": datetime.now(UTC).isoformat(),
        "source_root": str(source.resolve()),
        "reference_root": str(reference.resolve()),
        "packet_sha256": packet.packet_sha256,
        "source_seal": digest,
        "role": "calibration",
        "synthetic": packet.payload.synthetic,
        "windows": len(packet.payload.chapters),
        "reference_songs": len(packet.payload.catalog),
        "reference_vectors": reference_manifest["windows"],
        "training": False,
        "service_approved": False,
        "independent_evaluation": False,
        "labels_parsed_before_inference": True,
        "target_precision_goal": 0.95,
        "secondary_threshold": 0.6362808346748352,
        "baseline_raw_rule": "fit_raw_rule_gap_else_reject_all",
        "candidate_rule": "all_labeled_score_boundaries_target_then_correct_wrong_strictness",
        "unknown_scope": "human_declared_outside_without_exact_metadata_match",
        "new_test_consumed": False,
        "whole_segmentation_evaluated": False,
    }
    write_once(root / "protocol.json", protocol)
    bind_code(root)
    external.update(read(root / "embedding-code.json"))
    write_once(
        root / "manifest.json",
        {
            "files": {
                file.relative_to(root).as_posix(): sha(file) for file in root.rglob("*") if file.is_file()
            },
            "external": external,
            "source_seal": source_checksums,
        },
    )
    write_once(
        root / "pre-inference-lock.json",
        {
            "created_at": datetime.now(UTC).isoformat(),
            "manifest_sha256": sha(root / "manifest.json"),
            "protocol_sha256": sha(root / "protocol.json"),
            "calibration_review_file_sha256": sha(root / "inputs/calibration.json"),
            "source_seal": digest,
            "role": "calibration",
            "labels_already_parsed": True,
            "inference_executed_at_creation": False,
            "service_approved": False,
        },
    )
    write_once(
        root / "pre-inference-lock-receipt.json", {"lock_sha256": sha(root / "pre-inference-lock.json")}
    )
    verify_input_lock(root)
    return {"reused": False, "windows": len(packet.payload.chapters), "synthetic": packet.payload.synthetic}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=DEFAULT_ROOT)
    parser.add_argument("--source", type=Path, default=SOURCE)
    parser.add_argument("--reference-root", type=Path, default=REFERENCE)
    args = parser.parse_args()
    print(json.dumps(prepare(args.root, args.source, args.reference_root)))
