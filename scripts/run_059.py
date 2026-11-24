"""Run only the preregistered reference sections with the existing bounded extractor."""

from __future__ import annotations

import argparse
import json
import shutil
from datetime import UTC, datetime
from pathlib import Path

from audit_049 import Document, read, write_once
from audit_059 import ROOT
from embed_056 import run as extract
from prepare_056 import bind_execution
from prepare_058 import sha
from prepare_059 import verify


def bind(root: Path) -> Document:
    verify(root)
    code = {
        str(Path(name).resolve()): sha(Path(name))
        for name in (
            "scripts/run_059.py",
            "scripts/evaluate_059.py",
            "scripts/embed_056.py",
            "scripts/prepare_056.py",
            "scripts/evaluate_056.py",
            "scripts/evaluate_054.py",
            "scripts/raw_045_adapter.py",
            "scripts/spike_033.py",
            "src/setlister/pipeline/reference_windows.py",
            "src/setlister/pipeline/calibration_policy.py",
            "src/setlister/pipeline/raw_distance.py",
            "src/setlister/pipeline/recognition_eval.py",
        )
    }
    conditions = {
        "manifest_sha256": sha(root / "manifest.json"),
        "baseline_reference_sha256": sha(root / "inputs/baseline058/references.npz"),
        "source_plan_sha256": sha(root / "source-plan.json"),
        "model_plan_sha256": sha(root / "model-plan.json"),
        "code": code,
        "threshold": 0.6007872819900513,
        "threshold_refitted": False,
        "role": "posthoc_exploratory_development",
        "service_approved": False,
    }
    path = root / "pilot-execution-lock.json"
    if path.exists():
        assert read(path)["conditions"] == conditions, "locked code or reference inputs changed"
        assert sha(path) == read(root / "pilot-execution-lock-receipt.json")["lock_sha256"]
    else:
        assert not list((root / "parts").glob("*.npz")), "both code locks must precede extraction"
        write_once(path, {"conditions": conditions, "locked_at": datetime.now(UTC).isoformat()})
        write_once(root / "pilot-execution-lock-receipt.json", {"lock_sha256": sha(path)})
        for source in code:
            shutil.copy2(source, root / "provenance" / Path(source).name)
    bind_execution(root)
    return read(path)


def run(root: Path = ROOT, limit: int = 2, max_seconds: float = 480) -> Document:
    assert 1 <= limit <= 2 and 0 < max_seconds <= 480
    assert shutil.disk_usage(root).free >= 500 * 1024**2
    assert shutil.disk_usage(Path.cwd().anchor).free >= 500 * 1024**2
    bind(root)
    before = set((root / "errors").glob("*.json"))
    result = extract(root, limit, max_seconds)
    assert result["failed"] == 0 and set((root / "errors").glob("*.json")) == before
    assert not list((root / "temporary").rglob("*"))
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--limit", type=int, default=2)
    parser.add_argument("--max-seconds", type=float, default=480)
    options = parser.parse_args()
    print(json.dumps(run(options.root, options.limit, options.max_seconds)), flush=True)
