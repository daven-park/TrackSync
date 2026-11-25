"""Freeze human labels and the prespecified reference condition before fresh pilot inference."""

from __future__ import annotations

import json
import shutil
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
from audit_049 import Document, read, write_once
from derive_061 import provider_aliases
from evaluate_058 import strict_identity
from packet_068 import validate
from prepare_058 import sha
from review_068_server import BlindStore

from setlister.pipeline.calibration_identity import resolve_calibration_identity
from setlister.pipeline.label_review import ReviewDocument, validate_review

ROOT = Path("E:/TrackSync/experiments/review-069")
SOURCE = Path("E:/TrackSync/experiments/review-068-recovered")
PACKET = "d98be1658a50e0059eb97a9a9c3a7e00359f4c6b007ad6aa10afbb08b2b0d54f"
SEAL = "dbf6d145e35e1475e0a0569f4e6027b953781ea5e6a6d0fea161013dae7f6116"


def verified_seal(source: Path = SOURCE) -> tuple[ReviewDocument, str]:
    packet = validate(source)
    assert packet.packet_sha256 == PACKET and not packet.payload.synthetic
    store = BlindStore(source)
    assert store.state()["ready_to_seal"]
    document = store.export()
    digest = validate_review(document, PACKET, packet.payload.chapters, store.catalog_ids)
    assert digest == SEAL and len(document.chapters) == 8
    assert document.listened_independently and not document.predictions_seen
    assert all(len(chapter.spans) == 1 for chapter in document.chapters)
    assert all(
        r.request.listened_independently and not r.request.predictions_seen for r in store.latest.values()
    )
    sealed = source / "sealed" / digest
    manifest = read(sealed / "manifest.json")
    assert manifest["review_sha256"] == SEAL and manifest["packet_sha256"] == PACKET
    assert manifest["protocol_sha256"] == sha(source / "protocol.json")
    assert not manifest["synthetic"] and manifest["recognition_scored"] is False
    assert manifest["predictions_exposed_to_reviewer"] is False
    assert manifest["label_source"] == "human_reviewer_attestation"
    assert ReviewDocument.model_validate_json((sealed / "review.json").read_bytes()) == document
    assert read(sealed / "packet.json") == packet.model_dump(mode="json")
    assert datetime.fromisoformat(read(source / "protocol.json")["locked_at"]) < document.reviewed_at
    return document, digest


def verify(root: Path = ROOT) -> Document:
    manifest = read(root / "manifest.json")
    assert sha(root / "manifest.json") == read(root / "input-receipt.json")["manifest_sha256"]
    assert all(sha(root / name) == digest for name, digest in manifest["files"].items())
    assert all(sha(Path(name)) == digest for name, digest in manifest["external"].items())
    return read(root / "frame.json")


def prepare(root: Path = ROOT) -> Document:
    if (root / "manifest.json").exists():
        frame = verify(root)
        return {"reused": True, "windows": len(frame["windows"])}
    assert not root.exists()
    document, digest = verified_seal()
    packet = validate(SOURCE)
    condition = read(SOURCE / "condition.json")
    assert condition["threshold"] == 0.5815728306770325
    assert condition["reference_sha256"] == sha(SOURCE / "references.npz")
    with np.load(SOURCE / "references.npz", allow_pickle=False) as data:
        assert data["raw"].dtype == np.float32 and data["raw"].shape == (816, 1024)
        assert len(set(data["ids"].tolist())) == 408 and np.isfinite(data["raw"]).all()
        norms = np.linalg.norm(data["raw"].astype(np.float64), axis=1)
        assert np.array_equal(norms, data["norms"]) and (norms > 0).all()
    root.mkdir(parents=True)
    (root / "inputs").mkdir()
    (root / "provenance").mkdir()
    shutil.copytree(SOURCE, root / "inputs/source068")
    copies = {
        "inputs/sealed-review.json": SOURCE / "sealed" / digest / "review.json",
        "inputs/packet.json": SOURCE / "review-data.json",
        "inputs/provider-plan.json": SOURCE / "alias-provider-plan.json",
        "references.npz": SOURCE / "references.npz",
        "model-plan.json": SOURCE / "model-plan.json",
        "condition.json": SOURCE / "condition.json",
    }
    for name, source in copies.items():
        shutil.copy2(source, root / name)
    aliases = provider_aliases(
        packet.payload.catalog, json.loads((root / "inputs/provider-plan.json").read_bytes())
    )
    identities = []
    for chapter in document.chapters:
        span = chapter.spans[0]
        identities.append(
            {
                "identity": f"{chapter.video_id}:{chapter.chapter_index}",
                "original_span": span.model_dump(mode="json"),
                "strict": strict_identity(span),
                "derived": resolve_calibration_identity(span, packet.payload.catalog, aliases).model_dump(
                    mode="json"
                ),
            }
        )
    write_once(root / "identity-plan.json", {"rows": identities, "query_scores_read": False})
    frame = read(SOURCE / "frame.json")
    write_once(root / "frame.json", {**frame, "synthetic": False})
    write_once(
        root / "protocol.json",
        {
            "created_at": datetime.now(UTC).isoformat(),
            "role": "locked_fresh_source_pilot",
            "source_seal": SEAL,
            "packet_sha256": PACKET,
            "reference_songs": 408,
            "reference_rows": 816,
            "threshold": condition["threshold"],
            "probability_sampled_for_global_precision": False,
            "source_sampling_fractions": ["4/19", "4/33"],
            "independence_attested": False,
            "policy_locked_before_test": True,
            "model_training": False,
            "service_approved": False,
        },
    )
    assert verified_seal()[0] == document
    external = {str(p.resolve()): sha(p) for p in SOURCE.rglob("*") if p.is_file()}
    for name in (
        __file__,
        "scripts/packet_068.py",
        "scripts/review_068_server.py",
        "scripts/derive_061.py",
        "specs/069-sealed-fresh-pilot-evaluation/contract.md",
    ):
        path = Path(name)
        external[str(path.resolve())] = sha(path)
    write_once(
        root / "manifest.json",
        {
            "external": external,
            "files": {p.relative_to(root).as_posix(): sha(p) for p in root.rglob("*") if p.is_file()},
        },
    )
    write_once(root / "input-receipt.json", {"manifest_sha256": sha(root / "manifest.json")})
    write_once(root / "frame-lock.json", {"input_manifest_sha256": sha(root / "manifest.json")})
    verify(root)
    return {"reused": False, "windows": 8, "source_seal": SEAL, "new_inferences": 0}


if __name__ == "__main__":
    print(json.dumps(prepare()), flush=True)
