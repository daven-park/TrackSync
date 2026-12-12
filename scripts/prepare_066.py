"""Freeze the preselected Music expansion and sealed queries before any new reference inference."""

from __future__ import annotations

import importlib.metadata
import json
import shutil
from datetime import UTC, datetime
from pathlib import Path

from audit_049 import Document, read, write_once
from prepare_058 import sha
from prepare_065_bilingual import ROOT as PLAN
from prepare_065_bilingual import verify as verify_plan

ROOT = Path("E:/TrackSync/experiments/review-066")
GOLD = Path("E:/TrackSync/experiments/review-064")


def verify(root: Path = ROOT) -> Document:
    manifest = read(root / "manifest.json")
    assert sha(root / "manifest.json") == read(root / "input-receipt.json")["manifest_sha256"]
    assert all(sha(root / name) == value for name, value in manifest["inputs"].items())
    assert all(sha(Path(name)) == value for name, value in manifest["external"].items())
    return manifest


def prepare(root: Path = ROOT) -> Document:
    if (root / "manifest.json").exists():
        verify(root)
        return {"reused": True, "sources": 3}
    assert not root.exists()
    plan = verify_plan()
    assert plan["candidate_songs"] == 408 and plan["candidate_rows"] == 816
    assert len(plan["sources"]) == 3 and all(row["status"] == "ready" for row in plan["sources"])
    assert read(PLAN / "mlflow-input-manifest.json")["plan/source-plan.json"] == sha(
        PLAN / "source-plan.json"
    )
    assert read(GOLD / "mlflow-input-manifest.json")["diagnostic/diagnosis.json"] == sha(
        GOLD / "diagnosis.json"
    )
    root.mkdir(parents=True)
    for name in ("inputs", "provenance", "inputs/queries"):
        (root / name).mkdir(parents=True, exist_ok=True)
    copies = {
        "source-plan.json": PLAN / "source-plan.json",
        "catalog-candidate.json": PLAN / "catalog-candidate.json",
        "base-references.npz": PLAN / "base-references.npz",
        "model-plan.json": PLAN / "model-plan.json",
        "condition.json": PLAN / "condition.json",
        "inputs/source-plan-manifest.json": PLAN / "manifest.json",
        "inputs/source-plan-mlflow.json": PLAN / "mlflow-receipt.json",
        "inputs/diagnosis064.json": GOLD / "diagnosis.json",
        "inputs/sealed-review.json": GOLD / "inputs/sealed-review.json",
        "inputs/gold-mlflow.json": GOLD / "mlflow-receipt.json",
    }
    for path in (GOLD / "inputs/source063/private/queries").glob("*.npz"):
        copies["inputs/queries/" + path.name] = path
    assert len([name for name in copies if name.startswith("inputs/queries/")]) == 8
    for name, source in copies.items():
        shutil.copy2(source, root / name)
    write_once(
        root / "protocol.json",
        {
            "created_at": datetime.now(UTC).isoformat(),
            "role": "posthoc_development_reference_expansion",
            "threshold": read(root / "condition.json")["threshold"],
            "planned_new_reference_vectors": 6,
            "new_query_inferences": 0,
            "model_training": False,
            "service_approved": False,
            "independent_evaluation": False,
            "partial_failure_comparison_allowed": False,
        },
    )
    external = {str(path.resolve()): sha(path) for path in copies.values()}
    for path in (Path(__file__), Path("specs/066-coverage-reference-comparison/contract.md")):
        external[str(path.resolve())] = sha(path)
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


def bind_execution(root: Path) -> Document:
    verify(root)
    model = read(root / "model-plan.json")
    for field in ("checkpoint", "configuration"):
        assert sha(Path(model[field])) == model[field + "_sha256"]
    assert all(sha(Path(name)) == value for name, value in model["official_files"].items())
    paths = [Path("scripts/embed_066.py"), Path("scripts/raw_045_adapter.py"), Path("scripts/spike_033.py")]
    lock = {
        "manifest_sha256": sha(root / "manifest.json"),
        "code": {str(path.resolve()): sha(path) for path in paths},
        "packages": {
            name: importlib.metadata.version(name)
            for name in ("torch", "numpy", "librosa", "soundfile", "yt-dlp", "nnAudio", "omegaconf")
        },
        "precision": "float32; seed33; batch1",
    }
    target = root / "execution-lock.json"
    if target.exists():
        assert read(target) == lock, "inference implementation or environment changed"
    else:
        assert not list((root / "parts").glob("*.npz"))
        write_once(target, lock)
        for path in paths:
            shutil.copy2(path, root / "provenance" / path.name)
    return lock


if __name__ == "__main__":
    print(json.dumps(prepare()), flush=True)
