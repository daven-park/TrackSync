"""Metadata-only discovery for the explicitly selected six-song Music reference pilot."""

from __future__ import annotations

import argparse
import hashlib
import json
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from pathlib import Path

import httpx
from audit_049 import read, sha, write_once
from pydantic import JsonValue
from review_youtube_040 import YoutubeReviewStore

from setlister.pipeline.review_catalog import CatalogQuery

ROOT = Path("E:/TrackSync/experiments/reference-056-discovery")
DECISION = Path("E:/TrackSync/experiments/decisions/056-reference-window-pilot.json")
BASE = Path("E:/TrackSync/experiments/review-054")


def discover(song_id: str, root: Path = ROOT) -> None:
    decision = read(DECISION)
    assert song_id in decision["songs"]
    plan = json.loads((BASE / "reference-plan.json").read_bytes())
    original = next(row for row in plan if row["song_id"] == song_id)
    root.mkdir(parents=True, exist_ok=True)
    path = root / (song_id + ".json")
    if path.exists():
        print(json.dumps({"reused": True, "song_id": song_id, "sha256": sha(path)}))
        return
    aliases = []
    with httpx.Client(timeout=20, follow_redirects=True) as http:
        for country in ("US", "KR"):
            response = http.get(
                "https://itunes.apple.com/lookup",
                params={"id": original["itunes_track_id"], "country": country},
            )
            directory = root / "receipts/itunes"
            directory.mkdir(parents=True, exist_ok=True)
            raw_path = directory / f"{song_id}-{country}.json"
            with raw_path.open("xb") as stream:
                stream.write(response.content)
            write_once(
                directory / f"{song_id}-{country}-request.json",
                {
                    "url": str(response.url),
                    "status": response.status_code,
                    "retrieved_at": datetime.now(UTC).isoformat(),
                    "response_sha256": sha(raw_path),
                },
            )
            response.raise_for_status()
            for track in response.json()["results"]:
                assert track["trackId"] == original["itunes_track_id"]
                aliases.append(track)
    assert aliases
    # Locale aliases are grounded in the same provider track ID, never a fuzzy search.
    primary = aliases[0]
    term = primary["trackName"] + " " + primary["artistName"]
    store = YoutubeReviewStore(root, sha(BASE / "inputs/packet.json"))
    try:
        result = store.search(CatalogQuery(term=term))
    finally:
        store.close()
    write_once(
        path,
        {
            "song_id": song_id,
            "metadata_only": True,
            "decision_sha256": sha(DECISION),
            "original": original,
            "same_track_id_locale_metadata": aliases,
            "search": result,
            "source_selected": False,
        },
    )
    print(json.dumps({"song_id": song_id, "search": result}, ensure_ascii=False), flush=True)


def search_more(song_id: str, term: str, root: Path = ROOT) -> None:
    assert song_id in read(DECISION)["songs"] and (root / (song_id + ".json")).exists()
    path = root / f"{song_id}-search-{hashlib.sha256(term.encode()).hexdigest()[:12]}.json"
    if path.exists():
        print(path.read_text(encoding="utf-8"))
        return
    store = YoutubeReviewStore(root, sha(BASE / "inputs/packet.json"))
    try:
        data, checksum = store._call("ytsearch20:" + term, True)
        ids = [row["id"] for row in data["entries"]]
        with ThreadPoolExecutor(max_workers=3) as executor:
            checked = list(executor.map(store._music_lookup, dict.fromkeys(ids)))
        result = {
            "song_id": song_id,
            "query": term,
            "metadata_only": True,
            "search_response_sha256": checksum,
            "results": [
                {"song": song.model_dump(mode="json"), "music_response_sha256": digest}
                for song, digest in checked
                if song is not None
            ],
        }
        write_once(path, result)
        print(json.dumps(result, ensure_ascii=False), flush=True)
    finally:
        store.close()


def music_search(song_id: str, term: str, root: Path = ROOT, songs: bool = False) -> None:
    assert song_id in read(DECISION)["songs"]
    store = YoutubeReviewStore(root, sha(BASE / "inputs/packet.json"))
    body = {
        "context": {
            "client": {"clientName": "WEB_REMIX", "clientVersion": "1.20261118.01.00", "hl": "en", "gl": "KR"}
        },
        "query": term,
    }
    if songs:
        # Current ytmusicapi upstream get_search_params("songs", None, False), archived in receipts.
        body["params"] = "EgWKAQIIAWoMEA4QChADEAQQCRAF"
    try:
        response = store.music_http.post("https://music.youtube.com/youtubei/v1/search", json=body)
        directory = root / "receipts/music-search"
        directory.mkdir(parents=True, exist_ok=True)
        checksum = hashlib.sha256(response.content).hexdigest()
        path = directory / (checksum + ".json")
        with path.open("xb") as stream:
            stream.write(response.content)
        write_once(
            directory / (checksum + "-request.json"),
            {
                "url": str(response.url),
                "request": body,
                "status": response.status_code,
                "retrieved_at": datetime.now(UTC).isoformat(),
                "response_sha256": checksum,
            },
        )
        response.raise_for_status()
        ids: list[str] = []

        def visit(value: JsonValue) -> None:
            if isinstance(value, dict):
                candidate = value.get("videoId")
                if isinstance(candidate, str) and len(candidate) == 11 and candidate not in ids:
                    ids.append(candidate)
                for nested in value.values():
                    visit(nested)
            elif isinstance(value, list):
                for nested in value:
                    visit(nested)

        visit(response.json())
        with ThreadPoolExecutor(max_workers=3) as executor:
            checked = list(executor.map(store._music_lookup, ids))
        result = {
            "song_id": song_id,
            "query": term,
            "metadata_only": True,
            "search_response_sha256": checksum,
            "results": [
                {"song": song.model_dump(mode="json"), "music_response_sha256": digest}
                for song, digest in checked
                if song is not None
            ],
        }
        write_once(root / f"{song_id}-music-search-{checksum[:12]}.json", result)
        print(json.dumps(result, ensure_ascii=False), flush=True)
    finally:
        store.close()


def lookup(song_id: str, video_id: str, root: Path = ROOT) -> None:
    assert song_id in read(DECISION)["songs"]
    store = YoutubeReviewStore(root, sha(BASE / "inputs/packet.json"))
    try:
        song, digest = store._music_lookup(video_id)
        data, extractor_digest = store._call("https://music.youtube.com/watch?v=" + video_id, False)
        result = {
            "song_id": song_id,
            "music_song": song.model_dump(mode="json") if song else None,
            "music_response_sha256": digest,
            "extractor_response_sha256": extractor_digest,
            "metadata_only": True,
            "metadata": {
                key: data.get(key)
                for key in (
                    "id",
                    "title",
                    "track",
                    "artist",
                    "album",
                    "duration",
                    "description",
                    "channel",
                    "channel_id",
                    "availability",
                    "live_status",
                )
            },
        }
        write_once(root / f"{song_id}-lookup-{video_id}.json", result)
        print(json.dumps(result, ensure_ascii=False), flush=True)
    finally:
        store.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--song-id", required=True)
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--search-term")
    parser.add_argument("--music-search")
    parser.add_argument("--songs", action="store_true")
    parser.add_argument("--video-id")
    arguments = parser.parse_args()
    if arguments.video_id:
        lookup(arguments.song_id, arguments.video_id, arguments.root)
    elif arguments.music_search:
        music_search(arguments.song_id, arguments.music_search, arguments.root, arguments.songs)
    elif arguments.search_term:
        search_more(arguments.song_id, arguments.search_term, arguments.root)
    else:
        discover(arguments.song_id, arguments.root)
