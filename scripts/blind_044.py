"""Freeze twelve short, score-blind listening windows from two new broadcasts."""

from __future__ import annotations

import argparse
import hashlib
import importlib.metadata
import json
import re
import shutil
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
from assist_037 import load_config, write_json
from diagnose_042 import read_json, sha
from review_036 import PacketPayload, PacketVideo, PublicVideo, ReviewPacket, payload_sha

from setlister.catalog.models import CatalogEntry, CatalogOrigin
from setlister.pipeline.assisted_review import audit_windows
from setlister.pipeline.label_review import ReviewChapter

DEFAULT_ROOT = Path("E:/TrackSync/experiments/review-044")
SOURCE_042 = Path("E:/TrackSync/experiments/review-042")


def verify_packet(root: Path) -> ReviewPacket:
    manifest = read_json(root / "packet-manifest.json")
    for name, checksum in manifest["files"].items():
        assert sha(root / name) == checksum, f"frozen packet file changed: {name}"
    packet = ReviewPacket.model_validate_json((root / "review-data.json").read_text(encoding="utf-8"))
    assert packet.packet_sha256 == payload_sha(packet.payload) == manifest["packet_sha256"]
    assert packet.payload.synthetic == manifest["synthetic"]
    return packet


def make_packet(calibration: Path, test: Path, output: Path, discoveries: list[Path]) -> None:
    if (output / "packet-manifest.json").exists():
        packet = verify_packet(output)
        for role, source in (("calibration", calibration), ("test", test)):
            assert sha(source) == packet.payload.sources[role], "metadata input changed"
        print(json.dumps({"reused": True, "packet_sha256": packet.packet_sha256}), flush=True)
        return
    config = load_config(Path("E:/TrackSync/experiments/review-037"))
    old = read_json(Path("data/spike-017/manifest.json"))
    forbidden = {v.video_id for v in config.videos} | {v["videoId"] for v in old["videos"]}
    catalog = list(config.catalog)
    plan = json.loads((SOURCE_042 / "reference-plan.json").read_text(encoding="utf-8"))
    for row in plan:
        metadata = row["provider_metadata"]
        catalog.append(
            CatalogEntry(
                song_id=row["reviewed_song_id"],
                title=metadata["trackName"],
                artist=metadata["artistName"],
                itunes_track_id=metadata["trackId"],
                duration_seconds=metadata["trackTimeMillis"] / 1000,
                origin=CatalogOrigin.STREAM,
            )
        )
    assert len(catalog) == len({s.song_id for s in catalog}) == 405
    reference_hashes = {}
    for model in ("clews", "cqtnet"):
        path = SOURCE_042 / "references" / model / "expanded.npz"
        with np.load(path, allow_pickle=False) as reference:
            assert set(reference["ids"].tolist()) == {s.song_id for s in catalog}
        reference_hashes[model] = sha(path)
    videos: list[PacketVideo] = []
    chapters: list[ReviewChapter] = []
    selection = []
    sources = {}
    output.mkdir(parents=True, exist_ok=True)
    private = output / "private"
    private.mkdir(exist_ok=True)
    for role, path in (("calibration", calibration), ("test", test)):
        video = PublicVideo.model_validate_json(path.read_text(encoding="utf-8"))
        raw = read_json(path)
        assert video.id not in forbidden and raw["channel_id"] == "UCNeOSEW0pgQE0Pr6IbjI63A"
        assert not videos or video.id != videos[0].video_id
        assert re.fullmatch(r"[A-Za-z0-9_-]{11}", video.id)
        assert raw["duration"] > 20 and "노래방" in video.title
        sources[role] = sha(path)
        shutil.copy2(path, private / f"{role}-metadata.json")
        videos.append(
            PacketVideo(
                video_id=video.id,
                title=video.title,
                url=f"https://www.youtube.com/watch?v={video.id}",
                assigned_split=role,
            )
        )
        enriched = [
            (i, c)
            for i, c in enumerate(video.chapters)
            if c.end_time - c.start_time >= 60 and re.search(r"노래\s*\||🎤", c.title)
        ]
        enriched.sort(key=lambda pair: hashlib.sha256(f"44:{video.id}:{pair[0]}".encode()).hexdigest())
        assert len(enriched) >= 4
        clips = []
        for index, chapter in enriched[:4]:
            token = hashlib.sha256(f"44:offset:{video.id}:{index}".encode()).digest()
            fraction = int.from_bytes(token[:8], "big") / (2**64 - 1)
            start = round(chapter.start_time + fraction * (chapter.end_time - chapter.start_time - 20), 3)
            clips.append((start, start + 20, "metadata_enriched", index))
        for seed in range(44, 144):
            audit = audit_windows(video.id, raw["duration"], seed=seed, count=2, length=20)
            proposed = [(round(w.start, 3), round(w.start, 3) + 20, "uniform", None) for w in audit]
            if all(not (a < d and b > c) for a, b, _, _ in proposed for c, d, _, _ in clips):
                clips.extend(proposed)
                break
        assert len(clips) == 6
        for index, (start, end, stratum, original_chapter) in enumerate(sorted(clips)):
            assert 0 <= start < end <= raw["duration"]
            chapters.append(
                ReviewChapter(
                    video_id=video.id,
                    chapter_index=index,
                    start=start,
                    end=end,
                    title=f"짧은 청취 {len(chapters) + 1:02d}",
                )
            )
            selection.append(
                {
                    "video_id": video.id,
                    "chapter_index": index,
                    "stratum": stratum,
                    "source_chapter_index": original_chapter,
                    "uniform_seed": seed,
                }
            )
    for video in videos:
        clips = [c for c in chapters if c.video_id == video.video_id]
        assert all(b.start >= a.end for a, b in zip(clips, clips[1:], strict=False))
    for index, path in enumerate(discoveries):
        shutil.copy2(path, private / f"discovery-{index}.json")
    payload = PacketPayload(
        synthetic=False, sources=sources, videos=videos, chapters=chapters, catalog=catalog
    )
    packet = ReviewPacket(packet_sha256=payload_sha(payload), payload=payload)
    write_json(output / "review-data.json", packet.model_dump(mode="json"))
    protocol = {
        "created_at": datetime.now(UTC).isoformat(),
        "role": "blind_pilot_collection_pending",
        "recognition_scored": False,
        "audio_downloaded": False,
        "human_labels_present": False,
        "window_seconds": 20,
        "windows_per_video": 6,
        "listening_seconds": 240,
        "seed": 44,
        "video_splits": {v.video_id: v.assigned_split for v in videos},
        "reference_songs": 405,
        "reference_sha256": reference_hashes,
        "excluded_video_ids": sorted(forbidden),
        "selection": selection,
        "selection_basis": "public chapters; no model score access",
        "discovery_policy": "latest 35 public videos; first two unseen explicit karaoke-title broadcasts",
        "yt_dlp_version": importlib.metadata.version("yt-dlp"),
        "sampling_is_population_representative": False,
        "metadata_titles_are_gold": False,
        "reviewed_scope": "entire_displayed_20s_or_uncertain",
        "official_primary_distance": "raw_squared_euclidean_divided_by_dimension",
        "secondary_distance": "l2_normalized_cosine",
        "raw_vectors_and_norms_must_be_preserved": True,
        "cosine_threshold_reused_for_raw": False,
        "test_access": "after_calibration_configuration_lock_once",
        "service_acceptance": "not_established_by_this_pilot",
        "segmentation_boundary_gold": False,
    }
    write_json(output / "protocol.json", protocol)
    shutil.copy2(__file__, private / "blind_044.py")
    files = {p.relative_to(output).as_posix(): sha(p) for p in sorted(private.rglob("*")) if p.is_file()}
    files |= {name: sha(output / name) for name in ("review-data.json", "protocol.json")}
    write_json(
        output / "packet-manifest.json",
        {"packet_sha256": packet.packet_sha256, "synthetic": False, "files": files},
    )
    verify_packet(output)
    print(
        json.dumps(
            {
                "packet_sha256": packet.packet_sha256,
                "windows": len(chapters),
                "listening_seconds": 240,
                "catalog": len(catalog),
                "labels": 0,
            }
        ),
        flush=True,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stage", choices=["packet"], required=True)
    parser.add_argument("--calibration", type=Path, required=True)
    parser.add_argument("--test", type=Path, required=True)
    parser.add_argument("--output", type=Path, default=DEFAULT_ROOT)
    parser.add_argument("--discovery", type=Path, action="append", default=[])
    options = parser.parse_args()
    make_packet(options.calibration, options.test, options.output, options.discovery)
