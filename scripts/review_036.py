"""Create blind listening packets and seal explicitly declared human review evidence."""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, JsonValue

from setlister.catalog.models import CatalogEntry
from setlister.catalog.seed_catalog import load_catalog
from setlister.pipeline.experiment_tracking import Sha256
from setlister.pipeline.label_review import ReviewChapter

ROOT = Path(__file__).resolve().parent.parent


class CandidateVideo(BaseModel):
    model_config = ConfigDict(extra="ignore", frozen=True)

    video_id: str
    snapshot: str
    sha256: Sha256
    proposed_role: Literal["calibration_proposal", "test_proposal", "test_negative_proposal"]
    review_status: Literal["unreviewed"]
    chapter_count: int


class CandidateManifest(BaseModel):
    model_config = ConfigDict(extra="ignore", frozen=True)

    score_accessed: Literal[False]
    source_audio_downloaded: Literal[False]
    videos: list[CandidateVideo]


class PublicChapter(BaseModel):
    start_time: float
    end_time: float
    title: str


class PublicVideo(BaseModel):
    model_config = ConfigDict(extra="ignore", frozen=True)

    id: str
    title: str
    webpage_url: str
    chapters: list[PublicChapter]


class PacketVideo(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    video_id: str
    title: str
    url: str
    assigned_split: Literal["calibration", "test"]


class PacketPayload(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    schema_version: Literal[1] = 1
    synthetic: bool
    sources: dict[str, Sha256]
    videos: list[PacketVideo]
    chapters: list[ReviewChapter]
    catalog: list[CatalogEntry]


class ReviewPacket(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    packet_sha256: Sha256
    payload: PacketPayload


def file_sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def payload_sha(payload: PacketPayload) -> str:
    canonical = json.dumps(
        payload.model_dump(mode="json"), sort_keys=True, ensure_ascii=False, separators=(",", ":")
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def write_json(path: Path, value: JsonValue) -> None:
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")


def make_packet(candidates: Path, catalog: Path, output: Path, synthetic: bool) -> ReviewPacket:
    manifest_path = candidates / "manifest.json"
    manifest = CandidateManifest.model_validate_json(manifest_path.read_text(encoding="utf-8"))
    sources = {"candidate_manifest": file_sha(manifest_path), "catalog": file_sha(catalog)}
    videos: list[PacketVideo] = []
    chapters: list[ReviewChapter] = []
    for video in manifest.videos:
        path = candidates / video.snapshot
        if path.resolve().parent != candidates.resolve() or path.name.casefold().startswith(".env"):
            raise ValueError("invalid public metadata path")
        assert file_sha(path) == video.sha256
        metadata = PublicVideo.model_validate_json(path.read_text(encoding="utf-8"))
        assert metadata.id == video.video_id and len(metadata.chapters) == video.chapter_count
        sources[video.video_id] = video.sha256
        videos.append(
            PacketVideo(
                video_id=video.video_id,
                title=metadata.title,
                url=metadata.webpage_url,
                assigned_split="calibration" if video.proposed_role == "calibration_proposal" else "test",
            )
        )
        for index, chapter in enumerate(metadata.chapters):
            assert chapter.end_time > chapter.start_time
            chapters.append(
                ReviewChapter(
                    video_id=video.video_id,
                    chapter_index=index,
                    start=chapter.start_time,
                    end=chapter.end_time,
                    title=chapter.title,
                )
            )
    entries = load_catalog(catalog)
    assert len({(row.video_id, row.chapter_index) for row in chapters}) == len(chapters)
    assert len({video.video_id for video in videos}) == len(videos)
    if not synthetic:
        old = json.loads((ROOT / "data/spike-017/manifest.json").read_text(encoding="utf-8"))
        assert not ({video.video_id for video in videos} & {row["videoId"] for row in old["videos"]})
        assert len(videos) == 3 and len(chapters) == 62 and len(entries) == 400
    payload = PacketPayload(
        synthetic=synthetic, sources=sources, videos=videos, chapters=chapters, catalog=entries
    )
    packet = ReviewPacket(packet_sha256=payload_sha(payload), payload=payload)
    output.mkdir(parents=True, exist_ok=True)
    destination = output / "review-data.json"
    if destination.exists():
        previous = ReviewPacket.model_validate_json(destination.read_text(encoding="utf-8"))
        if previous != packet:
            raise ValueError("review packet already exists with different inputs; use a new output directory")
    write_json(destination, packet.model_dump(mode="json"))
    shutil.copyfile(Path(__file__).with_suffix(".html"), output / "index.html")
    print(
        json.dumps(
            {
                "packet_sha256": packet.packet_sha256,
                "chapters": len(chapters),
                "catalog": len(entries),
                "synthetic": synthetic,
                "output": str(output),
            }
        )
    )
    return packet


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stage", choices=("packet",), required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--candidates", type=Path, default=ROOT / "docs/experiments/candidates")
    parser.add_argument("--catalog", type=Path, default=ROOT / "data/catalog.csv")
    parser.add_argument("--synthetic", action="store_true")
    options = parser.parse_args()
    make_packet(
        options.candidates.resolve(), options.catalog.resolve(), options.output.resolve(), options.synthetic
    )


if __name__ == "__main__":
    main()
