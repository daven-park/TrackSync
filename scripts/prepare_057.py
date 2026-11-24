"""Freeze a score-blind fresh-performer listening pilot and its previously selected policy."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import random
import shutil
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
from audit_049 import Document, read, sha, write_once
from blind_044 import verify_packet
from discover_057 import ROOT as DISCOVERY
from prepare_052 import excluded_sources
from review_036 import PacketPayload, PacketVideo, ReviewPacket, payload_sha

from setlister.catalog.models import CatalogEntry
from setlister.pipeline.label_review import ReviewChapter
from setlister.pipeline.public_timeline import TimelineCandidate, timeline_candidates
from setlister.pipeline.validation_sampling import SourceProposal, select_fresh_sources

DEFAULT_ROOT = Path("E:/TrackSync/experiments/review-057")
CONDITION = Path("E:/TrackSync/experiments/review-056")
THRESHOLD = 0.6007872819900513
PRIOR_CHANNEL = "UCNeOSEW0pgQE0Pr6IbjI63A"


def order(value: str) -> str:
    return hashlib.sha256(("57:" + value).encode()).hexdigest()


def catalog() -> tuple[list[CatalogEntry], list[CatalogEntry]]:
    packet = ReviewPacket.model_validate_json(
        (CONDITION / "inputs/baseline054/inputs/packet.json").read_bytes()
    )
    assert packet.packet_sha256 == payload_sha(packet.payload)
    original = list(packet.payload.catalog)
    expanded = list(original)
    plan = json.loads((CONDITION / "inputs/baseline054/reference-plan.json").read_bytes())
    by_id = {row.song_id: row for row in original}
    for row in plan:
        assert row["itunes_track_id"] == by_id[row["song_id"]].itunes_track_id
        expanded.append(
            CatalogEntry.model_validate(
                {
                    **row["catalog_entry"],
                    "title": row["provider_metadata"]["trackName"],
                    "artist": row["provider_metadata"]["artistName"],
                }
            )
        )
    return original, expanded


def timelines(data: Document, expanded: list[CatalogEntry]) -> tuple[list[TimelineCandidate], Document]:
    contexts = []
    chapters = data.get("chapters") or []
    if chapters:
        lines = []
        for item in chapters:
            seconds = math.floor(item["start_time"])
            lines.append(f"{seconds // 3600}:{seconds % 3600 // 60:02}:{seconds % 60:02} {item['title']}")
        contexts.append(
            {
                "kind": "native_chapters",
                "text": "\n".join(lines),
                "comment_id": None,
                "time_rounding": "floor_to_public_second",
            }
        )
    contexts += [
        {"kind": "public_comment", "text": row["text"], "comment_id": row["id"], "time_rounding": "none"}
        for row in data.get("comments") or []
    ]
    valid = []
    for context in contexts:
        try:
            hints = timeline_candidates(data["id"], context["text"], float(data["duration"]), expanded)
            valid.append((hints, context))
        except ValueError:
            continue
    if not valid:
        return [], {"kind": "none", "text": "", "comment_id": None}
    hints, context = min(valid, key=lambda pair: (-len(pair[0]), order(pair[1]["text"])))
    return list(hints), context


def inventory(
    discovery: Path, expanded: list[CatalogEntry], excluded: set[str]
) -> tuple[Document, list[Document]]:
    performers = {read(p)["metadata_sha256"]: read(p) for p in (discovery / "performers").glob("*.json")}
    best = {}
    rejected = []
    for path in sorted((discovery / "candidates").glob("*.json")):
        data = read(path)
        evidence = performers.get(sha(path))
        if evidence is None:
            rejected.append({"path": str(path), "reason": "performer_evidence_missing"})
            continue
        if (
            data.get("availability") != "public"
            or data.get("live_status") not in ("not_live", "was_live")
            or data.get("channel_id") == PRIOR_CHANNEL
            or data.get("duration", 0) < 1200
            or data.get("id") in excluded
            or not data.get("playable_in_embed")
        ):
            rejected.append({"path": str(path), "reason": "source_or_availability_excluded"})
            continue
        performer = evidence["performer_id"]
        identity_text = data["title"] + " " + data.get("channel", "")
        if (
            performer not in identity_text
            or performer not in data.get("channel", "")
            or any(word in data["title"] for word in ("모음", "모아보기", "합동", "가요대전", "킬링보이스"))
        ):
            rejected.append({"path": str(path), "reason": "performer_or_broadcast_uncertain"})
            continue
        hints, context = timelines(data, expanded)
        row = {
            "video_id": data["id"],
            "performer_id": performer,
            "channel_id": data["channel_id"],
            "hint_count": len(hints),
            "duration_seconds": data["duration"],
            "title": data["title"],
            "metadata_path": str(path),
            "metadata_sha256": sha(path),
            "timeline": context,
            "hints": [hint.model_dump(mode="json") for hint in hints],
        }
        old = best.get(data["id"])
        if old is None or (-row["hint_count"], row["metadata_sha256"]) < (
            -old["hint_count"],
            old["metadata_sha256"],
        ):
            best[data["id"]] = row
    return best, rejected


def validate(root: Path) -> ReviewPacket:
    packet = verify_packet(root)
    lock = read(root / "preparation-lock.json")
    for name, digest in lock["external"].items():
        assert sha(Path(name)) == digest, "preparation input/code changed: " + name
    protocol = read(root / "protocol.json")
    assert protocol["threshold"] == THRESHOLD and protocol["new_inferences"] == 0
    assert protocol["service_approved"] is False and protocol["probability_sampled"] is False
    return packet


def prepare(root: Path, discovery: Path = DISCOVERY, *, synthetic: bool = False) -> Document:
    if (root / "packet-manifest.json").exists():
        packet = validate(root)
        assert packet.payload.synthetic == synthetic
        return {
            "reused": True,
            "packet_sha256": packet.packet_sha256,
            "windows": len(packet.payload.chapters),
        }
    assert not root.exists(), "new packet root required"
    original, expanded = catalog()
    excluded = excluded_sources()
    old = ReviewPacket.model_validate_json(
        Path("E:/TrackSync/experiments/review-052/review-data.json").read_bytes()
    )
    excluded.update(video.video_id for video in old.payload.videos)
    choices, rejected = inventory(discovery, expanded, excluded)
    proposals = [
        SourceProposal.model_validate(
            {
                key: row[key]
                for key in ("video_id", "performer_id", "channel_id", "hint_count", "duration_seconds")
            }
        )
        for row in choices.values()
    ]
    selected = select_fresh_sources(proposals, excluded, {"유람"})
    with np.load(CONDITION / "references.npz", allow_pickle=False) as part:
        assert part["raw"].dtype == np.float32 and part["raw"].shape == (810, 1024)
        assert set(part["ids"].tolist()) == {song.song_id for song in original}
    assert (
        read(CONDITION / "comparison.json")["music"]["metrics"]["metadata"]["cosine"]["refitted_calibration"][
            "selected"
        ]["threshold"]
        == THRESHOLD
    )
    videos, chapters, selections = [], [], []
    for proposal in selected:
        item = choices[proposal.video_id]
        videos.append(
            PacketVideo(
                video_id=proposal.video_id,
                title=item["title"],
                url="https://www.youtube.com/watch?v=" + proposal.video_id,
                assigned_split="test",
            )
        )
        chosen = []
        for hint in sorted(
            item["hints"], key=lambda value: order(f"{proposal.video_id}:{value['start']}:{value['title']}")
        ):
            start = (hint["start"] + hint["end"]) / 2 - 10
            if any(start < row["end"] and start + 20 > row["start"] for row in chosen):
                continue
            chosen.append({"start": start, "end": start + 20, "kind": "public_title_hint", "hint": hint})
            if len(chosen) == 3:
                break
        assert len(chosen) == 3
        rng = random.Random("57:" + proposal.video_id)
        for _ in range(10000):
            if len(chosen) == 6:
                break
            start = float(rng.randrange(math.floor(proposal.duration_seconds - 20) + 1))
            if not any(start < row["end"] and start + 20 > row["start"] for row in chosen):
                chosen.append({"start": start, "end": start + 20, "kind": "uniform_control", "hint": None})
        assert len(chosen) == 6
        for window in chosen:
            index = len(chapters)
            chapters.append(
                ReviewChapter(
                    video_id=proposal.video_id,
                    chapter_index=index,
                    start=window["start"],
                    end=window["end"],
                    title=f"새 방송 청취 {index + 1}",
                )
            )
            selections.append(
                {"video_id": proposal.video_id, "chapter_index": index, **window, "is_ground_truth": False}
            )
    external = {str(p.resolve()): sha(p) for p in discovery.rglob("*") if p.is_file()}
    for name in (
        "references.npz",
        "model-plan.json",
        "comparison.json",
        "comparison-receipt.json",
        "mlflow-receipt.json",
    ):
        p = CONDITION / name
        external[str(p.resolve())] = sha(p)
    model = read(CONDITION / "model-plan.json")
    external.update(model["official_files"])
    for name in ("checkpoint", "configuration"):
        assert sha(Path(model[name])) == model[name + "_sha256"]
        external[model[name]] = model[name + "_sha256"]
    for name in (
        "scripts/prepare_057.py",
        "scripts/discover_057.py",
        "src/setlister/pipeline/validation_sampling.py",
        "src/setlister/pipeline/public_timeline.py",
        "specs/057-fresh-locked-pilot-review/contract.md",
    ):
        p = Path(name).resolve()
        external[str(p)] = sha(p)
    payload = PacketPayload(
        synthetic=synthetic,
        sources={
            "condition056": sha(CONDITION / "comparison-receipt.json"),
            **{"metadata_" + r.video_id: choices[r.video_id]["metadata_sha256"] for r in selected},
        },
        videos=videos,
        chapters=chapters,
        catalog=original,
    )
    packet = ReviewPacket(packet_sha256=payload_sha(payload), payload=payload)
    root.mkdir(parents=True)
    (root / "private").mkdir()
    (root / "condition").mkdir()
    (root / "provenance").mkdir()
    shutil.copytree(discovery, root / "private/discovery")
    for name in ("references.npz", "model-plan.json", "comparison-receipt.json", "mlflow-receipt.json"):
        shutil.copy2(CONDITION / name, root / "condition" / name)
    for name in external:
        path = Path(name)
        if path.suffix == ".py" and path.is_relative_to(Path.cwd()):
            shutil.copy2(path, root / "provenance" / path.name)
    write_once(
        root / "private/selection.json",
        {
            "sources": [choices[r.video_id] for r in selected],
            "selections": selections,
            "rejected": rejected,
            "model_scores_read": False,
            "public_hints_are_labels": False,
        },
    )
    write_once(
        root / "preparation-lock.json",
        {
            "external": external,
            "threshold": THRESHOLD,
            "seed": 57,
            "excluded_video_ids": sorted(excluded),
            "excluded_performer_ids": ["유람"],
            "new_inferences": 0,
            "synthetic": synthetic,
        },
    )
    write_once(
        root / "protocol.json",
        {
            "prepared_at": datetime.now(UTC).isoformat(),
            "synthetic": synthetic,
            "role": "locked_independent_pilot_preparation",
            "threshold": THRESHOLD,
            "distance": "l2_cosine",
            "reference_sha256": sha(CONDITION / "references.npz"),
            "model": read(CONDITION / "model-plan.json"),
            "windows": 12,
            "listening_seconds": 240,
            "new_inferences": 0,
            "labels_pending": 12,
            "service_approved": False,
            "probability_sampled": False,
            "independence_attested": False,
            "consumed": False,
            "target_precision_goal": 0.95,
            "performer_count": 2,
            "source_count": 2,
            "reference_rows": 810,
            "catalog_ids": 405,
            "whole_segmentation_evaluated": False,
            "operational_precision_certified": False,
            "policy_locked_before_new_labels_and_queries": True,
            "source_identity_basis": "public_metadata_not_listening",
        },
    )
    write_once(root / "review-data.json", packet.model_dump(mode="json"))
    write_once(
        root / "packet-manifest.json",
        {
            "packet_sha256": packet.packet_sha256,
            "synthetic": synthetic,
            "files": {p.relative_to(root).as_posix(): sha(p) for p in root.rglob("*") if p.is_file()},
        },
    )
    validate(root)
    return {
        "reused": False,
        "packet_sha256": packet.packet_sha256,
        "windows": 12,
        "performers": 2,
        "new_inferences": 0,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=DEFAULT_ROOT)
    parser.add_argument("--discovery", type=Path, default=DISCOVERY)
    arguments = parser.parse_args()
    print(json.dumps(prepare(arguments.root, arguments.discovery)))
