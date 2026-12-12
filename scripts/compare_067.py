"""Replay the fixed comparison with explicit new versus reused reference accounting."""

from __future__ import annotations

import json
from pathlib import Path

from audit_049 import Document, read, write_once
from compare_066 import compare
from prepare_058 import sha
from prepare_067 import ROOT
from reuse_067 import validate_reuse


def compare_recovery(root: Path = ROOT) -> Document:
    validate_reuse(root)
    result = compare(root)
    succeeded = any(
        row["song_id"] == "it1534620183" and row["status"] == "success" for row in result["source_statuses"]
    )
    accounting = {
        "code_sha256": sha(Path(__file__)),
        "comparison_receipt_sha256": sha(root / "comparison-receipt.json"),
        "reuse_receipt_sha256": sha(root / "reuse-receipt.json"),
        "new_model_inferences": 2 if succeeded else 0,
        "new_inferences_accounting_basis": "completed saved reference vectors; partial attempts separate",
        "reused_reference_vectors": 4,
        "baseline_relative_additional_reference_vectors": result["new_reference_vectors"],
        "reused_query_vectors": 8 if result["comparison_executed"] else 0,
        "new_query_inferences": 0,
        "original_failed_condition_modified": False,
        "service_approved": False,
    }
    write_once(root / "recovery-accounting.json", accounting)
    assert read(root / "recovery-accounting.json") == accounting
    return result


if __name__ == "__main__":
    result = compare_recovery()
    print(
        json.dumps({k: v for k, v in result.items() if k not in ("rows", "baseline_replay_checks")}),
        flush=True,
    )
