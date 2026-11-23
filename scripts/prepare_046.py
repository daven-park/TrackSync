"""Collect score-blind public metadata and freeze catalog-enriched listening proposals."""

from __future__ import annotations

import argparse
import hashlib
import importlib.metadata
import json
import re
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from pathlib import Path

from assist_037 import write_json
from blind_044 import verify_packet
from diagnose_042 import read_json, sha
from pydantic import JsonValue
from review_036 import PacketPayload, PacketVideo, PublicVideo, ReviewPacket, payload_sha

from setlister.pipeline.assisted_review import audit_windows
from setlister.pipeline.catalog_sampling import catalog_chapter_hints
from setlister.pipeline.label_review import ReviewChapter, ReviewDocument, validate_review

DEFAULT_ROOT = Path("E:/TrackSync/experiments/review-046")
SOURCE = Path("E:/TrackSync/experiments/review-045")
CHANNEL = "UCNeOSEW0pgQE0Pr6IbjI63A"
KEYWORDS = r"노래방|콘서트|노래|신청곡|팝송|커버|카라오케"
CODE = [Path(__file__).resolve(), Path("src/setlister/pipeline/catalog_sampling.py").resolve()]
FALLBACK_QUERIES = (
    "고세구 노래방 다시보기 풀버전",
    "아이네 노래방 다시보기 풀버전",
    "징버거 노래방 다시보기 풀버전",
)


def validate_discovery(root: Path) -> dict[str, JsonValue]:
    manifest = read_json(root / "discovery-manifest.json")
    for name, checksum in manifest["files"].items():
        assert sha(root / name) == checksum, f"discovery changed: {name}"
    for name, checksum in manifest["external"].items():
        assert sha(Path(name)) == checksum, f"discovery code/source changed: {name}"
    return manifest


def discover(root: Path) -> None:
    if (root / "discovery-manifest.json").exists():
        validate_discovery(root)
        print(json.dumps({"discovery_reused": True, "recognition_scored": False}), flush=True)
        return
    private = root / "private"
    assert not private.exists(), "partial discovery exists; preserve it and use a new attempt root"
    private.mkdir(parents=True)
    paths = [
        Path("data/spike-017/manifest.json").resolve(),
        Path("E:/TrackSync/experiments/review-037/config.json"),
        Path("E:/TrackSync/experiments/review-044/review-data.json"),
        SOURCE / "inputs/packet.json",
        SOURCE / "reference-manifest.json",
    ]
    forbidden = {v["videoId"] for v in read_json(paths[0])["videos"]}
    forbidden |= {v["video_id"] for v in read_json(paths[1])["videos"]}
    forbidden |= {v["video_id"] for v in read_json(paths[2])["payload"]["videos"]}
    command = [sys.executable, "-m", "yt_dlp", "--skip-download", "--socket-timeout", "20", "--retries", "1"]
    started = datetime.now(UTC).isoformat()
    listing = subprocess.run(
        command
        + [
            "--flat-playlist",
            "--playlist-end",
            "360",
            "--dump-single-json",
            f"https://www.youtube.com/channel/{CHANNEL}/videos",
        ],
        capture_output=True,
        timeout=90,
        check=True,
    )
    (private / "discovery-response.json").write_bytes(listing.stdout)
    (private / "discovery-stderr.log").write_bytes(listing.stderr)
    entries = json.loads(listing.stdout)["entries"][:360]
    candidates = [
        {"index": i + 1, "video_id": v["id"], "title": v["title"]}
        for i, v in enumerate(entries)
        if v["id"] not in forbidden and re.search(KEYWORDS, v["title"])
    ][:24]

    def fetch(candidate: dict[str, JsonValue]) -> dict[str, JsonValue]:
        identity = str(candidate["video_id"])
        url = f"https://www.youtube.com/watch?v={identity}"
        try:
            response = subprocess.run(
                command
                + [
                    "--no-playlist",
                    "--js-runtimes",
                    "node",
                    "--print",
                    "%(.{id,title,webpage_url,duration,chapters,channel_id,upload_date})j",
                    url,
                ],
                capture_output=True,
                timeout=45,
                check=True,
            )
            name = f"private/{identity}-metadata.json"
            (root / name).write_bytes(response.stdout)
            (private / f"{identity}-stderr.log").write_bytes(response.stderr)
            metadata = json.loads(response.stdout)
            assert metadata["id"] == identity and metadata["channel_id"] == CHANNEL
            return {
                **candidate,
                "status": "ok",
                "metadata": name,
                "source_url": url,
                "retrieved_at": datetime.now(UTC).isoformat(),
            }
        except (subprocess.SubprocessError, ValueError, AssertionError, KeyError) as error:
            return {
                **candidate,
                "status": "failed",
                "error": str(error),
                "source_url": url,
                "retrieved_at": datetime.now(UTC).isoformat(),
            }

    with ThreadPoolExecutor(max_workers=3) as workers:
        outcomes = list(workers.map(fetch, candidates))
    write_json(
        private / "discovery.json",
        {
            "started_at": started,
            "completed_at": datetime.now(UTC).isoformat(),
            "channel": CHANNEL,
            "playlist_limit": 360,
            "music_title_limit": 24,
            "title_pattern": KEYWORDS,
            "excluded_video_ids": sorted(forbidden),
            "outcomes": outcomes,
            "yt_dlp_version": importlib.metadata.version("yt-dlp"),
            "recognition_scored": False,
            "source_audio_downloaded": False,
            "metadata_is_gold": False,
        },
    )
    for path in CODE:
        shutil.copy2(path, private / path.name)
    write_json(
        root / "discovery-manifest.json",
        {
            "files": {
                p.relative_to(root).as_posix(): sha(p) for p in sorted(private.rglob("*")) if p.is_file()
            },
            "external": {str(p): sha(p) for p in paths + CODE},
        },
    )
    validate_discovery(root)
    print(
        json.dumps(
            {
                "investigated": len(outcomes),
                "failed": sum(r["status"] != "ok" for r in outcomes),
                "recognition_scored": False,
            }
        ),
        flush=True,
    )


