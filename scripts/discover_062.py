"""Archive public timeline broadcasts without consulting catalog titles or predictions."""

from __future__ import annotations

import argparse
import json
import math
import re
import subprocess
import time
from pathlib import Path

from audit_049 import Document, read, write_once
from discover_057 import fetch
from prepare_058 import sha

ROOT = Path("E:/TrackSync/experiments/discovery-062")
HOSTS = ("징버거", "릴파", "주르르", "비챤", "아야츠노유니", "아이리칸나", "아카네리제", "네네코마시로")


def sections(data: Document) -> list[tuple[float, float]]:
    duration = float(data["duration"])
    assert math.isfinite(duration) and duration > 0
    chapters = data.get("chapters") or []
    if len(chapters) >= 3:
        return sorted(
            {
                (float(row["start_time"]), min(float(row["end_time"]), duration))
                for row in chapters
                if 0 <= row["start_time"] < row["end_time"] <= duration
            }
        )
    texts = [data.get("description") or ""] + [row.get("text") or "" for row in data.get("comments") or []]
    timelines: list[list[float]] = []
    for text in texts:
        stamps = set()
        for line in text.splitlines():
            match = re.match(r"^\s*(?:[-•\[【]\s*)?(\d{1,3}:\d{2}(?::\d{2})?)\b", line)
            if not match:
                continue
            parts = [int(part) for part in match[1].split(":")]
            if parts[-1] >= 60 or (len(parts) == 3 and parts[-2] >= 60):
                continue
            start = float(sum(part * 60**i for i, part in enumerate(reversed(parts))))
            if start < duration:
                stamps.add(start)
        timelines.append(sorted(stamps))
    stamps = max(timelines, key=len, default=[])
    if len(stamps) < 3:
        return []
    return list(zip(stamps, [*stamps[1:], duration], strict=True))


def eligible(data: Document, host: str, excluded: set[str], channels: set[str]) -> bool:
    title = data.get("title") or ""
    identity = title + " " + str(data.get("channel", ""))
    return bool(
        host in identity
        and data.get("id") not in excluded
        and data.get("channel_id")
        and data["channel_id"] not in channels
        and (data.get("duration") or 0) >= 1200
        and not data.get("is_live")
        and not any(word in title for word in ("모음", "모아보기", "합동", "킬링보이스"))
    )


def discover(index: int, root: Path = ROOT) -> Document:
    assert 0 <= index < len(HOSTS)
    condition = read(Path("E:/TrackSync/experiments/review-062/protocol.json"))
    host = HOSTS[index]
    assert condition["hosts"] == list(HOSTS) and host not in condition["excluded_performer_ids"]
    root.mkdir(parents=True, exist_ok=True)
    target = root / f"host-{index}.json"
    if target.exists():
        return read(target)
    assert all((root / f"host-{i}.json").exists() for i in range(index))
    previous = [read(root / f"host-{i}.json")["selected"] for i in range(index)]
    excluded = set(condition["excluded_video_ids"]) | {row["id"] for row in previous if row}
    channels = {row["channel_id"] for row in previous if row}
    began = time.perf_counter()
    attempts = []
    for qi, suffix in enumerate(("노래방 다시보기 타임라인", "노래뱅 풀버전 타임라인")):
        listing = root / f"search-{index}-{qi}.json"
        if not listing.exists():
            try:
                write_once(listing, fetch(root, f"ytsearch8:{host} {suffix}", True))
            except (AssertionError, ValueError, OSError, subprocess.SubprocessError) as error:
                write_once(listing, {"entries": [], "error": str(error)})
        for row in read(listing).get("entries") or []:
            if time.perf_counter() - began > 350:
                return {"pending": True, "host": host}
            identity = row["id"]
            if not eligible(row, host, excluded, channels):
                attempts.append({"video_id": identity, "reason": "listing_ineligible"})
                continue
            metadata = root / "metadata" / (identity + ".json")
            metadata.parent.mkdir(exist_ok=True)
            if not metadata.exists():
                try:
                    write_once(
                        metadata,
                        fetch(root, "https://www.youtube.com/watch?v=" + identity, False, comments=True),
                    )
                except (AssertionError, ValueError, OSError, subprocess.SubprocessError) as error:
                    write_once(metadata, {"error": str(error)})
            data = read(metadata)
            if "error" not in data and eligible(data, host, excluded, channels):
                windows = [(a, b) for a, b in sections(data) if b - a >= 20]
                if len(windows) >= 3:
                    result = {
                        "performer_id": host,
                        "selected": data,
                        "metadata_sha256": sha(metadata),
                        "attempts": attempts,
                        "voice_verified": False,
                    }
                    write_once(target, result)
                    return {"host": host, "video_id": identity, "sections": len(windows), "new_inferences": 0}
            attempts.append(
                {
                    "video_id": identity,
                    "reason": "metadata_error_or_no_timeline",
                    "metadata_sha256": sha(metadata),
                }
            )
    write_once(target, {"performer_id": host, "selected": None, "attempts": attempts})
    return {"host": host, "video_id": None, "new_inferences": 0}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host-index", type=int, required=True)
    options = parser.parse_args()
    print(json.dumps(discover(options.host_index), ensure_ascii=False), flush=True)
