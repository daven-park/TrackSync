"""Freeze new calibration-only listening windows from public metadata, without reading model scores."""

from __future__ import annotations

import argparse
import json
import math
import random
import re
from datetime import UTC, datetime
from pathlib import Path

from audit_049 import Document, read, sha, write_once
from blind_044 import verify_packet
from review_036 import PacketPayload, PacketVideo, PublicVideo, ReviewPacket, payload_sha

from setlister.pipeline.calibration_sampling import catalog_title_hints
from setlister.pipeline.label_review import ReviewChapter

DEFAULT_ROOT = Path("E:/TrackSync/experiments/review-052")
DISCOVERY = Path("E:/TrackSync/experiments/review-046")
CATALOG = DISCOVERY / "review-data.json"
DECISION = Path("E:/TrackSync/experiments/review-050/service-target-decision.json")


def order(value: str) -> str:
    import hashlib

    return hashlib.sha256(("52:" + value).encode()).hexdigest()


def excluded_sources() -> set[str]:
    excluded = {video["videoId"] for video in read(Path("data/spike-017/manifest.json"))["videos"]}
    for number in ("044", "046"):
        packet = ReviewPacket.model_validate_json(
            Path(f"E:/TrackSync/experiments/review-{number}/review-data.json").read_text(encoding="utf-8")
        )
        excluded.update(video.video_id for video in packet.payload.videos)
    return excluded


