"""Apply the approved provider-ID policy as a derived interpretation, preserving every original."""

from __future__ import annotations

import argparse
import copy
import json
import shutil
from datetime import UTC, datetime
from pathlib import Path

from audit_049 import Document, read, write_once
from prepare_058 import sha
from prepare_060 import verify as verify_source

from setlister.catalog.models import CatalogEntry
from setlister.pipeline.blind_pilot import ResolvedKind
from setlister.pipeline.calibration_identity import resolve_calibration_identity
from setlister.pipeline.label_review import ReviewSpan
from setlister.pipeline.recognition_eval import rank_of
from setlister.pipeline.review_search import ReviewSearchAlias

ROOT = Path("E:/TrackSync/experiments/review-061")
SOURCE = Path("E:/TrackSync/experiments/review-060")
DECISION = Path("E:/TrackSync/experiments/decisions/061-catalog-membership-policy-accepted.json")


def provider_aliases(catalog: list[CatalogEntry], plan: list[Document]) -> list[ReviewSearchAlias]:
    entries = {entry.song_id: entry for entry in catalog}
    assert len(entries) == len(catalog) and {row["song_id"] for row in plan} == set(entries)
    aliases = []
    for row in plan:
        entry = entries[row["song_id"]]
        provider = row["provider_metadata"]
        assert row["catalog_entry"] == entry.model_dump(mode="json")
        assert row["itunes_track_id"] == provider["trackId"] == entry.itunes_track_id
        aliases.extend(
            (
                ReviewSearchAlias(
                    song_id=entry.song_id, title=provider["trackName"], artist=provider["artistName"]
                ),
                ReviewSearchAlias(song_id=entry.song_id, title=entry.title, artist=entry.artist),
            )
        )
    return aliases


def derive(rows: list[Document], catalog: list[CatalogEntry], plan: list[Document]) -> Document:
    aliases = provider_aliases(catalog, plan)
    by_id = {entry.song_id: entry for entry in catalog}
    derived = copy.deepcopy(rows)
    connections, decisions = [], []
    for row in derived:
        original = copy.deepcopy(row["strict_resolved"])
        row["original_metadata_identity"] = copy.deepcopy(row["resolved"])
        row["resolved"] = original
        if original["kind"] == "unknown":
            span = ReviewSpan.model_validate(row["original_span"])
            candidate = resolve_calibration_identity(span, catalog, aliases)
            linked = candidate.kind == ResolvedKind.KNOWN
            decision = {
                "identity": row["identity"],
                "original_identity": original,
                "candidate": candidate.model_dump(mode="json"),
                "status": "connected" if linked else "kept_original",
                "selection_used_model_scores": False,
            }
            if linked:
                assert candidate.song_id is not None
                row["resolved"] = candidate.model_dump(mode="json")
                connection = {
                    **decision,
                    "provider_namespace": "apple_itunes_track_id",
                    "provider_track_id": by_id[candidate.song_id].itunes_track_id,
                    "human_declared_title": span.title,
                    "human_declared_artist": span.artist,
                }
                connections.append(connection)
            decisions.append(decision)
        song_id = row["resolved"]["song_id"]
        for name in ("raw", "cosine"):
            row[name + "_expected_rank"] = rank_of(row[name + "_ranking"], song_id) if song_id else None
    assert all(
        row["original_span"] == before["original_span"]
        and row["strict_resolved"] == before["strict_resolved"]
        and all(row[name + "_ranking"] == before[name + "_ranking"] for name in ("raw", "cosine"))
        for row, before in zip(derived, rows, strict=True)
    )
    return {
        "rows": derived,
        "connections": connections,
        "outside_decisions": decisions,
        "role": "posthoc_exploratory_development",
        "primary_view": "provider_id_derived",
        "human_labels_modified": False,
        "new_human_labels": 0,
        "new_model_inferences": 0,
        "service_approved": False,
        "independent_evaluation": False,
    }


