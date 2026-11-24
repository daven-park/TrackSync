"""Run bounded calibration-only extraction through the frozen official adapter."""

from __future__ import annotations

import argparse
import json
import shutil
from pathlib import Path

from audit_049 import Document, read, sha, write_once
from embed_045 import query_items, run, stem, verify_part
from identity_054 import freeze
from prepare_054 import DEFAULT_ROOT


def prepare_run_lock(root: Path) -> None:
    freeze(root)
    protocol = read(root / "protocol.json")
    assert protocol["role"] == "calibration" and protocol["independent_evaluation"] is False
    conditions = {
        "pre_inference_lock_sha256": sha(root / "pre-inference-lock.json"),
        "identity_resolution_receipt_sha256": sha(root / "identity-resolution-receipt.json"),
        "embedding_code_sha256": sha(root / "embedding-code.json"),
        "wrapper_sha256": sha(Path(__file__)),
        "split": "calibration",
        "stage": "queries",
        "reference_inferences": 0,
    }
    path = root / "run-control-lock.json"
    if not path.exists():
        assert not list((root / "parts").rglob("*.npz")), "run control must precede extraction"
        shutil.copy2(__file__, root / "provenance" / Path(__file__).name)
    write_once(path, conditions)
    write_once(root / "run-control-lock-receipt.json", {"lock_sha256": sha(path)})


def run_extraction(root: Path, limit: int, max_seconds: float) -> Document:
    assert 1 <= limit <= 4 and 30 <= max_seconds <= 480, "bounded extraction required"
    prepare_run_lock(root)
    assert read(root / "protocol.json")["synthetic"] is False, (
        "synthetic fixtures must never run real inference"
    )
    run(root, "queries", "calibration", limit, max_seconds)
    prepare_run_lock(root)
    items = query_items(root, "calibration")
    completed = 0
    for item in items:
        path = root / "parts/calibration" / f"{stem(str(item['identity']))}.npz"
        if path.exists():
            verify_part(path, root)
            completed += 1
    return {"completed": completed, "total": len(items), "reference_inferences": 0}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=DEFAULT_ROOT)
    parser.add_argument("--limit", type=int, default=1)
    parser.add_argument("--max-seconds", type=float, default=480)
    args = parser.parse_args()
    print(json.dumps(run_extraction(args.root, args.limit, args.max_seconds)))
