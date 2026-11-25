"""Freeze a same-ID official Music recovery without changing the original failed condition."""

from __future__ import annotations

import copy
import json
import shutil
from datetime import UTC, datetime
from pathlib import Path

from audit_049 import Document, read, write_once
from prepare_058 import sha
from prepare_065_bilingual import qualify
from prepare_066 import verify as verify_inputs
from review_youtube_040 import YoutubeReviewStore

from setlister.pipeline.review_youtube import music_song

ROOT = Path("E:/TrackSync/experiments/review-067")
PARENT = Path("E:/TrackSync/experiments/review-066")
DISCOVERY = Path("E:/TrackSync/experiments/discovery-067")
ORIGINAL = Path("E:/TrackSync/experiments/discovery-065/dry_flower.json")


def qualify_recovery(item: Document, existing: dict[int, str]) -> Document:
    result = qualify(item, existing)
    if result.get("track_id") != 1534620183 or item["spec"]["video_id"] != "b7ewo5CIkM8":
        return {"status": "held", "reason": "fixed same-ID recovery source required"}
    return result


def discover(root: Path = DISCOVERY) -> Document:
    target = root / "dry_flower.json"
    if target.exists():
        assert sha(target) == read(root / "receipt.json")["sha256"]
        return {"reused": True}
    root.mkdir(parents=True, exist_ok=True)
    item = copy.deepcopy(read(ORIGINAL))
    item["spec"]["video_id"] = "b7ewo5CIkM8"
    item["spec"]["apple_id"] = 1534620183
    item["original_discovery_sha256"] = sha(ORIGINAL)
    item["errors"] = []
    item["recovery_selection_basis"] = "official original single metadata discovery after access failure"
    store = YoutubeReviewStore(root, sha(PARENT / "inputs/sealed-review.json"))
    try:
        song, digest = store._music_lookup("b7ewo5CIkM8")
        data, extractor = store._call("https://music.youtube.com/watch?v=b7ewo5CIkM8", False)
        item["music_song"] = song.model_dump(mode="json") if song else None
        item["music_response_sha256"] = digest
        item["extractor_response_sha256"] = extractor
        item["metadata"] = {key: data.get(key) for key in read(ORIGINAL)["metadata"]}
        item["music_player_response"] = read(root / "receipts/catalog-music" / (digest + ".json")).get(
            "playabilityStatus", {}
        )
    finally:
        store.close()
    write_once(target, item)
    write_once(root / "receipt.json", {"sha256": sha(target), "new_inferences": 0})
    return {"reused": False, "qualification": qualify_recovery(item, {}), "new_inferences": 0}


def verify(root: Path = ROOT) -> Document:
    return verify_inputs(root)


def prepare(root: Path = ROOT) -> Document:
    if (root / "manifest.json").exists():
        verify(root)
        return {"reused": True, "sources": 3}
    assert not root.exists()
    verify_inputs(PARENT)
    assert read(PARENT / "comparison.json")["status"] == "source_access_incomplete"
    original = read(ORIGINAL)
    assert sha(ORIGINAL) == read(ORIGINAL.with_name("dry_flower-receipt.json"))["sha256"]
    item = read(DISCOVERY / "dry_flower.json")
    assert sha(DISCOVERY / "dry_flower.json") == read(DISCOVERY / "receipt.json")["sha256"]
    assert item["original_discovery_sha256"] == sha(ORIGINAL)
    assert item["apple_candidates"] == original["apple_candidates"] and not item["query_scores_read"]
    mp = DISCOVERY / "receipts/catalog-music" / (item["music_response_sha256"] + ".json")
    ep = DISCOVERY / "receipts/catalog-youtube" / (item["extractor_response_sha256"] + ".json")
    assert sha(mp) == item["music_response_sha256"] and sha(ep) == item["extractor_response_sha256"]
    assert read(mp)["videoDetails"]["musicVideoType"] == "MUSIC_VIDEO_TYPE_ATV"
    assert music_song(read(mp)).model_dump(mode="json") == item["music_song"]
    assert all(read(ep).get(key) == value for key, value in item["metadata"].items())
    selected = qualify_recovery(item, {})
    assert selected["status"] == "ready", selected
    plan = copy.deepcopy(read(PARENT / "source-plan.json"))
    old_source = plan["sources"][0]
    assert old_source["track_id"] == selected["track_id"] == 1534620183
    selected["catalog_entry"] = old_source["catalog_entry"]
    selected["source_human_candidate"] = old_source["source_human_candidate"]
    selected["human_identity_basis"] = old_source["human_identity_basis"]
    selected["recovery_parent_source_sha256"] = sha(PARENT / "source-plan.json")
    plan["sources"][0] = selected
    root.mkdir(parents=True)
    for name in ("inputs", "provenance", "inputs/queries"):
        (root / name).mkdir(parents=True, exist_ok=True)
    copies = {
        name: PARENT / name
        for name in ("catalog-candidate.json", "base-references.npz", "model-plan.json", "condition.json")
    }
    for path in (PARENT / "inputs").rglob("*"):
        if path.is_file():
            copies[path.relative_to(PARENT).as_posix()] = path
    for name, source in copies.items():
        shutil.copy2(source, root / name)
    shutil.copytree(DISCOVERY, root / "inputs/discovery")
    write_once(root / "source-plan.json", plan)
    write_once(
        root / "protocol.json",
        {
            "created_at": datetime.now(UTC).isoformat(),
            "role": "posthoc_development_availability_recovery",
            "new_model_inferences_planned": 2,
            "reused_reference_vectors_planned": 4,
            "new_query_inferences": 0,
            "model_training": False,
            "service_approved": False,
            "independent_evaluation": False,
            "source_selection_used_query_scores": False,
            "original_failed_condition_modified": False,
        },
    )
    paths = [*copies.values(), *PARENT.rglob("*"), *DISCOVERY.rglob("*")]
    paths += [
        ORIGINAL,
        Path(__file__),
        Path("scripts/prepare_065_bilingual.py"),
        Path("specs/067-official-source-recovery/contract.md"),
    ]
    external = {str(path.resolve()): sha(path) for path in paths if path.is_file()}
    write_once(
        root / "manifest.json",
        {
            "inputs": {
                path.relative_to(root).as_posix(): sha(path) for path in root.rglob("*") if path.is_file()
            },
            "external": external,
        },
    )
    write_once(root / "input-receipt.json", {"manifest_sha256": sha(root / "manifest.json")})
    verify(root)
    return {"reused": False, "sources": 3, "new_inferences": 0}


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["discover", "prepare"])
    options = parser.parse_args()
    print(json.dumps(discover() if options.action == "discover" else prepare()), flush=True)
