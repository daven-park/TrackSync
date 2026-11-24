"""Lock a bounded, catalog-independent fresh frame and an accepted-sample protocol."""

from __future__ import annotations

import argparse
import json
import random
import shutil
from datetime import UTC, datetime
from pathlib import Path

from audit_049 import Document, read, write_once
from discover_062 import HOSTS, eligible, sections
from discover_062 import ROOT as DISCOVERY
from prepare_058 import sha

ROOT = Path("E:/TrackSync/experiments/review-062")
SOURCE = Path("E:/TrackSync/experiments/review-061")


def init(root: Path = ROOT) -> Document:
    if (root / "protocol.json").exists():
        manifest = read(root / "initial-lock.json")
        assert all(sha(root / name) == digest for name, digest in manifest["inputs"].items())
        assert all(sha(Path(name)) == digest for name, digest in manifest["external"].items())
        return {"reused": True}
    assert not root.exists()
    assert read(SOURCE / "mlflow-input-manifest.json")["analysis/validation-condition.json"] == sha(
        SOURCE / "validation-condition.json"
    )
    condition = read(SOURCE / "validation-condition.json")
    assert condition["ready_for_new_validation"] and not condition["service_approved"]
    assert sha(SOURCE / "references.npz") == condition["reference_sha256"]
    root.mkdir(parents=True)
    (root / "inputs").mkdir()
    copies = {
        "condition.json": SOURCE / "validation-condition.json",
        "references.npz": SOURCE / "references.npz",
        "model-plan.json": SOURCE / "model-plan.json",
        "inputs/catalog-packet.json": SOURCE / "inputs/catalog-packet.json",
        "inputs/provider-plan.json": SOURCE / "inputs/provider-plan.json",
        "inputs/parent-receipt.json": SOURCE / "mlflow-receipt.json",
    }
    for name, source in copies.items():
        shutil.copy2(source, root / name)
    protocol = {
        "locked_at": datetime.now(UTC).isoformat(),
        "role": "fresh_finite_accepted_frame_preparation",
        "hosts": list(HOSTS),
        "excluded_video_ids": condition["excluded_video_ids"],
        "excluded_performer_ids": condition["excluded_performer_ids"],
        "windows_per_video": 16,
        "videos_per_host": 1,
        "window_seconds": 20,
        "frame_seed": "62:frame:<video_id>",
        "sample_seed": "62:accepted-sample",
        "threshold": condition["threshold"],
        "target_precision": 0.95,
        "alpha": 0.05,
        "sample_rule": "minimum n: comb(floor(.95*N),n)/comb(N,n)<=.05; all n correct",
        "batch_size": 8,
        "futility": "any sealed incorrect or unresolved ends this all-correct certification attempt",
        "scope": "only the fixed emitted accepted frame, not global operational precision",
        "labels_pending": True,
        "service_approved": False,
        "independent_evaluation": False,
        "source_identity_basis": "public_metadata_not_listening",
        "source_scores_read": False,
    }
    write_once(root / "protocol.json", protocol)
    paths = [
        Path("scripts/discover_062.py"),
        Path(__file__),
        Path("specs/062-fresh-accepted-sample-review/contract.md"),
    ]
    external = {str(path.resolve()): sha(path) for path in [*paths, *copies.values()]}
    model = read(root / "model-plan.json")
    for key in ("checkpoint", "configuration"):
        assert sha(Path(model[key])) == model[key + "_sha256"]
        external[model[key]] = model[key + "_sha256"]
    external.update(model["official_files"])
    assert all(sha(Path(name)) == digest for name, digest in external.items())
    write_once(
        root / "initial-lock.json",
        {
            "inputs": {p.relative_to(root).as_posix(): sha(p) for p in root.rglob("*") if p.is_file()},
            "external": external,
        },
    )
    return {"reused": False, "new_inferences": 0, "hosts_planned": len(HOSTS)}


def verify(root: Path = ROOT) -> Document:
    init(root)
    lock = read(root / "frame-lock.json")
    assert lock["initial_lock_sha256"] == sha(root / "initial-lock.json")
    assert all(sha(root / name) == digest for name, digest in lock["inputs"].items())
    return read(root / "frame.json")


def prepare(root: Path = ROOT, discovery: Path = DISCOVERY, *, synthetic: bool = False) -> Document:
    init(root)
    if (root / "frame-lock.json").exists():
        frame = verify(root)
        assert frame["synthetic"] == synthetic
        return {"reused": True, "windows": len(frame["windows"])}
    assert synthetic or all((discovery / f"host-{i}.json").exists() for i in range(len(HOSTS)))
    protocol = read(root / "protocol.json")
    excluded = set(protocol["excluded_video_ids"])
    channels: set[str] = set()
    windows, sources, rejected = [], [], []
    for i, host in enumerate(HOSTS):
        path = discovery / f"host-{i}.json"
        if not path.exists():
            assert synthetic
            continue
        evidence = read(path)
        assert evidence["performer_id"] == host
        data = evidence["selected"]
        if data is None:
            rejected.append({"host": host, "reason": "no_eligible_source"})
            continue
        assert host not in protocol["excluded_performer_ids"] and eligible(data, host, excluded, channels)
        timeline = [(a, b) for a, b in sections(data) if b - a >= 20]
        assert len(timeline) >= 3
        chosen = random.Random("62:frame:" + data["id"]).sample(timeline, min(16, len(timeline)))
        for start, end in sorted(chosen):
            center = (start + end) / 2
            windows.append(
                {
                    "identity": f"{data['id']}:{len(windows)}",
                    "video_id": data["id"],
                    "chapter_index": len(windows),
                    "start": center - 10,
                    "end": center + 10,
                    "host": host,
                }
            )
        sources.append(
            {
                "video_id": data["id"],
                "performer_id": host,
                "channel_id": data["channel_id"],
                "title": data["title"],
                "duration": data["duration"],
                "metadata_sha256": evidence["metadata_sha256"],
                "timeline_sections": len(timeline),
                "voice_verified": False,
            }
        )
        excluded.add(data["id"])
        channels.add(data["channel_id"])
    assert len(sources) >= 2 and len(windows) >= 16, "insufficient fresh source frame"
    shutil.copytree(discovery, root / "private/discovery")
    frame = {
        "synthetic": synthetic,
        "sources": sources,
        "windows": windows,
        "rejected": rejected,
        "catalog_filter_applied": False,
        "scores_read": False,
        "human_truths": 0,
    }
    write_once(root / "frame.json", frame)
    write_once(
        root / "frame-lock.json",
        {
            "initial_lock_sha256": sha(root / "initial-lock.json"),
            "inputs": {
                p.relative_to(root).as_posix(): sha(p)
                for p in [root / "frame.json", *sorted((root / "private/discovery").rglob("*.json"))]
            },
        },
    )
    verify(root)
    return {"reused": False, "windows": len(windows), "hosts": len(sources), "new_inferences": 0}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stage", choices=("init", "frame"), required=True)
    options = parser.parse_args()
    print(json.dumps(init() if options.stage == "init" else prepare()), flush=True)
