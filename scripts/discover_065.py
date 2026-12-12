"""Fetch predetermined official Music and Apple identities without reading query scores."""

from __future__ import annotations

import argparse
import json
from datetime import UTC, datetime
from pathlib import Path

import httpx
from audit_049 import Document, read, write_once
from prepare_056 import album_key, normalized
from prepare_058 import sha
from review_youtube_040 import YoutubeCatalogError, YoutubeReviewStore

ROOT = Path("E:/TrackSync/experiments/discovery-065")
BASE = Path("E:/TrackSync/experiments/review-064")
SPECS = (
    {
        "key": "dry_flower",
        "titles": ["Dry Flower", "ドライフラワー"],
        "artists": ["Yuuri", "優里"],
        "albums": ["Dry Flower", "ドライフラワー"],
        "video_id": "weERytKD1Sc",
        "apple_id": None,
        "terms": ["dry flower yuuri", "ドライフラワー 優里"],
    },
    {
        "key": "last_goodbye",
        "titles": ["Last Goodbye", "오랜 날 오랜 밤"],
        "artists": ["AKMU", "악뮤", "악동뮤지션"],
        "albums": ["WINTER"],
        "video_id": "G7TqsFwWTM0",
        "apple_id": 1191276302,
        "terms": [],
    },
    {
        "key": "phonecert",
        "titles": ["Phonecert", "폰서트"],
        "artists": ["10CM"],
        "albums": ["4.0"],
        "video_id": "txi3VEdStJ4",
        "apple_id": 1277571225,
        "terms": [],
    },
)


def candidate_ids(rows: list[Document], spec: Document) -> list[int]:
    return sorted(
        {
            row["trackId"]
            for row in rows
            if row.get("wrapperType", "track") == "track"
            and row.get("kind", "song") == "song"
            and normalized(row.get("trackName", "")) in {normalized(title) for title in spec["titles"]}
            and normalized(row.get("artistName", "")) in {normalized(artist) for artist in spec["artists"]}
            and album_key(row.get("collectionName", "")) in {album_key(album) for album in spec["albums"]}
        }
    )


def fetch(http: httpx.Client, path: Path, endpoint: str, params: dict[str, str | int]) -> Document:
    receipt = path.with_name(path.stem + "-request.json")
    if path.exists():
        assert sha(path) == read(receipt)["response_sha256"]
        return read(path)
    response = http.get("https://itunes.apple.com/" + endpoint, params=params)
    with path.open("xb") as stream:
        stream.write(response.content)
    write_once(
        receipt,
        {
            "url": str(response.url),
            "status_code": response.status_code,
            "retrieved_at": datetime.now(UTC).isoformat(),
            "response_sha256": sha(path),
            "metadata_only": True,
        },
    )
    response.raise_for_status()
    return read(path)


def discover(index: int, root: Path = ROOT) -> Document:
    assert 0 <= index < 3
    root.mkdir(parents=True, exist_ok=True)
    spec = SPECS[index]
    target = root / (spec["key"] + ".json")
    receipt = root / (spec["key"] + "-receipt.json")
    if target.exists():
        assert sha(target) == read(receipt)["sha256"]
        return {"reused": True, "key": spec["key"]}
    assert len(read(BASE / "coverage-candidates.json")["candidates"]) == 3
    directory = root / "receipts/itunes"
    directory.mkdir(parents=True, exist_ok=True)
    searches, lookup, errors = [], [], []
    with httpx.Client(timeout=10, follow_redirects=True) as http:
        found: list[Document] = []
        for country in ("US", "KR", "JP"):
            for qi, term in enumerate(spec["terms"]):
                path = directory / f"{spec['key']}-search-{country}-{qi}.json"
                try:
                    data = fetch(
                        http,
                        path,
                        "search",
                        {"term": term, "country": country, "entity": "song", "limit": 50},
                    )
                    found += data.get("results", [])
                    searches.append({"path": str(path), "sha256": sha(path)})
                except (httpx.HTTPError, ValueError, AssertionError) as error:
                    errors.append(
                        {"stage": "apple_search", "country": country, "term": term, "error": str(error)}
                    )
        ids = [spec["apple_id"]] if spec["apple_id"] else candidate_ids(found, spec)[:4]
        for identity in ids:
            locales = []
            for country in ("US", "KR", "JP"):
                path = directory / f"{spec['key']}-lookup-{identity}-{country}.json"
                try:
                    data = fetch(http, path, "lookup", {"id": identity, "country": country})
                    assert all(row["trackId"] == identity for row in data.get("results", []))
                    locales += data.get("results", [])
                except (httpx.HTTPError, ValueError, AssertionError) as error:
                    errors.append(
                        {
                            "stage": "apple_lookup",
                            "country": country,
                            "track_id": identity,
                            "error": str(error),
                        }
                    )
            lookup.append(
                {
                    "track_id": identity,
                    "locales": locales,
                    "candidate_exact": identity in candidate_ids(locales, spec),
                }
            )
    store = YoutubeReviewStore(root, sha(BASE / "inputs/packet.json"))
    music, extractor = None, None
    music_digest = extractor_digest = None
    try:
        song, music_digest = store._music_lookup(spec["video_id"])
        music = song.model_dump(mode="json") if song else None
        data, extractor_digest = store._call("https://music.youtube.com/watch?v=" + spec["video_id"], False)
        extractor = {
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
        }
    except (YoutubeCatalogError, ValueError) as error:
        errors.append({"stage": "music_lookup", "error": str(error)})
    finally:
        store.close()
    result = {
        "spec": spec,
        "apple_searches": searches,
        "apple_candidates": lookup,
        "music_song": music,
        "metadata": extractor,
        "music_response_sha256": music_digest,
        "extractor_response_sha256": extractor_digest,
        "errors": errors,
        "new_inferences": 0,
        "query_scores_read": False,
        "target_selection_posthoc": True,
        "source_case_file_sha256": sha(BASE / "coverage-candidates.json"),
    }
    write_once(target, result)
    write_once(receipt, {"sha256": sha(target)})
    return {
        "reused": False,
        "key": spec["key"],
        "apple_candidate_ids": ids,
        "music_verified": music is not None,
        "extractor_available": extractor is not None,
        "errors": len(errors),
        "new_inferences": 0,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--index", type=int, required=True)
    options = parser.parse_args()
    print(json.dumps(discover(options.index)), flush=True)
