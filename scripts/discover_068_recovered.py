"""Find fixed-channel karaoke archives using named public chapters without catalog or score filters."""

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

ROOT = Path("E:/TrackSync/experiments/discovery-068-recovered")
HOSTS = (
    {"name": "유즈하 리코", "short": "리코", "channel_id": "UCVZcw2SMyL6h5CfKSCs42_A"},
    {"name": "시부키", "short": "시부키", "channel_id": "UCfoPMrULJvdKN8GlBZJwqHg"},
)
BAD_TITLE = (
    "모음",
    "모아보기",
    "합동",
    "킬링보이스",
    "같이보기",
    "같이 보기",
    "월드컵",
    "게임",
    "마크",
    "뮤직어워즈",
    "시상식",
)
BAD_CHAPTER = ("토크", "잡담", "인사", "대기", "엔딩", "오프닝", "쉬는", "공지", "리액션", "게임", "같이")

BAD_TITLE = (*BAD_TITLE, "팰월드", "서버", "합방", "듀엣", "데이트", "싱크룸", "회식")
BAD_CHAPTER = (*BAD_CHAPTER, "시작", "마무리", "종료", "준비")


def song_chapters(data: Document) -> list[Document]:
    result = []
    for row in data.get("chapters") or []:
        title = str(row.get("title") or "").strip()
        start, end = float(row["start_time"]), float(row["end_time"])
        if (
            math.isfinite(start)
            and math.isfinite(end)
            and 0 <= start < end <= float(data["duration"])
            and 60 <= end - start <= 900
            and re.search(r"[^\W\d_]", title, re.UNICODE)
            and not any(word in title for word in BAD_CHAPTER)
        ):
            result.append({"title": title, "start": start, "end": end})
    return sorted(result, key=lambda row: (row["start"], row["end"], row["title"]))


def eligible(data: Document, host: Document, excluded: set[str], channels: set[str]) -> bool:
    title = str(data.get("title") or "")
    return bool(
        data.get("id") not in excluded
        and data.get("channel_id") == host["channel_id"]
        and data["channel_id"] not in channels
        and data.get("availability") == "public"
        and data.get("live_status") == "not_live"
        and float(data.get("duration") or 0) >= 1200
        and any(word in title for word in ("노래방", "노래뱅"))
        and not any(word in title for word in BAD_TITLE)
        and len(song_chapters(data)) >= 4
    )


def discover(index: int, root: Path = ROOT) -> Document:
    from prepare_068_recovered import ROOT as REVIEW_ROOT
    from prepare_068_recovered import init

    init()
    assert index in (0, 1)
    target = root / f"host-{index}.json"
    if target.exists():
        return {"reused": True, **read(target)}
    assert index == 0 or (root / "host-0.json").exists()
    root.mkdir(parents=True, exist_ok=True)
    protocol = read(REVIEW_ROOT / "protocol.json")
    host = HOSTS[index]
    assert host["name"] not in protocol["excluded_performer_ids"]
    excluded = set(protocol["excluded_video_ids"])
    channels = set(protocol["excluded_channel_ids"])
    if index:
        previous = read(root / "host-0.json")["selected"]
        if previous:
            excluded.add(previous["id"])
            channels.add(previous["channel_id"])
    if index == 1:
        import shutil

        original = Path("E:/TrackSync/experiments/discovery-068/metadata/VRyb_ElySLA.json")
        data = read(original)
        assert eligible(data, host, excluded, channels)
        metadata = root / "metadata" / original.name
        metadata.parent.mkdir(exist_ok=True)
        shutil.copy2(original, metadata)
        assert sha(metadata) == sha(original)
        write_once(
            target,
            {
                "performer_id": host["name"],
                "selected": data,
                "metadata_sha256": sha(metadata),
                "attempts": [],
                "voice_verified": False,
                "scores_read": False,
                "selection_basis": "predeclared fallback channel and video from prior metadata-only search",
                "original_metadata_sha256": sha(original),
            },
        )
        return {"host": host["name"], "video_id": data["id"], "chapters": len(song_chapters(data))}
    queries = (host["short"] + " 다시보기 노래방", host["name"] + " 노래방 풀버전")
    attempts = []
    began = time.perf_counter()
    for qi, query in enumerate(queries):
        listing = root / f"search-{index}-{qi}.json"
        if not listing.exists():
            try:
                write_once(listing, fetch(root, "ytsearch8:" + query, True))
            except (AssertionError, ValueError, OSError, subprocess.SubprocessError) as error:
                write_once(listing, {"entries": [], "error": str(error)})
        for row in read(listing).get("entries") or []:
            if time.perf_counter() - began > 350:
                return {"pending": True, "host": host["name"]}
            title = str(row.get("title") or "")
            identity = row["id"]
            if (
                identity in excluded
                or not any(word in title for word in ("노래방", "노래뱅"))
                or any(word in title for word in BAD_TITLE)
                or float(row.get("duration") or 0) < 1200
            ):
                attempts.append({"video_id": identity, "reason": "listing_ineligible"})
                continue
            metadata = root / "metadata" / (identity + ".json")
            metadata.parent.mkdir(exist_ok=True)
            if not metadata.exists():
                try:
                    write_once(metadata, fetch(root, "https://www.youtube.com/watch?v=" + identity, False))
                except (AssertionError, ValueError, OSError, subprocess.SubprocessError) as error:
                    write_once(metadata, {"error": str(error)})
            data = read(metadata)
            if "error" not in data and eligible(data, host, excluded, channels):
                selected = {
                    "performer_id": host["name"],
                    "selected": data,
                    "metadata_sha256": sha(metadata),
                    "attempts": attempts,
                    "voice_verified": False,
                    "scores_read": False,
                }
                write_once(target, selected)
                return {"host": host["name"], "video_id": identity, "chapters": len(song_chapters(data))}
            attempts.append({"video_id": identity, "reason": "metadata_ineligible", "sha256": sha(metadata)})
    write_once(target, {"performer_id": host["name"], "selected": None, "attempts": attempts})
    return {"host": host["name"], "video_id": None}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("index", type=int)
    print(json.dumps(discover(parser.parse_args().index), ensure_ascii=False), flush=True)