def fallback(root: Path, parent: Path) -> None:
    if (root / "discovery-manifest.json").exists():
        validate_discovery(root)
        print(json.dumps({"fallback_reused": True, "recognition_scored": False}), flush=True)
        return
    manifest = read_json(parent / "discovery-manifest.json")
    for name, checksum in manifest["files"].items():
        assert sha(parent / name) == checksum, f"prior response changed: {name}"
    assert not (parent / "packet-manifest.json").exists(), "fallback requires insufficient collection"
    assert sum(bool(row.get("eligible")) for row in read_json(parent / "private/eligibility.json")) < 2
    assert not root.exists(), "partial fallback exists; preserve it and use a new attempt root"
    root.mkdir(parents=True)
    shutil.copytree(parent, root / "prior-attempt")
    shutil.copytree(parent / "private", root / "private", ignore=shutil.ignore_patterns("eligibility.json"))
    private = root / "private"
    prior = read_json(private / "discovery.json")
    excluded = set(prior["excluded_video_ids"]) | {r["video_id"] for r in prior["outcomes"]}
    command = [sys.executable, "-m", "yt_dlp", "--skip-download", "--socket-timeout", "20", "--retries", "1"]

    def search(query: str) -> dict[str, JsonValue]:
        index = FALLBACK_QUERIES.index(query)
        try:
            response = subprocess.run(
                command + ["--flat-playlist", "--dump-single-json", f"ytsearch8:{query}"],
                capture_output=True,
                timeout=90,
                check=True,
            )
            (private / f"fallback-search-{index}.json").write_bytes(response.stdout)
            (private / f"fallback-search-{index}-stderr.log").write_bytes(response.stderr)
            return {
                "query": query,
                "status": "ok",
                "entries": json.loads(response.stdout)["entries"][:8],
                "retrieved_at": datetime.now(UTC).isoformat(),
            }
        except (subprocess.SubprocessError, ValueError, KeyError) as error:
            return {"query": query, "status": "failed", "error": str(error), "entries": []}

    with ThreadPoolExecutor(max_workers=3) as workers:
        searches = list(workers.map(search, FALLBACK_QUERIES))
    candidates = []
    for index, result in enumerate(searches):
        for entry in result["entries"]:
            identity = entry["id"]
            if re.fullmatch(r"[A-Za-z0-9_-]{11}", identity) and identity not in excluded:
                candidates.append({"video_id": identity, "search_index": index, "title": entry["title"]})
                excluded.add(identity)

    def fetch(candidate: dict[str, JsonValue]) -> dict[str, JsonValue]:
        identity = str(candidate["video_id"])
        url = f"https://www.youtube.com/watch?v={identity}"
        try:
            response = subprocess.run(
                command
                + [
                    "--no-playlist",
                    "--js-runtimes",
                    "node",
                    "--print",
                    "%(.{id,title,webpage_url,duration,chapters,channel_id,upload_date})j",
                    url,
                ],
                capture_output=True,
                timeout=45,
                check=True,
            )
            name = f"private/{identity}-metadata.json"
            (root / name).write_bytes(response.stdout)
            (private / f"{identity}-stderr.log").write_bytes(response.stderr)
            raw = json.loads(response.stdout)
            assert raw["id"] == identity
            return {
                **candidate,
                "source_url": url,
                "metadata": name,
                "status": "excluded_original_channel" if raw["channel_id"] == CHANNEL else "ok",
                "retrieved_at": datetime.now(UTC).isoformat(),
            }
        except (subprocess.SubprocessError, ValueError, AssertionError, KeyError) as error:
            return {
                **candidate,
                "status": "failed",
                "error": str(error),
                "source_url": url,
                "retrieved_at": datetime.now(UTC).isoformat(),
            }

    with ThreadPoolExecutor(max_workers=3) as workers:
        outcomes = list(workers.map(fetch, candidates))
    write_json(
        private / "discovery.json",
        {
            **prior,
            "fallback_searches": searches,
            "fallback_completed_at": datetime.now(UTC).isoformat(),
            "outcomes": prior["outcomes"] + outcomes,
            "prior_attempt": str(parent),
            "prior_attempt_manifest_sha256": sha(parent / "discovery-manifest.json"),
            "selection_is_exploratory_metadata_enrichment": True,
        },
    )
    for path in CODE:
        shutil.copy2(path, private / path.name)
    external = {name: checksum for name, checksum in manifest["external"].items() if Path(name) not in CODE}
    external |= {
        str(p): sha(p)
        for p in CODE + [parent / "discovery-manifest.json", parent / "private/eligibility.json"]
    }
    write_json(
        root / "discovery-manifest.json",
        {
            "files": {p.relative_to(root).as_posix(): sha(p) for p in sorted(root.rglob("*")) if p.is_file()},
            "external": external,
        },
    )
    validate_discovery(root)
    print(
        json.dumps(
            {
                "fallback_queries": len(searches),
                "fallback_candidates": len(outcomes),
                "fallback_failed": sum(r["status"] == "failed" for r in outcomes),
                "recognition_scored": False,
            }
        ),
        flush=True,
    )


