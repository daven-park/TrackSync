"""Fork the incomplete condition, hold its unavailable control, and explicitly reuse verified parts."""

from __future__ import annotations

import argparse
import json
import shutil
from pathlib import Path

from audit_049 import Document, read, write_once
from audit_059 import ROOT, SONGS, audit
from discover_059 import ROOT as DISCOVERY
from embed_056 import verify_part
from prepare_058 import sha
from prepare_059 import prepare, verify
from run_059 import bind

ACTIVE = Path("E:/TrackSync/experiments/review-059-recovered")
NEW_DISCOVERY = Path("E:/TrackSync/experiments/reference-059-recovery-discovery")


def validate_reuse(old: Path, new: Path, item: Document) -> Document:
    assert sha(old / "model-plan.json") == sha(new / "model-plan.json"), "reuse model plan differs"
    assert (
        read(old / "pilot-execution-lock.json")["conditions"]["code"]
        == read(new / "pilot-execution-lock.json")["conditions"]["code"]
    ), "reuse extraction/scoring code differs"
    verify_part(old, item)
    metadata = read(old / "parts" / (item["song_id"] + ".json"))
    assert metadata["source"] == item
    return metadata


def recover(new: Path = ACTIVE, discovery: Path = NEW_DISCOVERY) -> Document:
    receipt_path = new / "recovery-receipt.json"
    if receipt_path.exists():
        receipt = read(receipt_path)
        verify(new)
        assert sha(Path(__file__)) == receipt["recovery_code_sha256"]
        for path, digest in receipt["original_attempt_files"].items():
            assert sha(Path(path)) == digest, "failed original attempt changed"
        for item in read(new / "source-plan.json")["sources"]:
            if item["status"] == "ready":
                verify_part(new, item)
        return {**receipt, "reused": True}
    assert not new.exists() and not discovery.exists(), "partial recovery requires investigation"
    assert not (ROOT / "comparison.json").exists() and not (ROOT / "analysis-lock.json").exists()
    before = {str(p.resolve()): sha(p) for p in ROOT.rglob("*") if p.is_file()}
    original_plan = read(ROOT / "source-plan.json")["sources"]
    control = next(item for item in original_plan if item["song_id"] == SONGS[-1])
    lookup_name = control["song_id"] + "-lookup-" + control["video_id"] + ".json"
    lookup = read(DISCOVERY / lookup_name)
    player = read(DISCOVERY / "receipts/catalog-music" / (lookup["music_response_sha256"] + ".json"))
    assert player["playabilityStatus"]["status"] == "UNPLAYABLE"
    assert list((ROOT / "errors").glob(control["song_id"] + "-*.json"))
    shutil.copytree(DISCOVERY, discovery)
    (discovery / "excluded").mkdir()
    shutil.move(str(discovery / lookup_name), str(discovery / "excluded" / lookup_name))
    shutil.copytree(ROOT, discovery / "failed-attempt")
    shutil.copy2(__file__, discovery / "resume_059.py")
    shutil.copy2("specs/059-fresh-reference-audit/RECOVERY.md", discovery / "RECOVERY.md")
    shutil.copy2(
        ".agent-reports/059-heartbreaker-availability-retry.log", discovery / "availability-retry.log"
    )
    write_once(
        discovery / "recovery-protocol.json",
        {
            "original_attempt_files": before,
            "held_song_id": control["song_id"],
            "held_reason": player["playabilityStatus"],
            "no_alternate_source_substituted": True,
            "selection_used_new_query_scores": False,
            "new_inferences_in_recovery": 0,
            "recovery_code_sha256": sha(Path(__file__)),
            "source_condition": "three unchanged completed sources; unavailable control held "
            "with old baseline retained",
        },
    )
    audit(new)
    prepared = prepare(new, discovery)
    assert prepared["ready"] == 3 and len(prepared["held"]) == 1
    bind(new)
    sources = read(new / "source-plan.json")["sources"]
    assert {item["song_id"] for item in sources if item["status"] == "ready"} == set(SONGS[:3])
    (new / "parts").mkdir()
    (new / "provenance/reused-parent").mkdir()
    reused = {}
    for item in sources:
        if item["status"] != "ready":
            continue
        metadata = validate_reuse(ROOT, new, item)
        song_id = item["song_id"]
        source = ROOT / "parts" / (song_id + ".npz")
        target = new / "parts" / source.name
        shutil.copy2(source, target)
        assert sha(source) == sha(target)
        original_metadata = ROOT / "parts" / (song_id + ".json")
        shutil.copy2(original_metadata, new / "provenance/reused-parent" / original_metadata.name)
        for section in metadata["sections"]:
            for key in ("download_log", "decode_log"):
                path = ROOT / section[key]
                assert sha(path) == section[key + "_sha256"]
                copied = new / section[key]
                copied.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(path, copied)
        parent_lock = metadata["execution_lock_sha256"]
        metadata.update(
            {
                "execution_lock_sha256": sha(new / "execution-lock.json"),
                "source_plan_sha256": sha(new / "source-plan.json"),
                "reused_prior_condition": True,
                "new_inference_in_this_condition": False,
                "original_execution_lock_sha256": parent_lock,
                "original_metadata_sha256": sha(original_metadata),
                "original_part": str(source),
            }
        )
        write_once(target.with_suffix(".json"), metadata)
        verify_part(new, item)
        reused[song_id] = {"npz_sha256": sha(target), "original_metadata_sha256": sha(original_metadata)}
    assert all(sha(Path(path)) == digest for path, digest in before.items())
    receipt = {
        "original_attempt": str(ROOT),
        "active_root": str(new),
        "original_attempt_files": before,
        "recovery_code_sha256": sha(Path(__file__)),
        "reused_parts": reused,
        "reused_reference_vectors": 6,
        "new_reference_inferences_in_recovery": 0,
        "new_query_inferences": 0,
        "held_song_id": SONGS[-1],
        "held_transport_failures": 1,
        "service_approved": False,
        "independent_evaluation": False,
    }
    write_once(receipt_path, receipt)
    write_once(Path(".agent-reports/059-active-root.json"), {"root": str(new), "failed_attempt": str(ROOT)})
    return {**receipt, "reused": False}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ACTIVE)
    parser.add_argument("--discovery", type=Path, default=NEW_DISCOVERY)
    options = parser.parse_args()
    result = recover(options.root, options.discovery)
    print(json.dumps({key: value for key, value in result.items() if key != "original_attempt_files"}))
