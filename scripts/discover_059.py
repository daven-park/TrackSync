"""Archive score-free Music discovery for the four predetermined fresh-pilot songs."""

from __future__ import annotations

import argparse
import hashlib
import json
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from pathlib import Path

import httpx
from audit_049 import Document, read, write_once
from audit_059 import BASE, ORIGINAL, SONGS
from prepare_056 import normalized
from prepare_058 import sha
from pydantic import JsonValue
from review_youtube_040 import YoutubeCatalogError, YoutubeReviewStore

ROOT = Path("E:/TrackSync/experiments/reference-059-discovery")


def video_ids(value: JsonValue) -> list[str]:
    ids: list[str] = []

    def visit(item: JsonValue) -> None:
        if isinstance(item, dict):
            candidate = item.get("videoId")
            if isinstance(candidate, str) and len(candidate) == 11 and candidate not in ids:
                ids.append(candidate)
            for nested in item.values():
                visit(nested)
        elif isinstance(item, list):
            for nested in item:
                visit(nested)

    visit(value)
    return ids


def discover(song_id: str, root: Path = ROOT) -> Document:
    assert song_id in SONGS
    root.mkdir(parents=True, exist_ok=True)
    path = root / (song_id + ".json")
    receipt = root / (song_id + "-receipt.json")
    if path.exists():
        assert sha(path) == read(receipt)["discovery_sha256"]
        return {"song_id": song_id, "reused": True}
    original = next(row for row in json.loads(ORIGINAL.read_bytes()) if row["song_id"] == song_id)
    aliases = []
    directory = root / "receipts/itunes"
    directory.mkdir(parents=True, exist_ok=True)
    with httpx.Client(timeout=20, follow_redirects=True) as http:
        for country in ("US", "KR"):
            raw_path = directory / f"{song_id}-{country}.json"
            request_path = directory / f"{song_id}-{country}-request.json"
            if raw_path.exists():
                assert sha(raw_path) == read(request_path)["response_sha256"]
                assert read(request_path)["status"] == 200
            else:
                response = http.get(
                    "https://itunes.apple.com/lookup",
                    params={"id": original["itunes_track_id"], "country": country},
                )
                with raw_path.open("xb") as stream:
                    stream.write(response.content)
                write_once(
                    request_path,
                    {
                        "url": str(response.url),
                        "status": response.status_code,
                        "retrieved_at": datetime.now(UTC).isoformat(),
                        "response_sha256": sha(raw_path),
                    },
                )
                response.raise_for_status()
            for track in read(raw_path)["results"]:
                assert track["trackId"] == original["itunes_track_id"]
                aliases.append(track)
    assert aliases, "same provider ID has no locale metadata"
    titles = {normalized(row["trackName"]) for row in aliases}
    titles.add(normalized(original["catalog_entry"]["title"]))
    titles |= {first + second for first in tuple(titles) for second in tuple(titles) if first != second}
    artists = {normalized(row["artistName"]) for row in aliases}
    terms = sorted({row["trackName"] + " " + row["artistName"] for row in aliases})
    searches, candidates, failures = [], {}, []
    store = YoutubeReviewStore(root, sha(BASE / "inputs/packet.json"))
    try:
        for term in terms:
            body = {
                "context": {
                    "client": {
                        "clientName": "WEB_REMIX",
                        "clientVersion": "1.20261118.01.00",
                        "hl": "en",
                        "gl": "KR",
                    }
                },
                "query": term,
                "params": "EgWKAQIIAWoMEA4QChADEAQQCRAF",
            }
            response = store.music_http.post("https://music.youtube.com/youtubei/v1/search", json=body)
            checksum = hashlib.sha256(response.content).hexdigest()
            search_folder = root / "receipts/music-search"
            search_folder.mkdir(exist_ok=True)
            raw_path = search_folder / (checksum + ".json")
            if not raw_path.exists():
                with raw_path.open("xb") as stream:
                    stream.write(response.content)
            write_once(
                search_folder / (checksum + "-request.json"),
                {
                    "url": str(response.url),
                    "request": body,
                    "status": response.status_code,
                    "retrieved_at": datetime.now(UTC).isoformat(),
                    "response_sha256": checksum,
                },
            )
            response.raise_for_status()
            ids = video_ids(response.json())[:12]

            def check(video_id: str) -> tuple[str, Document]:
                try:
                    song, digest = store._music_lookup(video_id)
                    return video_id, {
                        "song": song.model_dump(mode="json") if song else None,
                        "music_response_sha256": digest,
                    }
                except (ValueError, YoutubeCatalogError) as error:
                    return video_id, {"song": None, "error": str(error)}

            with ThreadPoolExecutor(max_workers=3) as executor:
                checked = dict(executor.map(check, ids))
            candidates.update(checked)
            searches.append({"query": term, "response_sha256": checksum, "checked_ids": ids})
        for video_id, candidate in sorted(candidates.items()):
            song = candidate["song"]
            if (
                song is None
                or normalized(song["title"]) not in titles
                or normalized(song["artist"]) not in artists
            ):
                continue
            try:
                data, extractor_digest = store._call("https://music.youtube.com/watch?v=" + video_id, False)
                write_once(
                    root / f"{song_id}-lookup-{video_id}.json",
                    {
                        "song_id": song_id,
                        "music_song": song,
                        "music_response_sha256": candidate["music_response_sha256"],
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
                    },
                )
            except (ValueError, YoutubeCatalogError) as error:
                failures.append({"video_id": video_id, "error": str(error)})
    finally:
        store.close()
    write_once(
        path,
        {
            "song_id": song_id,
            "metadata_only": True,
            "original": original,
            "same_track_id_locale_metadata": aliases,
            "search": searches,
            "candidates": candidates,
            "lookup_failures": failures,
            "source_selected": False,
            "new_inferences": 0,
            "source_selection_used_query_scores": False,
            "target_selection_is_posthoc": True,
        },
    )
    write_once(receipt, {"discovery_sha256": sha(path)})
    return {
        "song_id": song_id,
        "reused": False,
        "candidates": len(candidates),
        "lookup_files": len(list(root.glob(song_id + "-lookup-*.json"))),
    }


def lookup(song_id: str, video_id: str, root: Path = ROOT) -> Document:
    assert song_id in SONGS and (root / (song_id + ".json")).exists()
    path = root / f"{song_id}-lookup-{video_id}.json"
    if path.exists():
        return {"reused": True, "song_id": song_id, "video_id": video_id}
    store = YoutubeReviewStore(root, sha(BASE / "inputs/packet.json"))
    try:
        song, digest = store._music_lookup(video_id)
        data, extractor_digest = store._call("https://music.youtube.com/watch?v=" + video_id, False)
        write_once(
            path,
            {
                "song_id": song_id,
                "music_song": song.model_dump(mode="json") if song else None,
                "music_response_sha256": digest,
                "extractor_response_sha256": extractor_digest,
                "metadata_only": True,
                "discovery_method": "explicit candidate, Music-only identity verification",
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
            },
        )
    finally:
        store.close()
    return {"reused": False, "song_id": song_id, "video_id": video_id}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--song-id", required=True, choices=SONGS)
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--video-id")
    options = parser.parse_args()
    result = (
        lookup(options.song_id, options.video_id, options.root)
        if options.video_id
        else discover(options.song_id, options.root)
    )
    print(json.dumps(result))
