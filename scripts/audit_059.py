"""Trace legacy preview references without rewriting the consumed fresh-pilot evidence."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import numpy.typing as npt
from audit_049 import Document, read, write_once
from embed_045 import stem
from prepare_058 import sha, verify

BASE = Path("E:/TrackSync/experiments/review-058")
ROOT = Path("E:/TrackSync/experiments/review-059")
ORIGINAL = Path("E:/TrackSync/experiments/review-054/reference-plan.json")
PARTS = Path("E:/TrackSync/experiments/review-045/parts/refs")
SONGS = ("it378048661", "it1806264606", "s014", "it1337476500")
RESULT_SHA = "d2f7538f8ab073b6e0f2c17419482331315757ef5066992dc00da1ef98bdc3a0"
REFERENCE_SHA = "065843a0ca65e3193a80dd61090c10a4a0d7ca2378569cd4dabfa6a4d9cf47d8"


def reference_evidence(
    plan: list[Document], raw: npt.NDArray[np.float32], ids: list[str], parts: Path
) -> list[Document]:
    evidence = []
    for song_id in SONGS:
        original = next(row for row in plan if row["song_id"] == song_id)
        path = parts / (stem(song_id) + ".npz")
        metadata = read(path.with_suffix(".json"))
        assert sha(path) == metadata["npz_sha256"]
        assert metadata["identity"] == song_id and metadata["stage"] == "refs"
        assert metadata["source_url"] == original["preview_url"]
        assert metadata["raw_audio_retained"] is False
        assert 29.5 <= metadata["decoded_duration"] <= 30.05
        duration = metadata["decoded_duration"]
        expected_windows = [[0.0, 20.0], [duration - 20.0, duration]]
        assert metadata["windows"] == expected_windows
        indices = [index for index, identity in enumerate(ids) if identity == song_id]
        assert len(indices) == 2
        with np.load(path, allow_pickle=False) as data:
            legacy = data["raw"]
            assert legacy.dtype == np.float32 and legacy.shape == (2, 1024)
            assert np.isfinite(legacy).all()
            assert raw[indices].tobytes() == legacy.tobytes(), "legacy reference rows differ"
            norms = np.linalg.norm(legacy.astype(np.float64), axis=1)
            assert (norms > 0).all()
        provider = original["provider_metadata"]
        assert provider["trackId"] == original["itunes_track_id"]
        evidence.append(
            {
                "song_id": song_id,
                "group": "control" if song_id == SONGS[-1] else "missed_known",
                "original": original,
                "legacy_part": str(path),
                "legacy_npz_sha256": sha(path),
                "legacy_metadata_sha256": sha(path.with_suffix(".json")),
                "reference_indices": indices,
                "reference_vectors": 2,
                "raw_norms": norms.tolist(),
                "vectors_identical_to_legacy_parts": True,
                "preview_relative_windows": expected_windows,
                "preview_position_in_full_track_known": False,
                "provider_text_has_replacement_character": "\ufffd"
                in json.dumps(original, ensure_ascii=False),
                "audio_identity_listening_verified": False,
                "cause_confirmed": False,
            }
        )
    return evidence


def audit(root: Path = ROOT) -> Document:
    verify(BASE)
    assert sha(BASE / "pilot-results.json") == RESULT_SHA
    assert sha(BASE / "references.npz") == REFERENCE_SHA
    assert read(BASE / "consumed-test.json")["do_not_reuse_as_new_test"] is True
    result = read(BASE / "pilot-results.json")
    assert len(result["rows"]) == 12 and result["new_test_consumed"]
    with np.load(BASE / "references.npz", allow_pickle=False) as data:
        raw, ids = data["raw"].copy(), data["ids"].tolist()
    assert raw.shape == (810, 1024) and len(set(ids)) == 405
    references = reference_evidence(json.loads(ORIGINAL.read_bytes()), raw, ids, PARTS)
    cases = []
    inputs = {
        str(path.resolve()): sha(path) for path in (BASE / "pilot-results.json", ORIGINAL, Path(__file__))
    }
    for row in references:
        path = Path(row["legacy_part"])
        for source in (path, path.with_suffix(".json")):
            inputs[str(source)] = sha(source)
    for row in result["rows"]:
        for suffix in (".npz", ".json"):
            path = BASE / "parts/test" / (stem(row["identity"]) + suffix)
            inputs[str(path)] = sha(path)
        assert len(row["cosine_ranking"]) == len(row["raw_ranking"]) == 405
        if row["resolved"]["kind"] == "known":
            assert row["resolved"]["song_id"] in SONGS
            cases.append(
                {
                    key: row[key]
                    for key in (
                        "identity",
                        "original_span",
                        "resolved",
                        "raw_expected_rank",
                        "cosine_expected_rank",
                        "raw_top5",
                        "cosine_top5",
                        "accepted",
                        "correct_known",
                    )
                }
            )
    assert len(cases) == 5
    path = root / "audit-receipt.json"
    if path.exists():
        receipt = read(path)
        assert receipt["inputs"] == inputs
        assert sha(root / "audit.json") == receipt["audit_sha256"]
        return {**receipt, "reused": True}
    root.mkdir(parents=True, exist_ok=True)
    assert not (root / "audit.json").exists(), "partial audit requires investigation"
    write_once(
        root / "audit.json",
        {
            "role": "posthoc_exploratory_development",
            "target_selection_used_consumed_pilot_outcomes": True,
            "new_query_inferences": 0,
            "new_reference_inferences": 0,
            "model_training": False,
            "human_labels_rewritten": False,
            "service_approved": False,
            "references": references,
            "known_cases": cases,
            "primary_summary": result["summary"],
            "interpretation": "Legacy vectors are valid and unchanged; local preview windows do not "
            "establish full-track coverage. Metadata/section/platform changes remain confounded "
            "without further controls.",
        },
    )
    receipt = {"inputs": inputs, "audit_sha256": sha(root / "audit.json")}
    write_once(path, receipt)
    return {**receipt, "reused": False}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT)
    print(json.dumps(audit(parser.parse_args().root)))
