"""Reproduce consumed-test retrieval from stored vectors without changing labels or model outputs."""

from __future__ import annotations

import argparse
import hashlib
import json
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
from audit_049 import Document, read, sha, write_once

from setlister.pipeline.retrieval_diagnostics import diagnose_query

DEFAULT_ROOT = Path("E:/TrackSync/experiments/review-050")
SOURCE = Path("E:/TrackSync/experiments/review-047")
AUDIT = Path("E:/TrackSync/experiments/review-049")
REFERENCES = Path("E:/TrackSync/experiments/review-045/parts/refs")
PROTECTED = Path("E:/TrackSync/experiments/review-048/baseline/manifest.json")
TARGET = "it1806264606"


def stem(identity: str) -> str:
    return hashlib.sha256(identity.encode()).hexdigest()[:24]


def generate(root: Path, source: Path = SOURCE) -> Document:
    protected = read(PROTECTED)["protected"]
    assert all(sha(Path(name)) == digest for name, digest in protected.items()), "protected input changed"
    source_paths = [
        source / name
        for name in (
            "test-results.json",
            "test-evaluation-receipt.json",
            "configuration-lock.json",
            "references.npz",
            "reference-manifest.json",
            "reference-plan.json",
        )
    ]
    source_paths += sorted((source / "parts/test").glob("*"))
    source_paths += [
        AUDIT / name for name in ("diagnostic.json", "manifest.json", "receipt.json", "identity-mapping.json")
    ]
    source_paths += [REFERENCES / (stem(TARGET) + suffix) for suffix in (".npz", ".json")]
    source_paths += [
        PROTECTED,
        Path(__file__),
        Path("src/setlister/pipeline/retrieval_diagnostics.py"),
        Path("src/setlister/pipeline/raw_distance.py"),
        Path("src/setlister/pipeline/recognition_eval.py"),
    ]
    inputs = {str(path.resolve()): sha(path) for path in source_paths}
    manifest = {"inputs": inputs, "scope": "development_failure_diagnostic", "source_test_consumed": True}
    if (root / "receipt.json").exists():
        saved = read(root / "receipt.json")
        assert read(root / "manifest.json") == manifest, "diagnostic input changed"
        assert saved["manifest_sha256"] == sha(root / "manifest.json")
        assert saved["diagnostic_sha256"] == sha(root / "diagnostic.json"), "diagnostic output changed"
        return {**saved, "reused": True}
    primary, post_test = read(source / "test-results.json"), read(AUDIT / "diagnostic.json")
    assert sha(source / "test-results.json") == read(AUDIT / "manifest.json")["inputs"]["primary"]["sha256"]
    assert sha(AUDIT / "diagnostic.json") == read(AUDIT / "receipt.json")["outputs"]["diagnostic.json"]
    assert sha(source / "references.npz") == read(source / "reference-manifest.json")["reference_sha256"]
    primary_receipt = read(source / "test-evaluation-receipt.json")
    assert primary_receipt["evaluations"] == 1 and primary_receipt["result_sha256"] == sha(
        source / "test-results.json"
    )
    assert primary_receipt["inputs"]["lock_sha256"] == sha(source / "configuration-lock.json")
    with np.load(source / "references.npz", allow_pickle=False) as archive:
        references, ids = archive["raw"].copy(), archive["ids"].tolist()
    plan = json.loads((source / "reference-plan.json").read_text(encoding="utf-8"))
    catalog = {item["song_id"]: item for item in plan}
    assert len(catalog) == len(plan) == len(set(ids)) and set(catalog) == set(ids)
    identity_rows = {row["identity"]: row for row in post_test["rows"]}
    assert len(identity_rows) == len(primary["rows"]) == post_test["post_test_summary"]["windows"]
    maximum_error = {"raw": 0.0, "cosine": 0.0}
    comparisons: list[Document] = []
    target: Document | None = None
    for original in primary["rows"]:
        identity = original["identity"]
        part = source / "parts/test" / (stem(identity) + ".npz")
        metadata = read(part.with_suffix(".json"))
        assert sha(part) == metadata["npz_sha256"]
        assert primary_receipt["inputs"]["queries"][part.name]["npz"] == sha(part)
        assert primary_receipt["inputs"]["queries"][part.name]["metadata"] == sha(part.with_suffix(".json"))
        with np.load(part, allow_pickle=False) as archive:
            query = archive["raw"].copy()
            assert query.shape == (1, references.shape[1])
            assert np.allclose(np.linalg.norm(query.astype(np.float64), axis=1), archive["norms"], rtol=1e-8)
        expected = identity_rows[identity]["song_id"]
        # Unknown windows use an arbitrary reference anchor only to share the scoring path; it is not a label.
        diagnosis = diagnose_query(query[0], references, ids, expected or ids[0])
        for name, current in (("raw", diagnosis.raw_ranking), ("cosine", diagnosis.cosine_ranking)):
            old = original[name + "_ranking"]
            assert [item[0] for item in current] == [item[0] for item in old], (
                f"{identity}: {name} rank order changed"
            )
            difference = np.abs(np.array([item[1] for item in current]) - np.array([item[1] for item in old]))
            assert np.allclose([item[1] for item in current], [item[1] for item in old], atol=1e-6, rtol=1e-7)
            maximum_error[name] = max(maximum_error[name], float(difference.max()))
        comparisons.append(
            {
                "identity": identity,
                "expected_song_id": expected,
                "identity_source": identity_rows[identity]["identity_source"],
                "raw_rank": diagnosis.expected_raw_rank if expected else None,
                "cosine_rank": diagnosis.expected_cosine_rank if expected else None,
                "raw_decision_unchanged": original["raw_pilot"],
                "cosine_decision_unchanged": original["legacy_cosine"],
                "raw_ranking": diagnosis.raw_ranking,
                "cosine_ranking": diagnosis.cosine_ranking,
            }
        )
        if expected != TARGET:
            continue
        assert target is None, "target query must be unique"
        reference_part = REFERENCES / (stem(TARGET) + ".npz")
        reference_meta = read(reference_part.with_suffix(".json"))
        assert sha(reference_part) == reference_meta["npz_sha256"]
        indices = [index for index, name in enumerate(ids) if name == TARGET]
        with np.load(reference_part, allow_pickle=False) as archive:
            assert np.array_equal(archive["raw"], references[indices]), "reference rows do not match part"
            assert np.allclose(
                np.linalg.norm(archive["raw"].astype(np.float64), axis=1), archive["norms"], rtol=1e-8
            )
        provider = catalog[TARGET]["provider_metadata"]
        entry = catalog[TARGET]["catalog_entry"]
        assert provider["trackId"] == entry["itunes_track_id"]
        assert catalog[TARGET]["preview_url"] == reference_meta["source_url"] == provider["previewUrl"]
        neighbors = set(name for name, _ in diagnosis.raw_ranking[:5] + diagnosis.cosine_ranking[:5]) | {
            TARGET
        }
        chunks = [chunk.model_dump(mode="json") for chunk in diagnosis.chunks if chunk.song_id in neighbors]
        maximum_residual = max(
            abs(chunk.raw_distance - chunk.radial_term - chunk.directional_term) for chunk in diagnosis.chunks
        )
        assert maximum_residual < 1e-10
        target = {
            "identity": identity,
            "song_id": TARGET,
            "catalog_entry": entry,
            "provider_metadata": provider,
            "provider_identity_exact": {
                "title": entry["title"] == provider["trackName"],
                "artist": entry["artist"] == provider["artistName"],
            },
            "raw_rank": diagnosis.expected_raw_rank,
            "cosine_rank": diagnosis.expected_cosine_rank,
            "query_norm": float(np.linalg.norm(query.astype(np.float64))),
            "reference_part_matches_aggregate": True,
            "reference_windows": reference_meta["windows"],
            "reference_count": len(indices),
            "preview_duration": reference_meta["decoded_duration"],
            "full_track_metadata_duration": provider["trackTimeMillis"] / 1000,
            "preview_duration_fraction": reference_meta["decoded_duration"]
            / (provider["trackTimeMillis"] / 1000),
            "preview_song_offset_known": False,
            "audio_content_listened_by_agent": False,
            "query_duration": metadata["decoded_duration"],
            "query_requested_window": metadata["requested_window"],
            "source_and_decoded_hashes_recorded": True,
            "maximum_geometry_residual": maximum_residual,
            "chunks": chunks,
            "target_reference_indices": indices,
            "neighbors": [{"song_id": name, **catalog[name]["catalog_entry"]} for name in sorted(neighbors)],
            "raw_decision_unchanged": original["raw_pilot"],
            "cosine_decision_unchanged": original["legacy_cosine"],
        }
    assert target is not None
    diagnostic = {
        "parity": {
            "windows": len(comparisons),
            "songs": len(catalog),
            "reference_windows": len(ids),
            "song_rank_order_identical": True,
            "maximum_absolute_difference": maximum_error,
            "atol": 1e-6,
            "rtol": 1e-7,
        },
        "rows": comparisons,
        "target": target,
        "new_inferences": 0,
        "independent_evaluation": False,
        "source_test_consumed": True,
        "service_approved": False,
        "primary_result_unchanged": True,
        "limitations": [
            "preview offset in full song unknown",
            "audio content not listened by agent",
            "retrieval error is not explained solely by normalization",
            "no new acceptance rule selected",
        ],
    }
    root.mkdir(parents=True, exist_ok=True)
    write_once(root / "manifest.json", manifest)
    write_once(root / "diagnostic.json", diagnostic)
    receipt = {
        "created_at": datetime.now(UTC).isoformat(),
        "manifest_sha256": sha(root / "manifest.json"),
        "diagnostic_sha256": sha(root / "diagnostic.json"),
        "stored_vector_recalculations": len(comparisons),
        "new_inferences": 0,
        "primary_evaluations_added": 0,
    }
    write_once(root / "receipt.json", receipt)
    assert all(sha(Path(name)) == digest for name, digest in protected.items())
    return {**receipt, "reused": False}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=DEFAULT_ROOT)
    parser.add_argument("--source", type=Path, default=SOURCE)
    options = parser.parse_args()
    print(json.dumps(generate(options.root, options.source)))
