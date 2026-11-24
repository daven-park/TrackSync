"""Freeze consumed calibration inputs without loading a model or relabeling their declarations."""

from __future__ import annotations

import argparse
import json
import shutil
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
from audit_049 import Document, read, write_once
from embed_045 import stem
from prepare_058 import sha

ROOT = Path("E:/TrackSync/experiments/review-060")
PRIOR = Path("E:/TrackSync/experiments/review-054")
FRESH = Path("E:/TrackSync/experiments/review-058")
CONDITION = Path("E:/TrackSync/experiments/review-059-recovered")
REFERENCE_SHA = "96b578dea5964b4e4d4a4de96d694a94c300cb185b5ad7b4015f5e68e5a39077"
GROUPS = {
    "266fygHp5k4": "host:yuram",
    "LbxfFZDFmxg": "host:yuram",
    "PH93NHumFXE": "host:yuram",
    "t50EBm8giwk": "host:gosegu",
    "U4OU2POzsdA": "host:ine",
}


def host_groups(prior: Document, fresh: Document) -> dict[str, str]:
    names = {"host:yuram": "유람", "host:gosegu": "고세구", "host:ine": "아이네"}
    videos = prior["payload"]["videos"] + fresh["payload"]["videos"]
    assert len(videos) == 5 and {row["video_id"] for row in videos} == set(GROUPS)
    assert all(names[GROUPS[row["video_id"]]] in row["title"] for row in videos)
    return dict(GROUPS)


def validate_cases(prior: list[Document], fresh: list[Document], groups: dict[str, str]) -> None:
    assert len(prior) == len(fresh) == 12
    combined = prior + fresh
    assert len({row["identity"] for row in combined}) == 24, "cohorts must have disjoint case IDs"
    assert {row["video_id"] for row in combined} == set(groups)
    assert len(set(groups.values())) == 3
    assert all(row["strict_resolved"] == row["resolved"] for row in fresh)


def verify(root: Path) -> Document:
    manifest = read(root / "manifest.json")
    assert sha(root / "manifest.json") == read(root / "manifest-receipt.json")["manifest_sha256"]
    for name, digest in manifest["inputs"].items():
        assert sha(root / name) == digest, "frozen copied input changed: " + name
    for name, digest in manifest["external"].items():
        assert sha(Path(name)) == digest, "frozen source/code changed: " + name
    return manifest


