"""Lock fresh score-free chapter sampling before human review or query inference."""

from __future__ import annotations

import argparse
import json
import random
import shutil
from datetime import UTC, datetime
from pathlib import Path

from audit_049 import Document, read, write_once
from discover_068_recovered import HOSTS, eligible, song_chapters
from discover_068_recovered import ROOT as DISCOVERY
from prepare_058 import sha

ROOT = Path("E:/TrackSync/experiments/review-068-recovered")
PARENT = Path("E:/TrackSync/experiments/review-067")
PREVIOUS = Path("E:/TrackSync/experiments/review-062")


def init(root: Path = ROOT) -> Document:
    if (root / "initial-lock.json").exists():
        lock = read(root / "initial-lock.json")
        assert all(sha(root / name) == digest for name, digest in lock["inputs"].items())
        assert all(sha(Path(name)) == digest for name, digest in lock["external"].items())
        return {"reused": True}
    assert not root.exists()
    published = read(PARENT / "mlflow-input-manifest.json")
    assert published["plan/references.npz"] == sha(PARENT / "references.npz")
    assert read(PARENT / "comparison.json")["reference_songs"] == 408
    root.mkdir(parents=True)
    (root / "inputs").mkdir()
    copies = {
        "references.npz": PARENT / "references.npz",
        "model-plan.json": PARENT / "model-plan.json",
        "catalog.json": PARENT / "catalog-candidate.json",
        "inputs/parent-receipt.json": PARENT / "mlflow-receipt.json",
        "inputs/provider-plan.json": PREVIOUS / "inputs/provider-plan.json",
        "inputs/coverage-source-plan.json": PARENT / "source-plan.json",
    }
    for name, source in copies.items():
        shutil.copy2(source, root / name)
    old = read(PREVIOUS / "protocol.json")
    previous = read(PREVIOUS / "frame.json")["sources"]
    excluded = sorted(set(old["excluded_video_ids"]) | {row["video_id"] for row in previous})
    performers = sorted(set(old["excluded_performer_ids"]) | {row["performer_id"] for row in previous})
    protocol = {
        "locked_at": datetime.now(UTC).isoformat(),
        "role": "fresh_prescore_blind_review_preparation",
        "hosts": list(HOSTS),
        "excluded_video_ids": excluded,
        "excluded_performer_ids": performers,
        "excluded_channel_ids": sorted({row["channel_id"] for row in previous}),
        "windows_per_source": 4,
        "window_seconds": 20,
        "catalog_filter_applied": False,
        "recognition_scored": False,
        "predictions_exposed_to_reviewer": False,
        "new_inferences": 0,
        "human_labels": 0,
        "service_approved": False,
        "independence_attested": False,
        "scope": "two metadata-identified archives; voice unconfirmed; no global95 certification",
    }
    write_once(root / "protocol.json", protocol)
    write_once(
        root / "condition.json",
        {
            "threshold": read(PARENT / "condition.json")["threshold"],
            "reference_sha256": sha(root / "references.npz"),
            "model_plan_sha256": sha(root / "model-plan.json"),
            "reference_songs": 408,
            "reference_rows": 816,
            "operating_catalog_modified": False,
        },
    )
    paths = [
        *copies.values(),
        PREVIOUS / "protocol.json",
        PREVIOUS / "frame.json",
        Path(__file__),
        Path("scripts/discover_068_recovered.py"),
        Path("specs/068-prescore-fresh-blind-review/source-recovery-contract.md"),
        *[p for p in Path("E:/TrackSync/experiments/review-068").rglob("*") if p.is_file()],
        *[p for p in Path("E:/TrackSync/experiments/discovery-068").rglob("*") if p.is_file()],
        Path("specs/068-prescore-fresh-blind-review/contract.md"),
    ]
    write_once(
        root / "initial-lock.json",
        {
            "inputs": {p.relative_to(root).as_posix(): sha(p) for p in root.rglob("*") if p.is_file()},
            "external": {str(p.resolve()): sha(p) for p in paths},
        },
    )
    init(root)
    return {"reused": False, "new_inferences": 0}


def select_windows(data: Document, host: str) -> list[Document]:
    selected = random.Random("68:chapter:" + data["id"]).sample(song_chapters(data), 4)
    return [
        {
            "identity": f"{data['id']}:{index}",
            "video_id": data["id"],
            "chapter_index": index,
            "start": (row["start"] + row["end"]) / 2 - 10,
            "end": (row["start"] + row["end"]) / 2 + 10,
            "host": host,
            "source_chapter": row,
        }
        for index, row in enumerate(sorted(selected, key=lambda row: row["start"]))
    ]


def verify(root: Path = ROOT) -> Document:
    init(root)
    lock = read(root / "frame-lock.json")
    assert lock["initial_lock_sha256"] == sha(root / "initial-lock.json")
    assert all(sha(root / name) == digest for name, digest in lock["inputs"].items())
    return read(root / "frame.json")


def prepare(root: Path = ROOT) -> Document:
    init(root)
    if (root / "frame-lock.json").exists():
        return {"reused": True, "windows": len(verify(root)["windows"])}
    protocol = read(root / "protocol.json")
    excluded = set(protocol["excluded_video_ids"])
    channels = set(protocol["excluded_channel_ids"])
    windows, sources = [], []
    for index, host in enumerate(HOSTS):
        evidence = read(DISCOVERY / f"host-{index}.json")
        data = evidence["selected"]
        assert data and eligible(data, host, excluded, channels), "two eligible fresh archives required"
        metadata = DISCOVERY / "metadata" / (data["id"] + ".json")
        assert sha(metadata) == evidence["metadata_sha256"] and read(metadata) == data
        windows.extend(select_windows(data, host["name"]))
        sources.append(
            {
                "video_id": data["id"],
                "performer_id": host["name"],
                "channel_id": data["channel_id"],
                "title": data["title"],
                "duration": data["duration"],
                "eligible_chapters": len(song_chapters(data)),
                "metadata_sha256": sha(metadata),
                "voice_verified": False,
            }
        )
        excluded.add(data["id"])
        channels.add(data["channel_id"])
    assert len(windows) == 8
    random.Random("68:display").shuffle(windows)
    shutil.copytree(DISCOVERY, root / "private/discovery")
    write_once(
        root / "frame.json",
        {"sources": sources, "windows": windows, "catalog_filter_applied": False, "scores_read": False},
    )
    paths = [root / "frame.json", *sorted((root / "private/discovery").rglob("*.json"))]
    write_once(
        root / "frame-lock.json",
        {
            "initial_lock_sha256": sha(root / "initial-lock.json"),
            "inputs": {p.relative_to(root).as_posix(): sha(p) for p in paths},
        },
    )
    verify(root)
    return {"reused": False, "sources": 2, "windows": 8, "new_inferences": 0}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("init", "prepare"))
    print(json.dumps(init() if parser.parse_args().action == "init" else prepare()), flush=True)
