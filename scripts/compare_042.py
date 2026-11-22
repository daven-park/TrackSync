"""Controlled 400 versus expanded reference replay on frozen, reviewed development data."""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import tempfile
import time
from pathlib import Path

import httpx
import numpy as np
from assist_037 import DraftRecord, write_json
from diagnose_042 import DEFAULT_ROOT, read_json, sha, verify_inputs
from pydantic import JsonValue

from setlister.pipeline.assisted_review import ReviewAction
from setlister.pipeline.build_catalog_index import decode_to_wav, download
from setlister.pipeline.recognition_eval import chunk_windows, rank_metrics, rank_of, song_scores
from setlister.pipeline.review_diagnostics import reviewed_summary


def snapshot_path(root: Path, ending: str) -> Path:
    matches = [
        root / row["snapshot"]
        for row in read_json(root / "manifest.json")["files"]
        if row["source"].replace("\\", "/").endswith(ending)
    ]
    assert len(matches) == 1, ending
    return matches[0]


def records_and_actions(root: Path) -> tuple[list[DraftRecord], list[ReviewAction]]:
    records = [
        DraftRecord.model_validate_json((root / row["snapshot"]).read_text(encoding="utf-8"))
        for row in read_json(root / "manifest.json")["files"]
        if "/candidates/" in row["source"].replace("\\", "/")
    ]
    known = {record.candidate.item_id for record in records}
    actions = [
        ReviewAction.model_validate(a)
        for a in read_json(root / "inputs/export.json")["actions"]
        if a["item_id"] in known
    ]
    return records, actions


