"""Replay fixed local gates on frozen development vectors, never on invented gold."""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import subprocess
import unicodedata
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import numpy.typing as npt
from assist_037 import write_json
from compare_042 import records_and_actions, snapshot_path
from diagnose_042 import read_json, sha, verify_inputs
from pydantic import JsonValue

from setlister.pipeline.window_acceptance import WindowPolicy, WindowVote, decide_window, supported_spans

DEFAULT_ROOT = Path("E:/TrackSync/experiments/review-043")
DEFAULT_SOURCE = Path("E:/TrackSync/experiments/review-042")
MODULE = Path(__file__).resolve().parent.parent / "src/setlister/pipeline/window_acceptance.py"


def frozen_inputs(root: Path, source: Path) -> WindowPolicy:
    verify_inputs(source)
    policy = WindowPolicy()
    dependencies = [
        source / "manifest.json",
        source / "protocol.json",
        source / "inputs/export.json",
        source / "reference-plan.json",
        source / "results/clews.json",
        source / "results/cqtnet.json",
        source / "references/clews/expanded.npz",
        source / "references/cqtnet/expanded.npz",
        Path(__file__).resolve(),
        MODULE,
    ]
    dependencies.extend(source / row["snapshot"] for row in read_json(source / "manifest.json")["files"])
    files = [{"path": str(path.resolve()), "sha256": sha(path)} for path in dependencies]
    if (root / "manifest.json").exists():
        manifest = read_json(root / "manifest.json")
        assert manifest["files"] == files, "frozen dependencies changed"
        assert manifest["protocol_sha256"] == sha(root / "protocol.json"), "protocol changed"
        assert read_json(root / "protocol.json")["window_policy"] == policy.model_dump(mode="json")
        return policy
    root.mkdir(parents=True, exist_ok=True)
    protocol = {
        "created_at": datetime.now(UTC).isoformat(),
        "dataset_role": "assisted_development_diagnostic",
        "eligible_for_independent_test": False,
        "window_policy": policy.model_dump(mode="json"),
        "window_seconds": 20,
        "hop_seconds": 10,
        "distance": "l2_normalized_cosine",
        "training": False,
        "threshold_tuning": False,
        "primary_scope": "original_reviewed_20s_preview",
        "gold_outside_preview": False,
        "proxy_role": "counterfactual_unknown_proxy",
        "proxy_is_real_unknown": False,
        "official_raw_distance": "blocked_normalized_cache",
        "support_envelope_is_vocal_boundary": False,
        "source_root": str(source.resolve()),
        "code_commit": subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip(),
    }
    write_json(root / "protocol.json", protocol)
    write_json(root / "manifest.json", {"files": files, "protocol_sha256": sha(root / "protocol.json")})
    (root / "provenance").mkdir(exist_ok=True)
    for path in (Path(__file__), MODULE):
        shutil.copy2(path, root / "provenance" / path.name)
    return policy


