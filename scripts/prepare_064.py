"""Freeze sealed diagnostic labels separately from the original unreviewed collection."""

from __future__ import annotations

import json
import shutil
from datetime import UTC, datetime
from pathlib import Path

from audit_049 import Document, read, write_once
from prepare_058 import sha
from prepare_063 import validate
from review_062_server import BlindStore

from setlister.pipeline.label_review import ReviewDocument, validate_review

ROOT = Path("E:/TrackSync/experiments/review-064")
SOURCE = Path("E:/TrackSync/experiments/review-063")
SCORES = Path("E:/TrackSync/experiments/review-062")
PACKET = "530285a3146dbada85c86f79d87143a91ca32c8f8275effea1dfc640149fdfa5"
SEAL = "e1bb592c4f15e45c52e3a64bfd34ea61d082799cbab0776c5974127f305e4976"


def verified_seal(source: Path = SOURCE) -> tuple[ReviewDocument, str]:
    packet = validate(source)
    assert not packet.payload.synthetic and packet.packet_sha256 == PACKET
    store = BlindStore(source)
    assert store.state()["ready_to_seal"]
    document = store.export()
    digest = validate_review(document, packet.packet_sha256, packet.payload.chapters, store.catalog_ids)
    assert digest == SEAL and len(document.chapters) == 8
    assert document.listened_independently and not document.predictions_seen
    assert all(len(chapter.spans) == 1 for chapter in document.chapters)
    assert all(
        record.request.listened_independently and not record.request.predictions_seen
        for record in store.latest.values()
    )
    sealed = source / "sealed" / digest
    manifest = read(sealed / "manifest.json")
    assert manifest["review_sha256"] == digest and manifest["packet_sha256"] == PACKET
    assert manifest["protocol_sha256"] == sha(source / "protocol.json")
    assert not manifest["synthetic"] and manifest["recognition_scored"] is True
    assert manifest["predictions_exposed_to_reviewer"] is False
    assert manifest["label_source"] == "human_reviewer_attestation"
    assert ReviewDocument.model_validate_json((sealed / "review.json").read_bytes()) == document
    assert json.loads((sealed / "packet.json").read_bytes()) == packet.model_dump(mode="json")
    assert datetime.fromisoformat(read(source / "protocol.json")["prepared_at"]) < document.reviewed_at
    return document, digest


def verify(root: Path = ROOT) -> Document:
    receipt = read(root / "input-receipt.json")
    assert sha(root / "manifest.json") == receipt["manifest_sha256"]
    manifest = read(root / "manifest.json")
    assert all(sha(root / name) == digest for name, digest in manifest["files"].items())
    assert all(sha(Path(name)) == digest for name, digest in manifest["external"].items())
    return manifest


def prepare(root: Path = ROOT) -> Document:
    if (root / "manifest.json").exists():
        verify(root)
        return {"reused": True, "windows": 8}
    assert not root.exists()
    document, digest = verified_seal()
    condition = read(SOURCE / "condition.json")
    assert condition["threshold"] == 0.5815728306770325
    scores = read(SCORES / "inference-receipt.json")
    assert all(sha(SCORES / name) == value for name, value in scores["results"].items())
    assert sha(SOURCE / "references.npz") == condition["reference_sha256"]
    root.mkdir(parents=True)
    (root / "inputs").mkdir()
    shutil.copytree(SOURCE, root / "inputs/source063")
    shutil.copytree(SCORES / "private/results", root / "inputs/frame062-results")
    copies = {
        "inputs/sealed-review.json": SOURCE / "sealed" / digest / "review.json",
        "inputs/packet.json": SOURCE / "review-data.json",
        "inputs/selection.json": SOURCE / "private/selection.json",
        "inputs/provider-plan.json": SOURCE / "inputs/provider-plan.json",
        "references.npz": SOURCE / "references.npz",
        "model-plan.json": SOURCE / "model-plan.json",
        "condition.json": SOURCE / "condition.json",
    }
    for name, path in copies.items():
        shutil.copy2(path, root / name)
    assert verified_seal()[0] == document
    external = {str(path.resolve()): sha(path) for path in SOURCE.rglob("*") if path.is_file()}
    external.update({str((SCORES / name).resolve()): value for name, value in scores["results"].items()})
    for name in (
        "scripts/prepare_064.py",
        "scripts/prepare_063.py",
        "scripts/review_062_server.py",
        "specs/064-sealed-rejection-diagnostics/contract.md",
    ):
        path = Path(name).resolve()
        external[str(path)] = sha(path)
    write_once(
        root / "protocol.json",
        {
            "created_at": datetime.now(UTC).isoformat(),
            "role": "posthoc_development_diagnostic",
            "source_seal": digest,
            "packet_sha256": PACKET,
            "windows": 8,
            "threshold": condition["threshold"],
            "reference_songs": 405,
            "reference_vectors": 810,
            "source_dataset_id": read(SOURCE / "mlflow-receipt.json")["dataset_id"],
            "original_human_labels_modified": False,
            "new_model_inferences": 0,
            "model_training": False,
            "threshold_refitted": False,
            "probability_sampled": False,
            "independent_evaluation": False,
            "service_approved": False,
            "consumed_for_development": True,
        },
    )
    write_once(
        root / "manifest.json",
        {
            "source_root": str(SOURCE),
            "seal_sha256": digest,
            "external": external,
            "files": {
                path.relative_to(root).as_posix(): sha(path) for path in root.rglob("*") if path.is_file()
            },
        },
    )
    write_once(
        root / "input-receipt.json", {"manifest_sha256": sha(root / "manifest.json"), "seal_sha256": digest}
    )
    verify(root)
    return {"reused": False, "windows": 8, "source_seal": digest, "new_model_inferences": 0}


if __name__ == "__main__":
    print(json.dumps(prepare()), flush=True)
