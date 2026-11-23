"""Freeze separate label contexts and unchanged raw inputs without parsing new test labels."""

from __future__ import annotations

import argparse
import json
import shutil
from datetime import UTC, datetime
from pathlib import Path

from assist_037 import write_json
from blind_044 import verify_packet
from diagnose_042 import read_json, sha
from embed_045 import bind_code
from prepare_045 import verify_root
from review_036 import ReviewPacket, payload_sha

from setlister.pipeline.label_review import ReviewDocument, validate_review

DEFAULT_ROOT = Path("E:/TrackSync/experiments/review-047")
SOURCE = Path("E:/TrackSync/experiments/review-046")
CALIBRATION = Path("E:/TrackSync/experiments/review-045")
SEAL = "b658e1f50d5ada65971a1145cb8069b3ebcb5b5a6f56ba19fc38e6a0ebe53223"
PACKET = "086eac64cae48758619ace9994cd835988391e9d13ef8c680a9a89d1d93e3325"
OLD_LOCK = "72708433a0f1424ae08ad081a99b549f063bb07940a1d3d8f79cebbed49142fd"


def prepare(root: Path) -> None:
    if (root / "manifest.json").exists():
        verify_root(root)
        print(json.dumps({"reused": True, "test_parsed": False}), flush=True)
        return
    packet = verify_packet(SOURCE)
    assert packet.packet_sha256 == PACKET and len(packet.payload.chapters) == 5
    assert all(v.assigned_split == "test" for v in packet.payload.videos)
    sealed = SOURCE / "sealed" / SEAL
    seal_manifest = read_json(sealed / "manifest.json")
    split_manifest = read_json(sealed / "splits/manifest.json")
    assert seal_manifest["review_sha256"] == split_manifest["source_review_sha256"] == SEAL
    assert seal_manifest["packet_sha256"] == PACKET and not seal_manifest["synthetic"]
    assert seal_manifest["protocol_sha256"] == sha(SOURCE / "protocol.json")
    test = sealed / "splits/test-review.json"
    assert sha(test) == split_manifest["files"]["test"]["file_sha256"]
    assert sha(CALIBRATION / "configuration-lock.json") == OLD_LOCK
    prior = read_json(CALIBRATION / "configuration-lock.json")
    prior_manifest = read_json(CALIBRATION / "manifest.json")
    prior_protocol = read_json(CALIBRATION / "protocol.json")
    assert sha(CALIBRATION / "manifest.json") == prior["condition"]["input_manifest_sha256"]
    assert sha(CALIBRATION / "calibration-results.json") == prior["calibration_results_sha256"]
    assert sha(CALIBRATION / "protocol.json") == prior["condition"]["protocol_sha256"]
    assert sha(CALIBRATION / "model-plan.json") == prior_protocol["model_plan_sha256"]
    assert sha(CALIBRATION / "references.npz") == prior["reference_sha256"]
    assert sha(CALIBRATION / "embedding-code.json") == prior["embedding_code_sha256"]
    assert sha(CALIBRATION / "inputs/packet.json") == prior_manifest["files"]["inputs/packet.json"]
    assert sha(CALIBRATION / "inputs/calibration.json") == prior["condition"]["calibration_review_sha256"]
    original = ReviewPacket.model_validate_json(
        (CALIBRATION / "inputs/packet.json").read_text(encoding="utf-8")
    )
    assert original.packet_sha256 == payload_sha(original.payload)
    assert original.payload.catalog == packet.payload.catalog and len(packet.payload.catalog) == 405
    roles = {v.video_id: v.assigned_split for v in original.payload.videos}
    chapters = [c for c in original.payload.chapters if roles[c.video_id] == "calibration"]
    labels = ReviewDocument.model_validate_json(
        (CALIBRATION / "inputs/calibration.json").read_text(encoding="utf-8")
    )
    validate_review(labels, original.packet_sha256, chapters, {s.song_id for s in original.payload.catalog})
    assert len(chapters) == 6 and not {c.video_id for c in chapters} & {
        v.video_id for v in packet.payload.videos
    }
    root.mkdir(parents=True, exist_ok=True)
    (root / "inputs").mkdir(exist_ok=True)
    (root / "provenance").mkdir(exist_ok=True)
    for old, new in [
        (SOURCE / "review-data.json", "inputs/packet.json"),
        (test, "inputs/test.sealed.json"),
        (sealed / "manifest.json", "inputs/seal-manifest.json"),
        (sealed / "splits/manifest.json", "inputs/split-manifest.json"),
        (CALIBRATION / "inputs/calibration.json", "inputs/calibration.json"),
        (CALIBRATION / "inputs/packet.json", "inputs/calibration-context-packet.json"),
    ]:
        shutil.copy2(old, root / new)
    for name in ("references.npz", "reference-manifest.json", "reference-plan.json", "model-plan.json"):
        shutil.copy2(CALIBRATION / name, root / name)
    code = [
        Path(__file__).resolve(),
        Path("scripts/evaluate_045.py").resolve(),
        Path("scripts/prepare_045.py").resolve(),
        Path("scripts/spike_033.py").resolve(),
        Path("src/setlister/pipeline/blind_pilot.py").resolve(),
        Path("src/setlister/pipeline/raw_distance.py").resolve(),
        Path("src/setlister/pipeline/label_review.py").resolve(),
        Path("src/setlister/pipeline/recognition_eval.py").resolve(),
    ]
    external = dict(prior_manifest["external"])
    for name, checksum in prior["condition"]["code"].items():
        assert sha(Path(name)) == checksum
        external[name] = checksum
    for name, checksum in read_json(CALIBRATION / "embedding-code.json").items():
        assert sha(Path(name)) == checksum
        external[name] = checksum
    for name in (
        "inputs/packet.json",
        "inputs/calibration.json",
        "references.npz",
        "protocol.json",
        "embedding-code.json",
        "calibration-results.json",
    ):
        external[str(CALIBRATION / name)] = sha(CALIBRATION / name)
    for name, checksums in prior["condition"]["calibration_queries"].items():
        path = CALIBRATION / "parts/calibration" / name
        assert sha(path) == checksums["npz"] and sha(path.with_suffix(".json")) == checksums["metadata"]
        external[str(path)] = checksums["npz"]
        external[str(path.with_suffix(".json"))] = checksums["metadata"]
    for path in code:
        if str(path) in external:
            assert sha(path) == external[str(path)]
        external[str(path)] = sha(path)
        shutil.copy2(path, root / "provenance" / path.name)
    protocol = {
        "created_at": datetime.now(UTC).isoformat(),
        "source_spec": "047",
        "synthetic": False,
        "packet_sha256": PACKET,
        "source_seal": SEAL,
        "reference_songs": 405,
        "reference_vectors": "unchanged_045_raw",
        "training": False,
        "calibration_role": "reused_already_scored_development",
        "calibration_windows": 6,
        "calibration_label_packet_sha256": original.packet_sha256,
        "test_windows": 5,
        "test_label_packet_sha256": PACKET,
        "primary_distance": prior_protocol["primary_distance"],
        "secondary_distance": prior_protocol["secondary_distance"],
        "secondary_threshold": prior["secondary_threshold"],
        "primary_rule": prior_protocol["primary_rule"],
        "unknown_scope": prior_protocol["unknown_scope"],
        "test_access_before_lock": "opaque_bytes_sha256_only",
        "raw_norms_preserved": True,
        "service_approved": False,
        "whole_segmentation_evaluated": False,
        "prior_calibration_failure": "overlap/reject_all",
        "test_evaluations_allowed": 1,
        "sampling_is_population_representative": False,
    }
    write_json(root / "protocol.json", protocol)
    bind_code(root)
    assert sha(root / "embedding-code.json") == prior["embedding_code_sha256"]
    source_files = [
        SOURCE / "review-data.json",
        SOURCE / "protocol.json",
        sealed / "review.json",
        sealed / "packet.json",
        sealed / "manifest.json",
        sealed / "splits/manifest.json",
        test,
    ]
    write_json(
        root / "manifest.json",
        {
            "files": {p.relative_to(root).as_posix(): sha(p) for p in sorted(root.rglob("*")) if p.is_file()},
            "external": external,
            "source_seal": {str(p): sha(p) for p in source_files},
        },
    )
    verify_root(root)
    print(
        json.dumps(
            {
                "packet_sha256": PACKET,
                "test_parsed": False,
                "calibration_windows": 6,
                "new_test_windows": 5,
                "reference_songs": 405,
                "protocol_sha256": sha(root / "protocol.json"),
            }
        ),
        flush=True,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=DEFAULT_ROOT)
    prepare(parser.parse_args().root)