def verify(root: Path) -> Document:
    manifest = read(root / "manifest.json")
    receipt = read(root / "derivation-receipt.json")
    assert sha(root / "manifest.json") == receipt["manifest_sha256"]
    for name, digest in manifest["inputs"].items():
        assert sha(root / name) == digest, "derived frozen input changed: " + name
    for name, digest in manifest["external"].items():
        assert sha(Path(name)) == digest, "source/decision/code changed: " + name
    assert sha(root / "derived-labels.json") == receipt["derived_sha256"]
    return manifest


def prepare(root: Path = ROOT) -> Document:
    if (root / "manifest.json").exists():
        verify(root)
        return {"reused": True}
    assert not root.exists(), "new derived interpretation requires a new root"
    verify_source(SOURCE)
    receipt = read(SOURCE / "analysis-receipt.json")
    assert all(sha(SOURCE / name) == digest for name, digest in receipt["outputs"].items())
    assert read(SOURCE / "mlflow-input-manifest.json")["analysis/policy-analysis.json"] == sha(
        SOURCE / "policy-analysis.json"
    )
    decision = read(DECISION)
    assert decision["status"] == "accepted" and decision["provider_namespace"] == "apple_itunes_track_id"
    assert decision["applies_to_new_derived_interpretation_only"] and decision["original_records_preserved"]
    source = read(SOURCE / "policy-analysis.json")
    catalog = [
        CatalogEntry.model_validate(row)
        for row in read(SOURCE / "inputs/prior-packet.json")["payload"]["catalog"]
    ]
    plan = json.loads((SOURCE / "inputs/prior-provider-plan.json").read_bytes())
    result = derive(source["rows"], catalog, plan)
    assert len(result["rows"]) == 24
    root.mkdir(parents=True)
    (root / "inputs").mkdir()
    (root / "provenance").mkdir()
    copies = {
        "inputs/source-analysis.json": SOURCE / "policy-analysis.json",
        "inputs/source-analysis-receipt.json": SOURCE / "analysis-receipt.json",
        "inputs/provider-plan.json": SOURCE / "inputs/prior-provider-plan.json",
        "inputs/catalog-packet.json": SOURCE / "inputs/prior-packet.json",
        "inputs/source-mlflow-receipt.json": SOURCE / "mlflow-receipt.json",
        "inputs/decision.json": DECISION,
        "groups.json": SOURCE / "groups.json",
        "references.npz": SOURCE / "references.npz",
        "model-plan.json": SOURCE / "model-plan.json",
        "source-protocol.json": SOURCE / "protocol.json",
    }
    for name, path in copies.items():
        shutil.copy2(path, root / name)
    result["decision_sha256"] = sha(DECISION)
    result["frozen_provider_plan_sha256"] = sha(SOURCE / "inputs/prior-provider-plan.json")
    write_once(root / "derived-labels.json", result)
    write_once(
        root / "protocol.json",
        {
            "role": "posthoc_exploratory_development",
            "primary_view": "provider_id_derived",
            "primary_cohort": "pooled",
            "user_authorized_provider_id_connection": True,
            "decision_sha256": sha(DECISION),
            "target_empirical_precision": 0.95,
            "human_labels_modified": False,
            "new_human_labels": 0,
            "new_model_inferences": 0,
            "independent_evaluation": False,
            "service_approved": False,
        },
    )
    external = {str(path.resolve()): sha(path) for path in copies.values()}
    for name in (
        "scripts/derive_061.py",
        "specs/061-provider-id-derived-calibration/contract.md",
        "src/setlister/pipeline/calibration_identity.py",
        "src/setlister/pipeline/blind_pilot.py",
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
        },
    )
    write_once(
        root / "derivation-receipt.json",
        {"manifest_sha256": sha(root / "manifest.json"), "derived_sha256": sha(root / "derived-labels.json")},
    )
    verify(root)
    return {
        "reused": False,
        "windows": 24,
        "connected": len(result["connections"]),
        "outside_checked": len(result["outside_decisions"]),
        "new_inferences": 0,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT)
    print(json.dumps(prepare(parser.parse_args().root)))