def compare(root: Path, model: str, limit: int) -> None:
    import soundfile as sf
    import torch
    from spike_033 import Options, sony_adapter

    verify_inputs(root)
    protocol = read_json(root / "protocol.json")
    assert (
        protocol["distance"] == "l2_normalized_cosine" and protocol["window"] == 20 and protocol["hop"] == 10
    )
    records, actions = records_and_actions(root)
    latest = {a.item_id: a for a in sorted(actions, key=lambda a: a.recorded_at)}
    with np.load(snapshot_path(root, f"/{model}/w20h10/refs.npz"), allow_pickle=False) as data:
        base_vectors, base_ids = data["vectors"].copy(), data["ids"].copy()
    assert len(set(base_ids.tolist())) == 400
    for record in records:
        with np.load(
            snapshot_path(root, f"/vectors/{record.candidate.item_id}.npz"), allow_pickle=False
        ) as data:
            ranked = song_scores(data[model], base_vectors, base_ids.tolist())
        expected = record.top5 if model == "clews" else record.secondary_top5
        assert [row[0] for row in ranked[:5]] == [row[0] for row in expected], record.candidate.item_id
        assert np.allclose([row[1] for row in ranked[:5]], [row[1] for row in expected], atol=1e-6, rtol=0)
    print(f"{model}: reproduced {len(records)} original top5 rankings", flush=True)
    parts = root / "references" / model
    parts.mkdir(parents=True, exist_ok=True)
    shutil.copy2(__file__, root / "provenance/compare_042.py")
    if (parts / "model.json").exists():
        previous_model = read_json(parts / "model.json")
        assert previous_model["protocol_sha256"] == sha(root / "protocol.json")
        assert previous_model["plan_sha256"] == sha(root / "reference-plan.json")
    (root / "temporary").mkdir(exist_ok=True)
    plan = json.loads((root / "reference-plan.json").read_text(encoding="utf-8"))
    todo = [
        row
        for row in plan
        if row["status"] == "ready"
        and not (
            parts / (hashlib.sha256(row["reviewed_song_id"].encode()).hexdigest()[:20] + ".npz")
        ).exists()
    ]
    torch.set_num_threads(2)
    adapter = sony_adapter(Options(model=model, device="cuda"), model) if todo else None
    if adapter is not None:
        write_json(
            parts / "model.json",
            {
                "model": model,
                "device": adapter.device,
                "gpu": adapter.gpu,
                "provenance": adapter.provenance,
                "torch_version": str(torch.__version__),
                "protocol_sha256": sha(root / "protocol.json"),
                "plan_sha256": sha(root / "reference-plan.json"),
                "script_sha256": sha(Path(__file__)),
            },
        )
    with httpx.Client(timeout=30, follow_redirects=True) as http:
        for row in todo[:limit]:
            assert shutil.disk_usage(root).free > 500 * 1024 * 1024
            stem = hashlib.sha256(row["reviewed_song_id"].encode()).hexdigest()[:20]
            began = time.perf_counter()
            try:
                with tempfile.TemporaryDirectory(dir=root / "temporary") as temporary:
                    source, wav = Path(temporary) / "preview", Path(temporary) / "preview.wav"
                    download(row["preview_url"], source, http)
                    source_sha = sha(source)
                    decode_to_wav(source, wav)
                    decoded_sha = sha(wav)
                    duration = sf.info(wav).duration
                    windows = chunk_windows(duration, window=20, hop=10)
                    assert adapter is not None
                    vectors = adapter.embed(wav, windows)
                np.savez_compressed(parts / (stem + ".npz"), vectors=vectors, windows=np.asarray(windows))
                write_json(
                    parts / (stem + ".json"),
                    {
                        "song_id": row["reviewed_song_id"],
                        "itunes_track_id": row["itunes_track_id"],
                        "source_sha256": source_sha,
                        "decoded_sha256": decoded_sha,
                        "preview_duration": duration,
                        "windows": windows,
                        "elapsed_seconds": time.perf_counter() - began,
                        "status": "done",
                        "vectors_sha256": sha(parts / (stem + ".npz")),
                        "raw_audio_retained": False,
                    },
                )
                print(f"{model} reference {row['reviewed_song_id']}: {vectors.shape}", flush=True)
            except Exception as error:
                write_json(
                    parts / (stem + ".error.json"),
                    {
                        "song_id": row["reviewed_song_id"],
                        "status": "failed",
                        "error": f"{type(error).__name__}: {error}",
                        "elapsed_seconds": time.perf_counter() - began,
                    },
                )
                print(f"{model} failed {row['reviewed_song_id']}: {error}", flush=True)
    additions = []
    ids = []
    for row in plan:
        stem = hashlib.sha256(row["reviewed_song_id"].encode()).hexdigest()[:20]
        path = parts / (stem + ".npz")
        if path.exists():
            assert sha(path) == read_json(parts / (stem + ".json"))["vectors_sha256"]
            with np.load(path, allow_pickle=False) as data:
                additions.append(data["vectors"].copy())
                ids.extend([row["reviewed_song_id"]] * len(data["vectors"]))
    expanded_vectors = np.concatenate([base_vectors, *additions])
    expanded_ids = [*base_ids.tolist(), *ids]
    assert np.array_equal(expanded_vectors[: len(base_vectors)], base_vectors)
    assert expanded_ids[: len(base_ids)] == base_ids.tolist()
    np.savez_compressed(parts / "expanded.npz", vectors=expanded_vectors, ids=np.asarray(expanded_ids))
    rows: list[dict[str, JsonValue]] = []
    for record in records:
        candidate = record.candidate
        with np.load(snapshot_path(root, f"/vectors/{candidate.item_id}.npz"), allow_pickle=False) as data:
            query = data[model]
            matched = np.flatnonzero(
                np.isclose(data["windows"][:, 0] + candidate.start, record.preview_start, atol=1e-3, rtol=0)
            )
            assert len(matched) == 1
            preview = query[matched]
            conditions = {}
            for name, references, reference_ids in (
                ("base", base_vectors, base_ids.tolist()),
                ("expanded", expanded_vectors, expanded_ids),
            ):
                full = song_scores(query, references, reference_ids)
                local = song_scores(preview, references, reference_ids)
                selected_windows = np.asarray(reference_ids)[(query @ references.T).argmax(axis=1)]
                agreement = float(np.mean(selected_windows == full[0][0]))
                action = latest.get(candidate.item_id)
                expected_id = (
                    action.song_id
                    if action is not None and action.decision.value in ("confirm", "correct")
                    else None
                )
                conditions[name] = {
                    "full_top5": full[:5],
                    "preview_top5": local[:5],
                    "full_window_agreement": agreement,
                    "full_expected_rank": rank_of(full, expected_id) if expected_id is not None else None,
                    "preview_expected_rank": rank_of(local, expected_id) if expected_id is not None else None,
                }
            rows.append(
                {
                    "item_id": candidate.item_id,
                    "human_decision": latest[candidate.item_id].decision.value
                    if candidate.item_id in latest
                    else "unreviewed",
                    **conditions,
                }
            )
    summary = {}
    for condition in ("base", "expanded"):
        for scope in ("preview", "full"):
            ranks = [
                row[condition][scope + "_expected_rank"]
                for row in rows
                if row["human_decision"] in ("confirm", "correct")
            ]
            summary[condition + "_" + scope] = rank_metrics(ranks).model_dump(mode="json")
    write_json(
        root / "results" / (model + ".json"),
        {
            "model": model,
            "base_songs": len(set(base_ids)),
            "expanded_songs": len(set(expanded_ids)),
            "base_prefix_equal": True,
            "original_rankings_reproduced": len(records),
            "summary": summary,
            "rows": rows,
            "expanded_sha256": sha(parts / "expanded.npz"),
            "protocol_sha256": sha(root / "protocol.json"),
        },
    )
    assert not list((root / "temporary").iterdir())
    verify_inputs(root)
    print(
        json.dumps({"model": model, "summary": summary, "expanded_songs": len(set(expanded_ids))}), flush=True
    )


