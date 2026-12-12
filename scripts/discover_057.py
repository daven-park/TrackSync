"""Archive score-free public chapter broadcasts by explicitly different performer names."""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
import uuid
from datetime import UTC, datetime
from pathlib import Path

from audit_049 import Document, read, sha, write_once

ROOT = Path("E:/TrackSync/experiments/discovery-057")
QUERIES = (
    ("고세구", "고세구 노래방 다시보기 타임라인"),
    ("아이네", "아이네 노래뱅 다시보기 타임라인"),
    ("징버거", "징버거 노래방 풀버전 타임라인"),
    ("고세구", "고세구 노래뱅 풀버전"),
    ("아이네", "아이네 노래방 타임라인"),
    ("징버거", "징버거 노래뱅 타임라인"),
    ("고세구", "고세구 다시보기 노래뱅"),
    ("아이네", "아이네 노래뱅 다시보기"),
    ("징버거", "징버거 다시보기 노래방"),
)


def fetch(root: Path, target: str, search: bool, comments: bool = False) -> Document:
    directory = root / "receipts"
    directory.mkdir(parents=True, exist_ok=True)
    args = [
        sys.executable,
        "-m",
        "yt_dlp",
        "--ignore-config",
        "--no-cache-dir",
        "--skip-download",
        "--dump-single-json",
        "--socket-timeout",
        "10",
        "--retries",
        "0",
        "--extractor-retries",
        "0",
    ]
    args += (
        ["--flat-playlist"]
        if search
        else [
            "--no-playlist",
            "--no-check-formats",
            "--ignore-no-formats-error",
            "--extractor-args",
            "youtube:skip=hls,dash" + (";comment_sort=top;max_comments=20,20,0,0" if comments else ""),
        ]
    )
    if comments and not search:
        args += ["--write-comments", "--no-write-info-json"]
    result = subprocess.run([*args, target], capture_output=True, timeout=40, check=False)
    checksum = hashlib.sha256(result.stdout).hexdigest()
    path = directory / (checksum + ".json")
    if not path.exists():
        path.write_bytes(result.stdout)
    else:
        assert sha(path) == checksum
    receipt = {
        "target": target,
        "metadata_only": True,
        "retrieved_at": datetime.now(UTC).isoformat(),
        "response_sha256": checksum,
        "exit_code": result.returncode,
        "stderr": result.stderr.decode("utf-8", errors="replace"),
    }
    write_once(directory / ("request-" + uuid.uuid4().hex + ".json"), receipt)
    assert result.returncode == 0, receipt["stderr"]
    return read(path)


def discover(query_index: int, root: Path = ROOT, limit: int = 8) -> None:
    assert 0 <= query_index < len(QUERIES) and 1 <= limit <= 8
    performer, query = QUERIES[query_index]
    listing = root / f"search-{query_index}.json"
    if listing.exists():
        data = read(listing)
    else:
        data = fetch(root, "ytsearch8:" + query, True)
        write_once(listing, data)
    selected = []
    for candidate in data["entries"][:limit]:
        title = candidate.get("title", "")
        identity_text = (
            title + " " + str(candidate.get("uploader", "")) + " " + str(candidate.get("channel", ""))
        )
        if performer not in identity_text or any(
            word in title for word in ("모음", "모아보기", "가요대전", "합동", "킬링보이스")
        ):
            continue
        if (candidate.get("duration") or 0) < 1200 or not any(word in title for word in ("노래", "다시보기")):
            continue
        identity = candidate["id"]
        path = root / "candidates" / (identity + ".json")
        path.parent.mkdir(exist_ok=True)
        try:
            if path.exists():
                metadata = read(path)
            else:
                metadata = fetch(root, "https://www.youtube.com/watch?v=" + identity, False, comments=True)
                write_once(path, metadata)
            assert metadata["id"] == identity
            evidence = {
                "video_id": identity,
                "performer_id": performer,
                "basis": "explicit_public_title",
                "query_index": query_index,
                "metadata_sha256": sha(path),
                "performer_voice_verified": False,
            }
            evidence_path = root / "performers" / (identity + ".json")
            evidence_path.parent.mkdir(exist_ok=True)
            if not evidence_path.exists():
                write_once(evidence_path, evidence)
            selected.append(
                {
                    "video_id": identity,
                    "title": metadata.get("title"),
                    "channel": metadata.get("channel"),
                    "channel_id": metadata.get("channel_id"),
                    "duration": metadata.get("duration"),
                    "chapters": len(metadata.get("chapters") or []),
                }
            )
            print(json.dumps(selected[-1], ensure_ascii=False), flush=True)
        except (AssertionError, ValueError, OSError, subprocess.SubprocessError) as error:
            errors = root / "errors"
            errors.mkdir(exist_ok=True)
            write_once(
                errors / (identity + "-" + uuid.uuid4().hex + ".json"),
                {
                    "video_id": identity,
                    "error": str(error),
                    "type": type(error).__name__,
                    "metadata_only": True,
                    "query_index": query_index,
                },
            )
    print(
        json.dumps({"query_index": query_index, "metadata_candidates": len(selected), "new_inferences": 0}),
        flush=True,
    )


def direct(video_id: str, performer: str, root: Path = ROOT) -> None:
    assert performer in {row[0] for row in QUERIES}
    metadata = fetch(root, "https://www.youtube.com/watch?v=" + video_id, False, comments=True)
    assert metadata["id"] == video_id
    assert performer in metadata["title"] + " " + metadata.get("channel", "")
    path = root / "candidates" / (video_id + "-comments.json")
    path.parent.mkdir(exist_ok=True)
    write_once(path, metadata)
    evidence = root / "performers" / (video_id + "-comments.json")
    evidence.parent.mkdir(exist_ok=True)
    write_once(
        evidence,
        {
            "video_id": video_id,
            "performer_id": performer,
            "basis": "explicit_public_title_or_channel",
            "metadata_sha256": sha(path),
            "performer_voice_verified": False,
        },
    )
    print(
        json.dumps(
            {
                "video_id": video_id,
                "title": metadata["title"],
                "duration": metadata.get("duration"),
                "comments": len(metadata.get("comments") or []),
            },
            ensure_ascii=False,
        )
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--query-index", type=int)
    parser.add_argument("--video-id")
    parser.add_argument("--performer")
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--limit", type=int, default=8)
    args = parser.parse_args()
    if args.video_id:
        direct(args.video_id, args.performer, args.root)
    else:
        discover(args.query_index, args.root, args.limit)
