"""Freeze eight deliberately selected rejection diagnostics; never an accuracy test sample."""

from __future__ import annotations

import copy
import json
import random
import shutil
from datetime import UTC, datetime
from pathlib import Path

from audit_049 import Document, read, write_once
from blind_044 import verify_packet
from prepare_058 import sha
from review_036 import ReviewPacket, payload_sha
from review_aliases_053 import prepare as prepare_aliases
from sample_062 import packet_for

ROOT = Path("E:/TrackSync/experiments/review-063")
SOURCE = Path("E:/TrackSync/experiments/review-062")
THRESHOLD = 0.5815728306770325


def select_cases(results: list[Document]) -> list[Document]:
    assert len({row["item"]["identity"] for row in results}) == len(results)
    assert all(row["status"] == "success" and not row["accepted"] for row in results)
    groups = sorted({row["item"]["video_id"] for row in results})
    assert len(groups) == 4
    selected = []
    for video in groups:
        rows = sorted(
            (row for row in results if row["item"]["video_id"] == video),
            key=lambda row: (-row["score"], row["item"]["identity"]),
        )
        assert len(rows) >= 2
        control_pool = sorted(rows[1:], key=lambda row: row["item"]["identity"])
        control = random.Random("63:control:" + video).choice(control_pool)
        for row, reason in ((rows[0], "highest_rejected_per_source"), (control, "random_control")):
            selected.append({**copy.deepcopy(row), "selection_reason": reason})
    random.Random("63:display-order").shuffle(selected)
    assert len({row["item"]["identity"] for row in selected}) == 8
    return selected


def validate(root: Path = ROOT) -> ReviewPacket:
    lock = read(root / "preparation-lock.json")
    assert all(sha(Path(name)) == digest for name, digest in lock["external"].items())
    packet = verify_packet(root)
    assert len(packet.payload.chapters) == 8 and not packet.payload.synthetic
    assert all(v.assigned_split == "calibration" for v in packet.payload.videos)
    assert read(root / "protocol.json")["role"] == "posthoc_rejection_diagnostic"
    return packet


def prepare(root: Path = ROOT) -> Document:
    if (root / "packet-manifest.json").exists():
        packet = validate(root)
        return {"reused": True, "windows": 8, "packet_sha256": packet.packet_sha256}
    assert not root.exists()
    published = read(SOURCE / "mlflow-input-manifest.json")
    for name in (
        "inference-receipt.json",
        "frame.json",
        "condition.json",
        "references.npz",
        "model-plan.json",
    ):
        assert published["preparation/" + name] == sha(SOURCE / name)
    receipt = read(SOURCE / "inference-receipt.json")
    assert receipt["frame_count"] == 47
    assert all(sha(SOURCE / name) == digest for name, digest in receipt["results"].items())
    assert read(SOURCE / "condition.json")["threshold"] == THRESHOLD
    results = [read(path) for path in sorted((SOURCE / "private/results").glob("*.json"))]
    assert len(results) == 47 and not read(SOURCE / "private/sample-plan.json")["accepted_count"]
    selected = select_cases(results)
    root.mkdir(parents=True)
    for name in ("inputs", "private", "private/queries"):
        (root / name).mkdir(parents=True, exist_ok=True)
    copies = {
        "condition.json": SOURCE / "condition.json",
        "references.npz": SOURCE / "references.npz",
        "model-plan.json": SOURCE / "model-plan.json",
        "inputs/provider-plan.json": SOURCE / "inputs/provider-plan.json",
        "inputs/catalog-packet.json": SOURCE / "inputs/catalog-packet.json",
        "inputs/source-inference-receipt.json": SOURCE / "inference-receipt.json",
        "inputs/source-frame.json": SOURCE / "frame.json",
        "inputs/source-mlflow-receipt.json": SOURCE / "mlflow-receipt.json",
    }
    external = {str(path.resolve()): sha(path) for path in copies.values()}
    for name, digest in receipt["results"].items():
        external[str((SOURCE / name).resolve())] = digest
    from embed_062 import key

    for row in selected:
        part = SOURCE / "private/parts" / (key(row["item"]["identity"]) + ".npz")
        copies["private/queries/" + part.name] = part
    for name, path in copies.items():
        shutil.copy2(path, root / name)
    write_once(
        root / "private/selection.json",
        {
            "selected": selected,
            "frame_count": 47,
            "scope": "purposeful development diagnosis; no population precision inference",
            "labels_present": False,
        },
    )
    write_once(
        root / "protocol.json",
        {
            "prepared_at": datetime.now(UTC).isoformat(),
            "role": "posthoc_rejection_diagnostic",
            "synthetic": False,
            "recognition_scored": True,
            "predictions_exposed_to_reviewer": False,
            "new_model_inferences": 0,
            "reused_query_vectors": 8,
            "human_labels": 0,
            "labels_pending": 8,
            "independent_evaluation": False,
            "service_approved": False,
            "whole_segmentation_evaluated": False,
            "selection": "per source highest rejection plus one fixed random control; shuffled display",
            "threshold": THRESHOLD,
            "source_voice_identity_verified": False,
        },
    )
    catalog = read(root / "inputs/catalog-packet.json")["payload"]["catalog"]
    packet = packet_for(
        {"sample": [row["item"] for row in selected]},
        catalog,
        False,
        {
            "source062": sha(SOURCE / "mlflow-receipt.json"),
            "selection": sha(root / "private/selection.json"),
            "condition": sha(root / "condition.json"),
        },
    )
    payload = packet.payload.model_copy(
        update={
            "videos": [
                video.model_copy(
                    update={
                        "assigned_split": "calibration",
                        "title": "직접 가창은 ‘노래를 부름’, 재생 음원은 ‘배경음악’을 선택해 주세요.",
                    }
                )
                for video in packet.payload.videos
            ]
        }
    )
    packet = ReviewPacket(packet_sha256=payload_sha(payload), payload=payload)
    write_once(root / "review-data.json", packet.model_dump(mode="json"))
    for name in (
        "scripts/prepare_063.py",
        "scripts/sample_062.py",
        "scripts/review_062_server.py",
        "scripts/blind_044.html",
        "specs/063-rejected-frame-diagnostic-review/contract.md",
    ):
        path = Path(name).resolve()
        external[str(path)] = sha(path)
    write_once(
        root / "preparation-lock.json",
        {"external": external, "new_inferences": 0, "source_condition_unchanged": True},
    )
    write_once(
        root / "packet-manifest.json",
        {
            "packet_sha256": packet.packet_sha256,
            "synthetic": False,
            "files": {
                path.relative_to(root).as_posix(): sha(path) for path in root.rglob("*") if path.is_file()
            },
        },
    )
    prepare_aliases(root, root / "inputs/provider-plan.json")
    validate(root)
    return {
        "reused": False,
        "windows": 8,
        "source_count": 4,
        "highest_rejected": 4,
        "random_controls": 4,
        "new_model_inferences": 0,
        "human_labels": 0,
    }


if __name__ == "__main__":
    print(json.dumps(prepare()), flush=True)