def make_packet(
    root: Path, catalog_path: Path, discovery: Path, excluded: set[str], *, synthetic: bool = False
) -> Document:
    paths = sorted(discovery.rglob("*-metadata.json"))
    assert paths, "public discovery metadata is required"
    inputs = {str(path.resolve()): sha(path) for path in paths}
    inputs.update(
        {
            str(path.resolve()): sha(path)
            for path in (catalog_path, Path(__file__), Path("src/setlister/pipeline/calibration_sampling.py"))
        }
    )
    if not synthetic:
        assert read(DECISION)["selected_target_precision"] == 0.95
        inputs[str(DECISION.resolve())] = sha(DECISION)
    lock = {
        "inputs": inputs,
        "excluded_video_ids": sorted(excluded),
        "synthetic": synthetic,
        "seed": 52,
        "role": "calibration",
        "model_scores_read": False,
    }
    if (root / "packet-manifest.json").exists():
        assert read(root / "preparation-lock.json") == lock, "preparation inputs changed"
        packet = verify_packet(root)
        return {
            "packet_sha256": packet.packet_sha256,
            "windows": len(packet.payload.chapters),
            "reused": True,
        }
    catalog_packet = ReviewPacket.model_validate_json(catalog_path.read_text(encoding="utf-8"))
    assert catalog_packet.packet_sha256 == payload_sha(catalog_packet.payload)
    catalog = catalog_packet.payload.catalog
    assert len(catalog) == len({entry.song_id for entry in catalog})
    assert synthetic or len(catalog) == 405
    best: dict[str, tuple[Path, PublicVideo, float, str]] = {}
    inventory: list[Document] = []
    for file in paths:
        data = read(file)
        digest = sha(file)
        inventory.append(
            {
                "original_path": str(file.resolve()),
                "sha256": digest,
                "archived_path": f"private/discovery/{digest}.json",
            }
        )
        identity = data.get("id")
        if not isinstance(identity, str) or not re.fullmatch(r"[A-Za-z0-9_-]{11}", identity):
            continue
        try:
            video = PublicVideo.model_validate({**data, "chapters": data.get("chapters", [])})
            duration = float(data.get("duration", 0))
        except (ValueError, TypeError):
            continue
        if not math.isfinite(duration) or duration < 80:
            continue
        current = best.get(identity)
        candidate_key = (-len(video.chapters), digest, str(file))
        if current is None or candidate_key < (-len(current[1].chapters), current[3], str(current[0])):
            best[identity] = (file, video, duration, digest)
    eligible = []
    eligibility = []
    for identity, (file, video, duration, digest) in sorted(best.items()):
        chapters = [
            ReviewChapter(
                video_id=identity,
                chapter_index=i,
                start=chapter.start_time,
                end=chapter.end_time,
                title=chapter.title,
            )
            for i, chapter in enumerate(video.chapters)
        ]
        hints = catalog_title_hints(chapters, catalog)
        allowed = identity not in excluded and len(hints) >= 2
        eligibility.append(
            {
                "video_id": identity,
                "excluded_prior_source": identity in excluded,
                "hint_count": len(hints),
                "eligible": allowed,
                "metadata_sha256": digest,
            }
        )
        if allowed:
            eligible.append((identity, file, video, duration, digest, chapters, hints))
    eligible.sort(key=lambda row: order(row[0]))
    assert len(eligible) >= 3, "three new broadcasts with unique public title hints are required"
    videos, public_chapters, selections = [], [], []
    sources = {"catalog_packet": sha(catalog_path)}
    for identity, _file, video, duration, digest, chapters, hints in eligible[:3]:
        videos.append(
            PacketVideo(
                video_id=identity,
                title=video.title,
                url=f"https://www.youtube.com/watch?v={identity}",
                assigned_split="calibration",
            )
        )
        sources["metadata_" + identity] = digest
        chosen: list[Document] = []
        for hint in sorted(hints, key=lambda value: order(f"{identity}:{value.chapter_index}")):
            chapter = chapters[hint.chapter_index]
            start = (chapter.start + chapter.end) / 2 - 10
            if (
                start < 0
                or start + 20 > duration
                or any(start < row["end"] and start + 20 > row["start"] for row in chosen)
            ):
                continue
            chosen.append(
                {
                    "start": start,
                    "end": start + 20,
                    "selection_kind": "title_hint",
                    "hint": hint.model_dump(mode="json"),
                    "is_ground_truth": False,
                }
            )
            if len(chosen) == 2:
                break
        assert len(chosen) == 2, "two nonoverlapping hint windows are required"
        rng = random.Random("52:" + identity)
        attempts = 0
        while len(chosen) < 4 and attempts < 10000:
            attempts += 1
            start = float(rng.randrange(math.floor(duration - 20) + 1))
            if any(start < row["end"] and start + 20 > row["start"] for row in chosen):
                continue
            chosen.append(
                {
                    "start": start,
                    "end": start + 20,
                    "selection_kind": "uniform_control",
                    "hint": None,
                    "is_ground_truth": False,
                }
            )
        assert len(chosen) == 4, "two nonoverlapping uniform control windows are required"
        for selected in chosen:
            index = len(public_chapters)
            public_chapters.append(
                ReviewChapter(
                    video_id=identity,
                    chapter_index=index,
                    start=selected["start"],
                    end=selected["end"],
                    title=f"보정 청취 {index + 1}",
                )
            )
            selections.append({"video_id": identity, "chapter_index": index, **selected})
    payload = PacketPayload(
        synthetic=synthetic, sources=sources, videos=videos, chapters=public_chapters, catalog=catalog
    )
    packet = ReviewPacket(packet_sha256=payload_sha(payload), payload=payload)
    root.mkdir(parents=True, exist_ok=True)
    (root / "private/discovery").mkdir(parents=True, exist_ok=True)
    write_once(root / "preparation-lock.json", lock)
    for item, source in zip(inventory, paths, strict=True):
        target = root / item["archived_path"]
        if target.exists():
            assert sha(target) == item["sha256"]
        else:
            with target.open("xb") as output:
                output.write(source.read_bytes())
            assert sha(target) == item["sha256"]
    write_once(root / "private/discovery-inventory.json", {"records": inventory, "eligibility": eligibility})
    write_once(
        root / "private/selection.json",
        {
            "seed": 52,
            "selections": selections,
            "model_scores_read": False,
            "all_labels_pending": True,
            "not_an_independent_test": True,
        },
    )
    prepared_at = (
        read(root / "protocol.json")["prepared_at"]
        if (root / "protocol.json").exists()
        else datetime.now(UTC).isoformat()
    )
    write_once(
        root / "protocol.json",
        {
            "prepared_at": prepared_at,
            "synthetic": synthetic,
            "role": "calibration",
            "windows": 12,
            "listening_seconds": 240,
            "metadata_hint_windows": 6,
            "uniform_control_windows": 6,
            "new_inferences": 0,
            "labels_pending": 12,
            "target_precision": 0.95,
            "service_approved": False,
            "original_audio_downloaded": False,
            "public_title_hints_are_labels": False,
        },
    )
    write_once(root / "review-data.json", packet.model_dump(mode="json"))
    frozen = [
        path
        for path in root.rglob("*")
        if path.is_file() and path.name not in ("packet-manifest.json", "reviews.jsonl")
    ]
    manifest = {
        "packet_sha256": packet.packet_sha256,
        "synthetic": synthetic,
        "files": {path.relative_to(root).as_posix(): sha(path) for path in frozen},
    }
    write_once(root / "packet-manifest.json", manifest)
    assert verify_packet(root).packet_sha256 == packet.packet_sha256
    return {"packet_sha256": packet.packet_sha256, "windows": 12, "sources": 3, "reused": False}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=DEFAULT_ROOT)
    options = parser.parse_args()
    print(json.dumps(make_packet(options.root, CATALOG, DISCOVERY, excluded_sources())))