def combine(root: Path) -> None:
    records, actions = records_and_actions(root)
    models = {
        model: {row["item_id"]: row for row in read_json(root / "results" / (model + ".json"))["rows"]}
        for model in ("clews", "cqtnet")
    }
    comparisons = {}
    transitions = []
    for condition in ("base", "expanded"):
        candidates = []
        for record in records:
            identity = record.candidate.item_id
            primary = models["clews"][identity][condition]
            secondary = models["cqtnet"][identity][condition]
            candidates.append(
                record.candidate.model_copy(
                    update={
                        "top1_id": primary["full_top5"][0][0],
                        "top2_id": primary["full_top5"][1][0],
                        "score": primary["full_top5"][0][1],
                        "second_score": primary["full_top5"][1][1],
                        "secondary_id": secondary["full_top5"][0][0],
                        "window_agreement": primary["full_window_agreement"],
                    }
                )
            )
        comparisons[condition] = reviewed_summary(candidates, actions).model_dump(mode="json")
        from setlister.pipeline.assisted_review import triage

        if condition == "expanded":
            transitions = [
                {
                    "item_id": record.candidate.item_id,
                    "before": record.triage.model_dump(mode="json"),
                    "after": triage(candidate).model_dump(mode="json"),
                    "reviewed": record.candidate.item_id in {a.item_id for a in actions},
                }
                for record, candidate in zip(records, candidates, strict=True)
            ]
    write_json(
        root / "results/comparison.json",
        {
            "dataset_role": "assisted_development_diagnostic",
            "eligible_for_independent_test": False,
            "full_candidate_acceptance": comparisons,
            "transitions": transitions,
            "scope": "labeled_preview_identity_does_not_certify_full_candidate",
        },
    )
    verify_inputs(root)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=DEFAULT_ROOT)
    parser.add_argument("--model", choices=["clews", "cqtnet", "combine"], required=True)
    parser.add_argument("--limit", type=int, default=5)
    options = parser.parse_args()
    combine(options.root) if options.model == "combine" else compare(
        options.root, options.model, options.limit
    )


if __name__ == "__main__":
    main()