def adopt_for_test(root: Path, parent: Path) -> None:
    if (root / "discovery-manifest.json").exists():
        validate_discovery(root)
        return
    manifest = read_json(parent / "discovery-manifest.json")
    for name, checksum in manifest["files"].items():
        assert sha(parent / name) == checksum, f"prior response changed: {name}"
    assert not (parent / "packet-manifest.json").exists()
    assert not root.exists(), "partial adoption exists; preserve it and use a new attempt root"
    root.mkdir(parents=True)
    shutil.copytree(parent, root / "prior-attempt")
    shutil.copytree(parent / "private", root / "private", ignore=shutil.ignore_patterns("eligibility.json"))
    for path in CODE:
        shutil.copy2(path, root / "private" / path.name)
    external = {name: checksum for name, checksum in manifest["external"].items() if Path(name) not in CODE}
    external |= {str(p): sha(p) for p in CODE + [parent / "discovery-manifest.json"]}
    write_json(
        root / "discovery-manifest.json",
        {
            "files": {p.relative_to(root).as_posix(): sha(p) for p in sorted(root.rglob("*")) if p.is_file()},
            "external": external,
        },
    )
    validate_discovery(root)


def make_packet(root: Path, *, reuse_calibration: bool = False) -> None:
    validate_discovery(root)
    if (root / "packet-manifest.json").exists():
        packet = verify_packet(root)
        print(json.dumps({"reused": True, "packet_sha256": packet.packet_sha256}), flush=True)
        return
    source = ReviewPacket.model_validate_json((SOURCE / "inputs/packet.json").read_text(encoding="utf-8"))
    assert source.packet_sha256 == payload_sha(source.payload) and len(source.payload.catalog) == 405
    discovery = read_json(root / "private/discovery.json")
    eligible, audit = [], []
    for outcome in discovery["outcomes"]:
        if outcome["status"] != "ok":
            audit.append({**outcome, "eligible": False})
            continue
        path = root / outcome["metadata"]
        raw = read_json(path)
        video = PublicVideo.model_validate({**raw, "chapters": raw.get("chapters") or []})
        chapters = [
            ReviewChapter(
                video_id=video.id, chapter_index=i, start=c.start_time, end=c.end_time, title=c.title
            )
            for i, c in enumerate(video.chapters)
        ]
        hints = catalog_chapter_hints(chapters, source.payload.catalog, allow_unmarked=True)
        audit.append(
            {
                "video_id": video.id,
                "hint_count": len(hints),
                "eligible": len(hints) >= 3,
                "hints": [h.model_dump(mode="json") for h in hints],
            }
        )
        if len(hints) >= 3:
            eligible.append((video, raw, hints))
    write_json(root / "private/eligibility.json", audit)
    roles = ("test",) if reuse_calibration else ("calibration", "test")
    assert len(eligible) >= len(roles), "not enough new broadcasts with three distinct strict catalog hints"
    videos, chapters, selection, sources = [], [], [], {}
    lineage = None
    if reuse_calibration:
        path = SOURCE / "inputs/calibration.json"
        original = ReviewDocument.model_validate_json(path.read_text(encoding="utf-8"))
        cal_ids = {v.video_id for v in source.payload.videos if v.assigned_split == "calibration"}
        cal_chapters = [c for c in source.payload.chapters if c.video_id in cal_ids]
        assert len(cal_chapters) == 6
        review_digest = validate_review(
            original, source.packet_sha256, cal_chapters, {s.song_id for s in source.payload.catalog}
        )
        assert sha(path) == read_json(SOURCE / "manifest.json")["files"]["inputs/calibration.json"]
        shutil.copy2(path, root / "private/reused-calibration.json")
        sources["reused_calibration"] = sha(path)
        lineage = {
            "source_spec": "045",
            "role": "reused_calibration_development",
            "already_scored": True,
            "eligible_for_independent_test": False,
            "original_packet_sha256": original.packet_sha256,
            "review_sha256": review_digest,
            "review_file_sha256": sha(path),
            "source_review": str(path),
            "windows": 6,
            "calibration_results": str(SOURCE / "calibration-results.json"),
            "calibration_results_sha256": sha(SOURCE / "calibration-results.json"),
            "previous_calibration_failed": "overlap/reject_all",
            "previous_configuration_is_not_the_new_test_lock": True,
        }
        write_json(root / "private/calibration-lineage.json", lineage)
    for role, (video, raw, hints) in zip(roles, eligible[: len(roles)], strict=True):
        if reuse_calibration:
            assert video.id not in cal_ids, "new test overlaps reused calibration"
        videos.append(
            PacketVideo(video_id=video.id, title=video.title, url=video.webpage_url, assigned_split=role)
        )
        sources[role] = sha(root / f"private/{video.id}-metadata.json")
        hints.sort(
            key=lambda h: hashlib.sha256(f"46:{video.id}:{h.source_chapter_index}".encode()).hexdigest()
        )
        clips = []
        for hint in hints[:3]:
            start = round((hint.start + hint.end) / 2 - 10, 3)
            clips.append((start, start + 20, "catalog_metadata_enriched", hint.model_dump(mode="json")))
        for seed in range(46, 146):
            windows = audit_windows(video.id, raw["duration"], seed=seed, count=2, length=20)
            proposed = [(round(w.start, 3), round(w.start, 3) + 20, "uniform", None) for w in windows]
            if all(not (a < d and b > c) for a, b, _, _ in proposed for c, d, _, _ in clips) and not (
                proposed[0][0] < proposed[1][1] and proposed[0][1] > proposed[1][0]
            ):
                clips.extend(proposed)
                break
        assert len(clips) == 5, "could not select nonoverlapping audit windows"
        for index, (start, end, stratum, hint) in enumerate(sorted(clips)):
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
                    "source_hint": hint,
                    "uniform_seed": seed,
                }
            )
        ordered = sorted((c.start, c.end) for c in chapters if c.video_id == video.id)
        assert all(b[0] >= a[1] for a, b in zip(ordered, ordered[1:], strict=False))
    payload = PacketPayload(
        synthetic=False, sources=sources, videos=videos, chapters=chapters, catalog=source.payload.catalog
    )
    packet = ReviewPacket(packet_sha256=payload_sha(payload), payload=payload)
    write_json(root / "review-data.json", packet.model_dump(mode="json"))
    write_json(root / "private/selection.json", selection)
    write_json(
        root / "protocol.json",
        {
            "created_at": datetime.now(UTC).isoformat(),
            "source_spec": "046",
            "role": "blind_positive_collection_pending",
            "selection_basis": "strict public title/artist metadata hints; no scores",
            "recognition_scored": False,
            "audio_downloaded": False,
            "human_labels_present": False,
            "window_seconds": 20,
            "windows_per_video": 5,
            "listening_seconds": 20 * len(chapters),
            "human_labels_scope": "new_review_packet_only",
            "reused_calibration": lineage,
            "reference_songs": 405,
            "reference_manifest_sha256": sha(SOURCE / "reference-manifest.json"),
            "source_packet_sha256": source.packet_sha256,
            "source_packet_file_sha256": sha(SOURCE / "inputs/packet.json"),
            "discovery_manifest_sha256": sha(root / "discovery-manifest.json"),
            "video_splits": {v.video_id: v.assigned_split for v in videos},
            "hint_is_gold": False,
            "sampling_is_population_representative": False,
            "known_count_guaranteed": False,
            "service_approved": False,
            "test_access": "after_calibration_configuration_lock_once",
            "same_songs_across_videos_allowed": "closed-set known-song retrieval; separate broadcasts",
            "independent_recordings_audited_acoustically": False,
        },
    )
    files = [p for p in (root / "private").rglob("*") if p.is_file()]
    files += [p for p in (root / "prior-attempt").rglob("*") if p.is_file()]
    files += [root / name for name in ("review-data.json", "protocol.json", "discovery-manifest.json")]
    write_json(
        root / "packet-manifest.json",
        {
            "packet_sha256": packet.packet_sha256,
            "synthetic": False,
            "files": {p.relative_to(root).as_posix(): sha(p) for p in sorted(files)},
        },
    )
    verify_packet(root)
    print(
        json.dumps(
            {
                "packet_sha256": packet.packet_sha256,
                "windows": len(chapters),
                "listening_seconds": 20 * len(chapters),
                "reference_songs": 405,
                "human_labels": 0,
                "recognition_scored": False,
            }
        ),
        flush=True,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=DEFAULT_ROOT)
    parser.add_argument("--stage", choices=["discover", "fallback", "packet", "test-packet"], required=True)
    parser.add_argument("--parent", type=Path, default=DEFAULT_ROOT.with_name("review-046-attempt-2"))
    options = parser.parse_args()
    if options.stage == "discover":
        discover(options.root)
    elif options.stage == "fallback":
        fallback(options.root, options.parent)
    elif options.stage == "test-packet":
        adopt_for_test(options.root, options.parent)
        make_packet(options.root, reuse_calibration=True)
    else:
        make_packet(options.root)
