"""Reuse immutable reference arrays with explicit original and child execution lineage."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

from audit_049 import Document, read, write_once
from embed_066 import verify_part
from prepare_058 import sha
from prepare_066 import bind_execution
from prepare_067 import PARENT, ROOT, verify


def child_metadata(old: Document, root: Path, parent: Path, identity: str) -> Document:
    return {
        **old,
        "execution_lock_sha256": sha(root / "execution-lock.json"),
        "source_plan_sha256": sha(root / "source-plan.json"),
        "reused_reference_vectors": True,
        "new_reference_inference_performed": False,
        "latency_origin": "original_066_reference_extraction",
        "original_metadata_sha256": sha(parent / "parts" / (identity + ".json")),
        "original_npz_sha256": sha(parent / "parts" / (identity + ".npz")),
        "original_execution_lock_sha256": old["execution_lock_sha256"],
        "original_source_plan_sha256": old["source_plan_sha256"],
    }


def validate_reuse(root: Path = ROOT) -> Document:
    verify(root)
    receipt = read(root / "reuse-receipt.json")
    assert receipt["code_sha256"] == sha(Path(__file__))
    assert receipt["execution_lock_sha256"] == sha(root / "execution-lock.json")
    assert receipt["source_plan_sha256"] == sha(root / "source-plan.json")
    assert len(receipt["entries"]) == 2 and receipt["reused_reference_vectors"] == 4
    sources = read(root / "source-plan.json")["sources"][1:]
    assert sources == read(PARENT / "source-plan.json")["sources"][1:]
    for source, row in zip(sources, receipt["entries"], strict=True):
        identity = source["song_id"]
        assert identity == row["song_id"]
        verify_part(PARENT, source)
        old_path = PARENT / "parts" / (identity + ".json")
        original = root / "inputs/reused-originals" / (identity + ".json")
        assert sha(original) == sha(old_path) == row["original_metadata_sha256"]
        expected = child_metadata(read(original), root, PARENT, identity)
        assert read(root / "parts" / (identity + ".json")) == expected
        assert sha(root / "parts" / (identity + ".npz")) == expected["original_npz_sha256"]
        verify_part(root, source)
    return receipt


def reuse(root: Path = ROOT) -> Document:
    if (root / "reuse-receipt.json").exists():
        return {**validate_reuse(root), "reused": True}
    verify(root)
    bind_execution(root)
    sources = read(root / "source-plan.json")["sources"][1:]
    assert sources == read(PARENT / "source-plan.json")["sources"][1:]
    originals = root / "inputs/reused-originals"
    originals.mkdir(parents=True, exist_ok=True)
    (root / "parts").mkdir(exist_ok=True)
    entries = []
    for source in sources:
        verify_part(PARENT, source)
        identity = source["song_id"]
        old_path = PARENT / "parts" / (identity + ".json")
        original = originals / (identity + ".json")
        target = root / "parts" / (identity + ".npz")
        for src, dest in ((old_path, original), (old_path.with_suffix(".npz"), target)):
            if not dest.exists():
                shutil.copy2(src, dest)
            assert sha(src) == sha(dest)
        metadata = child_metadata(read(original), root, PARENT, identity)
        write_once(target.with_suffix(".json"), metadata)
        verify_part(root, source)
        entries.append({"song_id": identity, "original_metadata_sha256": sha(original)})
    receipt = {
        "code_sha256": sha(Path(__file__)),
        "execution_lock_sha256": sha(root / "execution-lock.json"),
        "source_plan_sha256": sha(root / "source-plan.json"),
        "reused_reference_vectors": 4,
        "new_model_inferences": 0,
        "entries": entries,
    }
    write_once(root / "reuse-receipt.json", receipt)
    validate_reuse(root)
    return {**receipt, "reused": False}


if __name__ == "__main__":
    print(json.dumps(reuse()), flush=True)
