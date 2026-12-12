"""Freeze the verified human seal and the original policy without changing declared identities."""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
from audit_049 import Document, read, write_once
from blind_044_server import BlindStore
from embed_045 import bind_code
from prepare_057 import THRESHOLD, validate

from setlister.pipeline.label_review import ReviewDocument, validate_review

SOURCE = Path("E:/TrackSync/experiments/review-057")
DEFAULT_ROOT = Path("E:/TrackSync/experiments/review-058")
PACKET = "1bf1c5c123edce4044e92f5bf9c440ccb4629609d8adf2ebf4c25afb266a2bf6"
SEAL = "bc15d1f7078b9c9f3fdc4f4f35864f4bcca17901737f44d4a01b762a89e05f14"


def sha(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def verified_seal(source: Path) -> tuple[ReviewDocument, str]:
    packet = validate(source)
    store = BlindStore(source)
    assert store.state()["ready_to_seal"], "complete single-reviewer listening is required"
    document = store.export()
    digest = validate_review(document, packet.packet_sha256, packet.payload.chapters, store.catalog_ids)
    sealed = source / "sealed" / digest
    assert (sealed / "manifest.json").is_file(), "human must seal the packet first"
    manifest = read(sealed / "manifest.json")
    assert manifest["review_sha256"] == digest and manifest["packet_sha256"] == packet.packet_sha256
    assert manifest["protocol_sha256"] == sha(source / "protocol.json")
    assert manifest["synthetic"] == packet.payload.synthetic and manifest["recognition_scored"] is False
    assert ReviewDocument.model_validate_json((sealed / "review.json").read_bytes()) == document
    assert json.loads((sealed / "packet.json").read_bytes()) == packet.model_dump(mode="json")
    assert all(video.assigned_split == "test" for video in packet.payload.videos)
    assert all(len(chapter.spans) == 1 for chapter in document.chapters)
    assert all(
        record.request.listened_independently and not record.request.predictions_seen
        for record in store.latest.values()
    )
    if not packet.payload.synthetic:
        assert digest == SEAL and packet.packet_sha256 == PACKET and len(document.chapters) == 12
        assert document.reviewer == "buschanny" and len(packet.payload.catalog) == 405
        assert {video.video_id for video in packet.payload.videos} == {"t50EBm8giwk", "U4OU2POzsdA"}
    return document, digest


def verify(root: Path) -> Document:
    manifest = read(root / "manifest.json")
    assert sha(root / "manifest.json") == read(root / "input-receipt.json")["manifest_sha256"]
    for name, digest in manifest["files"].items():
        assert sha(root / name) == digest, "frozen input changed: " + name
    for name in ("external", "source_seal"):
        for path, digest in manifest[name].items():
            assert sha(Path(path)) == digest, "frozen original/code changed: " + path
    return manifest


def prepare(root: Path, source: Path = SOURCE) -> Document:
    if (root / "manifest.json").exists():
        manifest = verify(root)
        assert manifest["source_root"] == str(source.resolve())
        return {"reused": True, "source_seal": manifest["seal_sha256"]}
    assert not root.exists(), "a new evaluation requires a new root"
    document, digest = verified_seal(source)
    protocol = read(source / "protocol.json")
    assert protocol["threshold"] == THRESHOLD and protocol["policy_locked_before_new_labels_and_queries"]
    assert protocol["probability_sampled"] is False and protocol["independence_attested"] is False
    assert sha(source / "condition/references.npz") == protocol["reference_sha256"]
    with np.load(source / "condition/references.npz", allow_pickle=False) as data:
        assert data["raw"].dtype == np.float32 and data["raw"].shape == (810, 1024)
        assert np.isfinite(data["raw"]).all() and len(set(data["ids"].tolist())) == 405
    assert datetime.fromisoformat(protocol["prepared_at"]) < document.reviewed_at
    root.mkdir(parents=True)
    (root / "inputs").mkdir()
    (root / "provenance").mkdir()
    shutil.copytree(source, root / "inputs/source057")
    assert BlindStore(source).export() == document, "source review changed while snapshotting"
    assert all(
        sha(p) == sha(root / "inputs/source057" / p.relative_to(source))
        for p in source.rglob("*")
        if p.is_file()
    ), "source snapshot changed"
    shutil.copy2(source / "review-data.json", root / "inputs/packet.json")
    shutil.copy2(source / "sealed" / digest / "review.json", root / "inputs/test.sealed.json")
    for name in ("references.npz", "model-plan.json"):
        shutil.copy2(source / "condition" / name, root / name)
    write_once(
        root / "reference-manifest.json",
        {
            "reference_sha256": sha(root / "references.npz"),
            "songs": 405,
            "windows": 810,
            "condition": "056_fixed_six_Music_replacements",
        },
    )
    write_once(
        root / "protocol.json",
        {
            "created_at": datetime.now(UTC).isoformat(),
            "source_root": str(source.resolve()),
            "synthetic": protocol["synthetic"],
            "role": "locked_new_source_pilot",
            "source_seal": digest,
            "packet_sha256": document.packet_sha256,
            "windows": 12,
            "reference_songs": 405,
            "reference_vectors": 810,
            "threshold": THRESHOLD,
            "distance": "l2_cosine",
            "target_precision_goal": 0.95,
            "policy_locked_before_test": True,
            "source_policy_sha256": sha(source / "protocol.json"),
            "source_preparation_sha256": sha(source / "preparation-lock.json"),
            "identity_policy": "strict_human_declaration_without_outside_remapping",
            "probability_sampled": False,
            "independence_attested": False,
            "model_training": False,
            "service_approved": False,
            "independent_evaluation": False,
            "whole_segmentation_evaluated": False,
            "raw_acceptance_policy": None,
        },
    )
    bind_code(root)
    external = dict(read(source / "preparation-lock.json")["external"])
    external.update(read(root / "embedding-code.json"))
    for name in (
        "scripts/prepare_058.py",
        "scripts/spike_033.py",
        "src/setlister/pipeline/raw_distance.py",
        "src/setlister/pipeline/recognition_eval.py",
        "src/setlister/pipeline/label_review.py",
        "src/setlister/pipeline/precision_validation.py",
        "src/setlister/pipeline/calibration_policy.py",
    ):
        path = Path(name).resolve()
        external[str(path)] = sha(path)
        shutil.copy2(path, root / "provenance" / path.name)
    write_once(
        root / "manifest.json",
        {
            "source_root": str(source.resolve()),
            "seal_sha256": digest,
            "files": {p.relative_to(root).as_posix(): sha(p) for p in root.rglob("*") if p.is_file()},
            "external": external,
            "source_seal": {str(p.resolve()): sha(p) for p in source.rglob("*") if p.is_file()},
        },
    )
    write_once(root / "input-receipt.json", {"manifest_sha256": sha(root / "manifest.json")})
    verify(root)
    return {"reused": False, "source_seal": digest, "windows": 12, "new_inferences": 0}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=DEFAULT_ROOT)
    parser.add_argument("--source", type=Path, default=SOURCE)
    arguments = parser.parse_args()
    print(json.dumps(prepare(arguments.root, arguments.source)))
