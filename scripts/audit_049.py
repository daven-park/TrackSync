"""Append a confirmed-identity diagnostic using stored ranks and decisions, without re-scoring."""

from __future__ import annotations

import argparse
import hashlib
import json
from datetime import UTC, datetime
from pathlib import Path

from pydantic import JsonValue

from setlister.pipeline.recognition_eval import rank_metrics

DEFAULT_ROOT = Path("E:/TrackSync/experiments/review-049")
AUDIT = Path("E:/TrackSync/experiments/review-047-identity-audit")
CONFIRMATION = AUDIT / "confirmation-20261124T005357693444Z.json"
Document = dict[str, JsonValue]


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read(path: Path) -> Document:
    value = json.loads(path.read_text(encoding="utf-8"))
    assert isinstance(value, dict), "JSON object required"
    return value


def write_once(path: Path, value: Document) -> None:
    if path.exists():
        assert read(path) == value, "existing artifact differs"
        return
    with path.open("x", encoding="utf-8") as file:
        json.dump(value, file, ensure_ascii=False, indent=2, allow_nan=False)


def summarize(rows: list[Document]) -> Document:
    kinds = {
        kind: sum(row["kind"] == kind for row in rows)
        for kind in ("known", "unknown", "non_singing", "unresolved", "ambiguous")
    }
    known = [row for row in rows if row["kind"] == "known"]
    summary: Document = {
        "windows": len(rows),
        "kinds": kinds,
        "identity_sources": {
            source: sum(row["identity_source"] == source for row in rows)
            for source in ("original_known", "confirmed_after_test", "still_declared_outside", "excluded")
        },
        "service_approved": False,
        "whole_segmentation_evaluated": False,
    }
    for distance in ("raw", "cosine"):
        ranks = [row[f"{distance}_expected_rank"] for row in known]
        summary[f"{distance}_known_rank"] = {
            **rank_metrics(ranks).model_dump(mode="json"),
            "top1_hits": sum(rank == 1 for rank in ranks),
            "top5_hits": sum(rank <= 5 for rank in ranks),
        }
    policies: Document = {}
    for policy in ("raw_pilot", "legacy_cosine"):
        accepted = correct = wrong = rejected = unknown = non_singing = excluded = 0
        for row in rows:
            decision = row[policy]
            accept = decision["accepted"]
            kind = row["kind"]
            if kind in ("unresolved", "ambiguous"):
                excluded += accept
                continue
            accepted += accept
            if kind == "known":
                correct += accept and decision["song_id"] == row["song_id"]
                wrong += accept and decision["song_id"] != row["song_id"]
                rejected += not accept
            elif kind == "unknown":
                unknown += accept
            else:
                non_singing += accept
        policies[policy] = {
            "accepted_labeled": accepted,
            "correct_known": correct,
            "wrong_known": wrong,
            "known_rejected": rejected,
            "unknown_false_accepts": unknown,
            "non_singing_false_accepts": non_singing,
            "excluded_window_accepts": excluded,
            "observed_precision": correct / accepted if accepted else None,
            "known_correct_fill": correct / len(known) if known else None,
            "unknown_false_accept_rate": unknown / kinds["unknown"] if kinds["unknown"] else None,
            "non_singing_false_accept_rate": non_singing / kinds["non_singing"]
            if kinds["non_singing"]
            else None,
        }
    summary["policies"] = policies
    return summary