def canonical(value: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFKC", value).casefold() if c.isalnum())


def alias_group(song: str, export: dict[str, JsonValue], plan: list[dict[str, JsonValue]]) -> list[str]:
    entry = next(row for row in export["catalog"] if row["song_id"] == song)
    provider = next((row for row in plan if row["reviewed_song_id"] == song), None)
    title, artist, track = entry["title"], entry["artist"], entry.get("itunes_track_id")
    if provider is not None:
        title = provider["provider_metadata"]["trackName"]
        artist = provider["provider_metadata"]["artistName"]
        track = provider["itunes_track_id"]
    result = {song}
    for row in export["catalog"]:
        same_track = track is not None and row.get("itunes_track_id") == track
        same_pair = canonical(row["title"]) == canonical(title) and canonical(row["artist"]) == canonical(
            artist
        )
        if same_track or same_pair:
            result.add(row["song_id"])
    return sorted(result)


def rankings(
    queries: npt.NDArray[np.float32], refs: npt.NDArray[np.float32], ids: list[str]
) -> list[list[tuple[str, float]]]:
    matrix = queries @ refs.T
    songs = sorted(set(ids))
    names = np.asarray(ids)
    scores = np.stack([matrix[:, names == song].max(axis=1) for song in songs], axis=1)
    order = np.argsort(-scores, axis=1, kind="stable")
    return [[(songs[i], float(row[i])) for i in indices] for row, indices in zip(scores, order, strict=True)]


def run(root: Path, source: Path) -> None:
    policy = frozen_inputs(root, source)
    records, actions = records_and_actions(source)
    latest = {a.item_id: a for a in sorted(actions, key=lambda a: a.recorded_at)}
    export = read_json(source / "inputs/export.json")
    plan = json.loads((source / "reference-plan.json").read_text(encoding="utf-8"))
    refs: dict[str, tuple[npt.NDArray[np.float32], list[str]]] = {}
    for model in ("clews", "cqtnet"):
        with np.load(source / "references" / model / "expanded.npz", allow_pickle=False) as data:
            vectors, ids = data["vectors"].copy(), data["ids"].tolist()
        assert len(set(ids)) == 405 and np.allclose(np.linalg.norm(vectors, axis=1), 1, atol=1e-5)
        refs[model] = vectors, ids
    base_ids = set(read_json(source / "inputs/config.json")["catalog"][i]["song_id"] for i in range(400))
    results: list[dict[str, JsonValue]] = []
    summaries: dict[str, JsonValue] = {}
    for condition in ("base", "expanded"):
        rows: list[dict[str, JsonValue]] = []
        known, accepted, correct, wrong, unreviewed_accepted, unsure_accepted = 0, 0, 0, 0, 0, 0
        span_count, supported_items, total_windows, accepted_windows = 0, 0, 0, 0
        for record in sorted(records, key=lambda r: r.candidate.item_id):
            item = record.candidate.item_id
            with np.load(snapshot_path(source, f"/vectors/{item}.npz"), allow_pickle=False) as data:
                windows = data["windows"].copy() + record.candidate.start
                query = {model: data[model].copy() for model in refs}
            ranked = {}
            for model, (vectors, ids) in refs.items():
                mask = np.asarray([condition == "expanded" or song in base_ids for song in ids])
                ranked[model] = rankings(query[model], vectors[mask], np.asarray(ids)[mask].tolist())
            votes = [
                WindowVote(
                    start=float(w[0]),
                    end=float(w[1]),
                    song_id=c[0][0],
                    score=c[0][1],
                    second_score=c[1][1],
                    secondary_id=q[0][0],
                )
                for w, c, q in zip(windows, ranked["clews"], ranked["cqtnet"], strict=True)
            ]
            decisions = [decide_window(v, policy) for v in votes]
            spans = supported_spans(votes, policy)
            preview_indices = np.flatnonzero(
                np.isclose(windows[:, 0], record.preview_start, atol=1e-3, rtol=0)
            )
            assert len(preview_indices) == 1
            preview_index = int(preview_indices[0])
            action = latest.get(item)
            song_id = (
                action.song_id
                if action is not None and action.decision.value in ("confirm", "correct")
                else None
            )
            local = decisions[preview_index]
            if song_id is not None:
                known += 1
                if local.accepted:
                    accepted += 1
                    correct += votes[preview_index].song_id == song_id
                    wrong += votes[preview_index].song_id != song_id
            elif local.accepted:
                if action is None:
                    unreviewed_accepted += 1
                else:
                    unsure_accepted += 1
            span_count += len(spans)
            supported_items += bool(spans)
            total_windows += len(votes)
            accepted_windows += sum(d.accepted for d in decisions)
            window_rows = [
                {
                    **vote.model_dump(mode="json"),
                    **decision.model_dump(mode="json"),
                    "clews_top5": c[:5],
                    "cqtnet_top5": q[:5],
                    "is_reviewed_preview": index == preview_index,
                    "human_scope": "reviewed_preview_only"
                    if index == preview_index and song_id
                    else "unlabeled",
                }
                for index, (vote, decision, c, q) in enumerate(
                    zip(votes, decisions, ranked["clews"], ranked["cqtnet"], strict=True)
                )
            ]
            row = {
                "item_id": item,
                "video_id": record.candidate.video_id,
                "human_decision": action.decision.value if action else "unreviewed",
                "expected_preview_song": song_id,
                "preview_index": preview_index,
                "windows": window_rows,
                "supported_spans": [s.model_dump(mode="json") for s in spans],
            }
            rows.append(row)
        summaries[condition] = {
            "candidates": len(rows),
            "query_windows": total_windows,
            "accepted_windows_unlabeled_outside_preview": accepted_windows,
            "supported_spans": span_count,
            "candidates_with_support": supported_items,
            "reviewed_preview_song_n": known,
            "reviewed_preview_accepted": accepted,
            "reviewed_preview_correct": correct,
            "reviewed_preview_wrong": wrong,
            "reviewed_preview_abstained": known - accepted,
            "preview_accepted_unreviewed": unreviewed_accepted,
            "preview_accepted_unsure": unsure_accepted,
            "observed_reviewed_precision": correct / accepted if accepted else None,
        }
        results.append({"condition": condition, "rows": rows})
    proxies: list[dict[str, JsonValue]] = []
    for record in sorted(records, key=lambda r: r.candidate.item_id):
        action = latest.get(record.candidate.item_id)
        if action is None or action.decision.value not in ("confirm", "correct"):
            continue
        excluded = alias_group(action.song_id, export, plan)
        with np.load(
            snapshot_path(source, f"/vectors/{record.candidate.item_id}.npz"), allow_pickle=False
        ) as data:
            selected = np.flatnonzero(
                np.isclose(
                    data["windows"][:, 0] + record.candidate.start, record.preview_start, atol=1e-3, rtol=0
                )
            )
            ranks = {}
            for model, (vectors, ids) in refs.items():
                mask = np.asarray([song not in excluded for song in ids])
                ranks[model] = rankings(data[model][selected], vectors[mask], np.asarray(ids)[mask].tolist())[
                    0
                ]
        c, q = ranks["clews"], ranks["cqtnet"]
        vote = WindowVote(
            start=record.preview_start,
            end=record.preview_end,
            song_id=c[0][0],
            score=c[0][1],
            second_score=c[1][1],
            secondary_id=q[0][0],
        )
        proxies.append(
            {
                "item_id": record.candidate.item_id,
                "excluded_song_ids": excluded,
                "all_expected_reference_windows_removed": True,
                "alias_completeness_guaranteed": False,
                "role": "counterfactual_unknown_proxy",
                "clews_top5": c[:5],
                "cqtnet_top5": q[:5],
                "threshold_only_accepts": vote.score >= policy.threshold,
                "local_gate": decide_window(vote, policy).model_dump(mode="json"),
            }
        )
    assert len(records) == 83 and len(proxies) == 6
    output = {
        "protocol_sha256": sha(root / "protocol.json"),
        "summary": summaries,
        "conditions": results,
        "withheld_song_proxies": proxies,
        "proxy_summary": {
            "n": len(proxies),
            "threshold_only_accepts": sum(p["threshold_only_accepts"] for p in proxies),
            "local_gate_accepts": sum(p["local_gate"]["accepted"] for p in proxies),
        },
        "official_raw_distance": "blocked_normalized_cache",
        "eligible_for_independent_test": False,
    }
    encoded = (json.dumps(output, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    destination = root / "results.json"
    if destination.exists():
        assert destination.read_bytes() == encoded, "non-deterministic replay"
    else:
        destination.write_bytes(encoded)
    verify_inputs(source)
    print(
        json.dumps(
            {
                "summary": summaries,
                "proxy_summary": output["proxy_summary"],
                "results_sha256": hashlib.sha256(encoded).hexdigest(),
            }
        ),
        flush=True,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=DEFAULT_ROOT)
    parser.add_argument("--source", type=Path, default=DEFAULT_SOURCE)
    options = parser.parse_args()
    run(options.root, options.source)