def prepare(root: Path = ROOT) -> Document:
    if (root / "manifest.json").exists():
        verify(root)
        return {"reused": True}
    assert not root.exists(), "new analysis requires a fresh root"
    prior_receipt = read(PRIOR / "calibration-comparison-receipt.json")
    assert sha(PRIOR / "calibration-results.json") == prior_receipt["result_sha256"]
    receipt = read(CONDITION / "comparison-receipt.json")
    assert all(sha(CONDITION / name) == digest for name, digest in receipt["outputs"].items())
    assert sha(CONDITION / "references.npz") == REFERENCE_SHA
    assert read(CONDITION / "mlflow-input-manifest.json")["pilot/comparison.json"] == sha(
        CONDITION / "comparison.json"
    )
    assert read(FRESH / "consumed-test.json")["result_sha256"] == sha(FRESH / "pilot-results.json")
    assert read(FRESH / "consumed-test.json")["do_not_reuse_as_new_test"]
    prior = read(PRIOR / "calibration-results.json")["rows"]
    fresh = read(CONDITION / "comparison.json")["music"]["rows"]
    old_packet, fresh_packet = read(PRIOR / "inputs/packet.json"), read(FRESH / "inputs/packet.json")
    assert old_packet["payload"]["catalog"] == fresh_packet["payload"]["catalog"]
    groups = host_groups(old_packet, fresh_packet)
    validate_cases(prior, fresh, groups)
    assert sha(PRIOR / "model-plan.json") == sha(CONDITION / "model-plan.json")
    with np.load(CONDITION / "references.npz", allow_pickle=False) as data:
        raw, ids = data["raw"], data["ids"].tolist()
        assert raw.dtype == np.float32 and raw.shape == (810, 1024) and np.isfinite(raw).all()
        assert set(ids) == {song["song_id"] for song in old_packet["payload"]["catalog"]}
        assert all(ids.count(song) == 2 for song in set(ids))
    root.mkdir(parents=True)
    (root / "inputs").mkdir()
    (root / "queries").mkdir()
    (root / "provenance").mkdir()
    copied = {
        "references.npz": CONDITION / "references.npz",
        "model-plan.json": CONDITION / "model-plan.json",
        "inputs/prior-results.json": PRIOR / "calibration-results.json",
        "inputs/fresh-comparison.json": CONDITION / "comparison.json",
        "inputs/prior-packet.json": PRIOR / "inputs/packet.json",
        "inputs/fresh-packet.json": FRESH / "inputs/packet.json",
        "inputs/prior-sealed.json": PRIOR / "inputs/calibration.json",
        "inputs/fresh-sealed.json": FRESH / "inputs/test.sealed.json",
        "inputs/prior-provider-plan.json": PRIOR / "reference-plan.json",
        "inputs/prior-identity-resolution.json": PRIOR / "identity-resolution.json",
        "inputs/prior-identity-receipt.json": PRIOR / "identity-resolution-receipt.json",
        "inputs/prior-calibration-receipt.json": PRIOR / "calibration-comparison-receipt.json",
        "inputs/source059-comparison-receipt.json": CONDITION / "comparison-receipt.json",
        "inputs/source059-recovery-receipt.json": CONDITION / "recovery-receipt.json",
        "inputs/prior-mlflow-receipt.json": PRIOR / "mlflow-receipt.json",
        "inputs/fresh-mlflow-receipt.json": FRESH / "mlflow-receipt.json",
        "inputs/source059-mlflow-receipt.json": CONDITION / "mlflow-receipt.json",
    }
    cases = {}
    for name, source, rows, split, packet in (
        ("prior054", PRIOR, prior, "calibration", old_packet),
        ("fresh058", FRESH, fresh, "test", fresh_packet),
    ):
        gold_path = source / ("inputs/calibration.json" if source == PRIOR else "inputs/test.sealed.json")
        gold = read(gold_path)
        spans = {f"{row['video_id']}:{row['chapter_index']}": row["spans"][0] for row in gold["chapters"]}
        for row in rows:
            assert row["original_span"] == spans[row["identity"]]
            path = source / "parts" / split / (stem(row["identity"]) + ".npz")
            assert sha(path) == row["query_sha256"]
            metadata = read(path.with_suffix(".json"))
            assert metadata["identity"] == row["identity"] and metadata["npz_sha256"] == sha(path)
            assert metadata["raw_audio_retained"] is False and 19.5 <= metadata["decoded_duration"] <= 20.05
            with np.load(path, allow_pickle=False) as data:
                assert data["raw"].dtype == np.float32 and data["raw"].shape == (1, 1024)
                assert np.isfinite(data["raw"]).all()
            for suffix in (".npz", ".json"):
                copied["queries/" + stem(row["identity"]) + suffix] = path.with_suffix(suffix)
            cases[row["identity"]] = {
                "cohort": name,
                "video_id": row["video_id"],
                "host_group": groups[row["video_id"]],
                "original_role": split,
                "packet_sha256": packet["packet_sha256"],
            }
    for name, source in copied.items():
        shutil.copy2(source, root / name)
        assert sha(root / name) == sha(source)
    write_once(root / "cohorts.json", {"cases": cases, "role": "posthoc_exploratory_development"})
    write_once(
        root / "groups.json",
        {"by_video_id": groups, "basis": "frozen packet host title/ID", "voice_identity_verified": False},
    )
    write_once(
        root / "protocol.json",
        {
            "role": "posthoc_exploratory_development",
            "synthetic": False,
            "windows": 24,
            "host_groups": 3,
            "target_precision_goal": 0.95,
            "fixed_threshold": 0.6007872819900513,
            "primary_view": "strict",
            "primary_cohort": "pooled",
            "candidate_is_empirical_only": True,
            "model_training": False,
            "new_model_inferences": 0,
            "new_human_labels": 0,
            "independent_evaluation": False,
            "service_approved": False,
            "source_dataset_ids": {
                name: read(source / "mlflow-receipt.json")["dataset_id"]
                for name, source in (("prior054", PRIOR), ("fresh058", FRESH))
            },
        },
    )
    external = {str(source.resolve()): sha(source) for source in copied.values()}
    for name in (
        "scripts/prepare_060.py",
        "specs/060-reference-policy-calibration/contract.md",
        "src/setlister/pipeline/calibration_policy.py",
        "src/setlister/pipeline/calibration_audit.py",
    ):
        path = Path(name).resolve()
        external[str(path)] = sha(path)
        shutil.copy2(path, root / "provenance" / path.name)
    write_once(
        root / "manifest.json",
        {
            "created_at": datetime.now(UTC).isoformat(),
            "inputs": {p.relative_to(root).as_posix(): sha(p) for p in root.rglob("*") if p.is_file()},
            "external": external,
            "checkpoint_loaded": False,
            "reference_sha256": REFERENCE_SHA,
        },
    )
    write_once(root / "manifest-receipt.json", {"manifest_sha256": sha(root / "manifest.json")})
    verify(root)
    return {"reused": False, "windows": 24, "host_groups": 3, "new_inferences": 0}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT)
    print(json.dumps(prepare(parser.parse_args().root)))