def run(
    root: Path,
    primary_path: Path,
    proposal_path: Path,
    confirmation_path: Path,
    catalog_path: Path,
    protected_path: Path,
) -> Document:
    protected = read(protected_path)["protected"]
    assert all(sha(Path(name)) == digest for name, digest in protected.items()), "protected original changed"
    paths = {
        "primary": primary_path,
        "proposal": proposal_path,
        "confirmation": confirmation_path,
        "catalog": catalog_path,
        "protected_manifest": protected_path,
        "analysis_code": Path(__file__),
        "lock": primary_path.parent / "configuration-lock.json",
        "primary_receipt": primary_path.parent / "test-evaluation-receipt.json",
    }
    inputs = {name: {"path": str(path.resolve()), "sha256": sha(path)} for name, path in paths.items()}
    manifest = {"inputs": inputs, "post_test": True, "independent_evaluation": False}
    if (root / "receipt.json").exists():
        saved = read(root / "receipt.json")
        assert read(root / "manifest.json") == manifest, "diagnostic inputs changed"
        assert saved["manifest_sha256"] == sha(root / "manifest.json")
        assert all(sha(root / name) == digest for name, digest in saved["outputs"].items()), (
            "diagnostic changed"
        )
        return {**saved, "reused": True}
    primary, proposal, confirmation = read(primary_path), read(proposal_path), read(confirmation_path)
    receipt = read(paths["primary_receipt"])
    assert receipt["evaluations"] == 1 and receipt["result_sha256"] == sha(primary_path)
    assert receipt["inputs"]["lock_sha256"] == sha(paths["lock"])
    assert proposal["primary_result_sha256"] == confirmation["primary_result_sha256"] == sha(primary_path)
    assert confirmation["proposal_sha256"] == sha(proposal_path)
    assert confirmation["source"] == "explicit_user_reply_in_current_conversation"
    assert confirmation["confirmation_after_primary_results_seen"] is True
    assert confirmation["not_an_independent_re_evaluation"] is True
    assert confirmation["question_context"] and confirmation["user_reply"]
    assert datetime.fromisoformat(confirmation["recorded_at"]).utcoffset() is not None
    proposals = {item["identity"]: item for item in proposal["proposals"]}
    confirmations = {item["identity"]: item for item in confirmation["confirmed"]}
    assert len(proposals) == len(proposal["proposals"]) > 0
    assert len(confirmations) == len(confirmation["confirmed"]) and set(confirmations) == set(proposals)
    catalog = {song["song_id"]: song for song in read(catalog_path)["payload"]["catalog"]}
    primary_rows = {row["identity"]: row for row in primary["rows"]}
    assert len(primary_rows) == len(primary["rows"]) and set(confirmations) <= set(primary_rows)
    for identity, item in confirmations.items():
        assert item["human_confirmation"] == "confirmed_by_user_reply"
        assert item["used_to_change_primary_evaluation"] is False
        assert {k: v for k, v in item.items() if k != "human_confirmation"} == {
            k: v for k, v in proposals[identity].items() if k != "human_confirmation"
        }, "confirmation differs from proposal"
        song = catalog[item["proposed_song_id"]]
        assert song["title"] == item["canonical_title"] and song["artist"] == item["canonical_artist"]
        row = primary_rows[identity]
        assert row["resolved"]["kind"] == "unknown" and row["resolved"]["song_id"] is None
        assert row["original_span"]["title"] == item["original_title"]
        assert row["original_span"]["artist"] == item["original_artist"]
    rows: list[Document] = []
    for original in primary["rows"]:
        identity = original["identity"]
        kind, song_id = original["resolved"]["kind"], original["resolved"]["song_id"]
        source = (
            "original_known"
            if kind == "known"
            else "still_declared_outside"
            if kind == "unknown"
            else "excluded"
        )
        if identity in confirmations:
            kind, song_id, source = (
                "known",
                confirmations[identity]["proposed_song_id"],
                "confirmed_after_test",
            )
        row = {
            "identity": identity,
            "original_span": original["original_span"],
            "primary_resolution": original["resolved"],
            "kind": kind,
            "song_id": song_id,
            "identity_source": source,
            "raw_pilot": original["raw_pilot"],
            "legacy_cosine": original["legacy_cosine"],
        }
        for distance, policy in (("raw", "raw_pilot"), ("cosine", "legacy_cosine")):
            ids = [pair[0] for pair in original[f"{distance}_ranking"]]
            assert len(ids) == len(set(ids)) == len(catalog) and set(ids) == set(catalog), (
                "incomplete ranking"
            )
            decision = original[policy]
            assert type(decision["accepted"]) is bool
            assert decision["song_id"] == (ids[0] if decision["accepted"] else None), (
                "stored decision mismatch"
            )
            expected = original["resolved"]["song_id"]
            assert original[f"{distance}_expected_rank"] == (ids.index(expected) + 1 if expected else None)
            row[f"{distance}_expected_rank"] = ids.index(song_id) + 1 if song_id else None
            row[f"{distance}_top1_song_id"] = ids[0]
        rows.append(row)
    diagnostic = {
        "primary_summary": primary["summary"],
        "post_test_summary": summarize(rows),
        "rows": rows,
        "post_test": True,
        "independent_evaluation": False,
        "inference_executed": False,
        "service_approved": False,
        "acceptance_decisions_reused_unchanged": True,
    }
    mapping = {
        "confirmation_sha256": sha(confirmation_path),
        "user_reply": confirmation["user_reply"],
        "confirmed": confirmation["confirmed"],
        "primary_result_unchanged": True,
        "post_test": True,
    }
    root.mkdir(parents=True, exist_ok=True)
    for name, value in (
        ("manifest.json", manifest),
        ("identity-mapping.json", mapping),
        ("diagnostic.json", diagnostic),
    ):
        write_once(root / name, value)
    saved = {
        "created_at": datetime.now(UTC).isoformat(),
        "manifest_sha256": sha(root / "manifest.json"),
        "outputs": {name: sha(root / name) for name in ("identity-mapping.json", "diagnostic.json")},
        "new_inferences": 0,
        "primary_evaluations_added": 0,
        "diagnostic_computations": 1,
    }
    write_once(root / "receipt.json", saved)
    assert all(sha(Path(name)) == digest for name, digest in protected.items()), "protected original changed"
    return {**saved, "reused": False}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=DEFAULT_ROOT)
    parser.add_argument(
        "--primary", type=Path, default=Path("E:/TrackSync/experiments/review-047/test-results.json")
    )
    parser.add_argument("--proposal", type=Path, default=AUDIT / "proposal.json")
    parser.add_argument("--confirmation", type=Path, default=CONFIRMATION)
    parser.add_argument(
        "--catalog", type=Path, default=Path("E:/TrackSync/experiments/review-046/review-data.json")
    )
    parser.add_argument(
        "--protected-manifest",
        type=Path,
        default=Path("E:/TrackSync/experiments/review-048/baseline/manifest.json"),
    )
    args = parser.parse_args()
    print(
        json.dumps(
            run(
                args.root,
                args.primary,
                args.proposal,
                args.confirmation,
                args.catalog,
                args.protected_manifest,
            )
        )
    )
