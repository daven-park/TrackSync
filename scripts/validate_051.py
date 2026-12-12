"""Demonstrate that consumed, retrospective evidence cannot pass a prospective precision gate."""

from __future__ import annotations

import argparse
import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Literal

from audit_049 import Document, read, sha, write_once
from audit_049 import run as verify_audit

from setlister.pipeline.precision_validation import (
    AcceptedCase,
    CaseLabel,
    EvidenceRole,
    PrecisionEvidence,
    evaluate_precision,
)

DEFAULT_ROOT = Path("E:/TrackSync/experiments/review-051")
SOURCE = Path("E:/TrackSync/experiments/review-049")
DECISION = Path("E:/TrackSync/experiments/review-050/service-target-decision.json")


def generate(root: Path, policy: Literal["legacy_cosine", "raw_pilot"] = "legacy_cosine") -> Document:
    if policy not in ("legacy_cosine", "raw_pilot"):
        raise ValueError("only frozen 047 acceptance policies can be projected")
    upstream = read(SOURCE / "manifest.json")["inputs"]
    assert (
        verify_audit(
            SOURCE,
            *(
                Path(upstream[name]["path"])
                for name in ("primary", "proposal", "confirmation", "catalog", "protected_manifest")
            ),
        )["reused"]
        is True
    )
    decision = read(DECISION)
    assert decision["selected_target_precision"] == 0.95 and decision["service_approved"] is False
    files = [
        SOURCE / name
        for name in ("manifest.json", "receipt.json", "diagnostic.json", "identity-mapping.json")
    ]
    files += [
        DECISION,
        Path(upstream["catalog"]["path"]),
        Path(__file__),
        Path("src/setlister/pipeline/precision_validation.py"),
    ]
    inputs = {str(file.resolve()): sha(file) for file in files}
    manifest = {
        "inputs": inputs,
        "policy": policy,
        "target_precision": 0.95,
        "confidence_level": 0.95,
        "scope": "retrospective_projection_not_independent_evaluation",
    }
    if (root / "receipt.json").exists():
        saved = read(root / "receipt.json")
        assert read(root / "manifest.json") == manifest, "gate input binding changed"
        assert saved["manifest_sha256"] == sha(root / "manifest.json")
        assert all(sha(root / name) == digest for name, digest in saved["outputs"].items()), (
            "gate output changed"
        )
        return {**saved, "reused": True}
    diagnostic = read(SOURCE / "diagnostic.json")
    assert diagnostic["post_test"] is True and diagnostic["independent_evaluation"] is False
    labels = {
        "known": CaseLabel.KNOWN,
        "unknown": CaseLabel.OUTSIDE,
        "non_singing": CaseLabel.NON_SINGING,
        "unresolved": CaseLabel.UNRESOLVED,
        "ambiguous": CaseLabel.UNRESOLVED,
    }
    cases = []
    for row in diagnostic["rows"]:
        accepted = row[policy]
        if not accepted["accepted"]:
            continue
        cases.append(
            AcceptedCase(
                case_id=row["identity"],
                source_id=row["identity"].split(":")[0],
                predicted_song_id=accepted["song_id"],
                label=labels[row["kind"]],
                expected_song_id=row["song_id"] if row["kind"] == "known" else None,
            )
        )
    catalog = read(Path(upstream["catalog"]["path"]))["payload"]["catalog"]
    seen_sources = tuple(sorted({row["identity"].split(":")[0] for row in diagnostic["rows"]}))
    evidence = PrecisionEvidence(
        cases=tuple(cases),
        reference_song_ids=tuple(song["song_id"] for song in catalog),
        role=EvidenceRole.POST_TEST,
        development_source_ids=seen_sources,
        consumed=True,
        labels_blind_and_sealed=False,
        policy_locked_before_test=True,
        probability_sampled=False,
        independence_attested=False,
        fixed_sample_size=True,
        provenance_verified=True,
    )
    gate = evaluate_precision(evidence)
    assert not gate.precision_gate_passed and not gate.service_approved
    root.mkdir(parents=True, exist_ok=True)
    for name, value in (
        ("manifest.json", manifest),
        ("evidence.json", evidence.model_dump(mode="json")),
        ("gate.json", gate.model_dump(mode="json")),
    ):
        write_once(root / name, value)
    saved = {
        "created_at": datetime.now(UTC).isoformat(),
        "manifest_sha256": sha(root / "manifest.json"),
        "outputs": {name: sha(root / name) for name in ("evidence.json", "gate.json")},
        "new_inferences": 0,
        "new_test_evaluations": 0,
        "new_labels": 0,
        "precision_gate_passed": False,
    }
    write_once(root / "receipt.json", saved)
    return {**saved, "reused": False}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=DEFAULT_ROOT)
    parser.add_argument("--policy", choices=("legacy_cosine", "raw_pilot"), default="legacy_cosine")
    options = parser.parse_args()
    print(json.dumps(generate(options.root, options.policy)))
