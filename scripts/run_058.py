"""Bind the finished evaluator before extracting only the sealed test queries."""

from __future__ import annotations

import argparse
import json
import shutil
from pathlib import Path

from audit_049 import Document, read, write_once
from embed_045 import run as extract
from prepare_058 import DEFAULT_ROOT, sha, verify


def lock(root: Path) -> Document:
    verify(root)
    code = {
        str(Path(name).resolve()): sha(Path(name))
        for name in (
            "scripts/run_058.py",
            "scripts/evaluate_058.py",
            "scripts/evaluate_056.py",
            "scripts/evaluate_054.py",
            "scripts/embed_045.py",
            "scripts/raw_045_adapter.py",
            "scripts/spike_033.py",
            "src/setlister/pipeline/raw_distance.py",
            "src/setlister/pipeline/recognition_eval.py",
            "src/setlister/pipeline/calibration_policy.py",
            "src/setlister/pipeline/precision_validation.py",
        )
    }
    conditions = {
        "protocol_sha256": sha(root / "protocol.json"),
        "reference_sha256": sha(root / "references.npz"),
        "embedding_code_sha256": sha(root / "embedding-code.json"),
        "input_sha256": sha(root / "manifest.json"),
        "threshold": 0.6007872819900513,
        "code": code,
        "policy_fitted_in_this_run": False,
        "service_approved": False,
        "source_role": "test",
    }
    path = root / "configuration-lock.json"
    if path.exists():
        assert read(path) == conditions, "locked execution code or inputs changed"
        assert sha(path) == read(root / "configuration-lock-receipt.json")["lock_sha256"]
    else:
        assert not list((root / "parts/test").glob("*.npz")), "execution lock must precede extraction"
        write_once(path, conditions)
        write_once(root / "configuration-lock-receipt.json", {"lock_sha256": sha(path)})
        for name in code:
            shutil.copy2(name, root / "provenance" / Path(name).name)
    return conditions


def run(root: Path, limit: int, max_seconds: float) -> None:
    assert 1 <= limit <= 4 and 0 < max_seconds <= 480
    lock(root)
    assert shutil.disk_usage(root).free >= 500 * 1024**2
    assert shutil.disk_usage(Path.cwd().anchor).free >= 500 * 1024**2
    errors_before = set((root / "errors").glob("*.json"))
    extract(root, "queries", "test", limit, max_seconds)
    assert set((root / "errors").glob("*.json")) == errors_before, "extraction failed; diagnostics preserved"
    assert not list((root / "temporary").rglob("*"))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=DEFAULT_ROOT)
    parser.add_argument("--limit", type=int, default=4)
    parser.add_argument("--max-seconds", type=float, default=480)
    options = parser.parse_args()
    run(options.root, options.limit, options.max_seconds)
    print(json.dumps({"model_training": False, "new_reference_inferences": 0}), flush=True)
