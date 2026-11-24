"""Draw one fixed accepted-frame sample and expose only its first blind review batch."""

from __future__ import annotations

import json
import math
import random
from pathlib import Path

import numpy as np
from audit_049 import Document, read, write_once
from blind_044 import verify_packet
from embed_062 import pending_items, score
from prepare_058 import sha
from prepare_062 import ROOT, verify
from review_036 import PacketPayload, PacketVideo, ReviewPacket, payload_sha
from review_aliases_053 import prepare as prepare_aliases

from setlister.catalog.models import CatalogEntry
from setlister.pipeline.label_review import ReviewChapter


def sample_size(population: int) -> int:
    assert isinstance(population, int) and population >= 0
    if population == 0:
        return 0
    null_correct = 95 * population // 100
    for size in range(1, population + 1):
        numerator = math.comb(null_correct, size) if size <= null_correct else 0
        if 20 * numerator <= math.comb(population, size):
            return size
    raise AssertionError("finite census always resolves the null")


def sample_frame(results: list[Document]) -> Document:
    assert len({row["item"]["identity"] for row in results}) == len(results)
    accepted = sorted(
        (row["item"] for row in results if row["status"] == "success" and row["accepted"]),
        key=lambda row: row["identity"],
    )
    size = sample_size(len(accepted))
    chosen = random.Random("62:accepted-sample").sample(accepted, size)
    null_correct = 95 * len(accepted) // 100
    numerator = math.comb(null_correct, size) if size <= null_correct else 0
    return {
        "frame_count": len(results),
        "success_count": sum(row["status"] == "success" for row in results),
        "failed_count": sum(row["status"] == "failed" for row in results),
        "accepted_count": len(accepted),
        "required_all_correct": size,
        "sample": chosen,
        "null_correct_max": null_correct,
        "null_all_correct_probability": numerator / math.comb(len(accepted), size) if accepted else None,
        "batch_size": min(8, size),
        "scope": "only the fixed emitted accepted frame, not global operational precision",
        "seed": "62:accepted-sample",
        "human_labels": 0,
        "service_approved": False,
        "finite_frame_certified": False,
    }


def packet_for(
    plan: Document, catalog: list[Document], synthetic: bool, sources: dict[str, str]
) -> ReviewPacket:
    first = plan["sample"][:8]
    videos = sorted({row["video_id"] for row in first})
    payload = PacketPayload(
        synthetic=synthetic,
        sources=sources,
        videos=[
            PacketVideo(
                video_id=identity,
                title=f"새 방송 {i + 1}",
                url="https://www.youtube.com/watch?v=" + identity,
                assigned_split="test",
            )
            for i, identity in enumerate(videos)
        ],
        chapters=[
            ReviewChapter(
                video_id=row["video_id"],
                chapter_index=row["chapter_index"],
                start=row["start"],
                end=row["end"],
                title=f"새 방송 청취 {i + 1}",
            )
            for i, row in enumerate(first)
        ],
        catalog=[CatalogEntry.model_validate(row) for row in catalog],
    )
    return ReviewPacket(packet_sha256=payload_sha(payload), payload=payload)


def verify_replay(recorded: Document, replayed: Document) -> Document:
    tolerance = 1e-6
    for name in ("predicted_song_id", "accepted", "threshold"):
        assert recorded[name] == replayed[name], "recorded identity or policy decision changed"
    assert [r[0] for r in recorded["ranking"]] == [r[0] for r in replayed["ranking"]]
    delta = max(abs(a[1] - b[1]) for a, b in zip(recorded["ranking"], replayed["ranking"], strict=True))
    delta = max(delta, abs(recorded["score"] - replayed["score"]))
    assert delta <= tolerance, "score replay exceeded the fixed float32 tolerance"
    margin = min(abs(value["score"] - value["threshold"]) for value in (recorded, replayed))
    assert delta == 0 or margin > tolerance, "numeric variation too close to acceptance boundary"
    return {"max_absolute_delta": delta, "threshold_margin": margin, "tolerance": tolerance}


def prepare(root: Path = ROOT) -> Document:
    frame = verify(root)
    assert not frame["synthetic"]
    receipt = read(root / "inference-receipt.json")
    assert receipt["execution_sha256"] == sha(root / "execution-lock.json")
    assert receipt["frame_count"] == len(frame["windows"])
    assert all(sha(root / name) == digest for name, digest in receipt["results"].items())
    assert not pending_items(root, frame["windows"]), "all attempts must finish before sample selection"
    current = {
        "inference_sha256": sha(root / "inference-receipt.json"),
        "protocol_sha256": sha(root / "protocol.json"),
        "code": {
            str(path.resolve()): sha(path)
            for path in [
                Path(__file__),
                Path("scripts/blind_044.html"),
                Path("scripts/blind_044_server.py"),
                Path("scripts/review_aliases_053.py"),
                Path("scripts/review_062_server.py"),
                Path("specs/062-fresh-accepted-sample-review/review-batch-protocol.md"),
                Path("specs/062-fresh-accepted-sample-review/numeric-replay.md"),
            ]
        },
    }
    saved = root / "sample-receipt.json"
    if saved.exists():
        value = read(saved)
        assert value["inputs"] == current
        assert all(sha(root / name) == digest for name, digest in value["outputs"].items())
        return {**read(root / "private/sample-plan.json"), "reused": True}
    results = [read(path) for path in sorted((root / "private/results").glob("*.json"))]
    assert {row["item"]["identity"] for row in results} == {row["identity"] for row in frame["windows"]}
    with np.load(root / "references.npz", allow_pickle=False) as data:
        reference, ids = data["raw"].copy(), data["ids"].tolist()
    replay_checks = []
    for path in sorted((root / "private/results").glob("*.json")):
        result = read(path)
        if result["status"] == "success":
            with np.load(root / "private/parts" / path.with_suffix(".npz").name, allow_pickle=False) as data:
                ranking = score(data["raw"], reference, ids, read(root / "condition.json")["threshold"])
            replay_checks.append({"identity": result["item"]["identity"], **verify_replay(result, ranking)})
    write_once(
        root / "numeric-replay.json",
        {
            "checks": replay_checks,
            "max_absolute_delta": max((row["max_absolute_delta"] for row in replay_checks), default=0),
            "ranking_order_changes": 0,
            "top1_or_acceptance_changes": 0,
            "recorded_scores_rewritten": False,
        },
    )
    plan = sample_frame(results)
    write_once(root / "private/sample-plan.json", plan)
    if plan["sample"]:
        catalog = read(root / "inputs/catalog-packet.json")["payload"]["catalog"]
        packet = packet_for(
            plan,
            catalog,
            False,
            {
                "frame": sha(root / "frame-lock.json"),
                "condition": sha(root / "condition.json"),
                "selection": sha(root / "private/sample-plan.json"),
            },
        )
        folder = root / "review/batch-01"
        folder.mkdir(parents=True)
        write_once(
            folder / "protocol.json",
            {
                "scope": "displayed_20s_windows",
                "recognition_scored": True,
                "predictions_exposed_to_reviewer": False,
                "label_status": "unreviewed",
                "condition_sha256": sha(root / "condition.json"),
                "frame_sha256": sha(root / "frame-lock.json"),
                "sample_plan_sha256": sha(root / "private/sample-plan.json"),
                "inference_receipt_sha256": sha(root / "inference-receipt.json"),
            },
        )
        write_once(folder / "review-data.json", packet.model_dump(mode="json"))
        write_once(
            folder / "packet-manifest.json",
            {
                "packet_sha256": packet.packet_sha256,
                "synthetic": False,
                "files": {name: sha(folder / name) for name in ("review-data.json", "protocol.json")},
            },
        )
        verify_packet(folder)
        prepare_aliases(folder, root / "inputs/provider-plan.json")
    outputs = [
        root / "private/sample-plan.json",
        root / "numeric-replay.json",
        *sorted((root / "review").rglob("*.json")),
    ]
    write_once(
        saved, {"inputs": current, "outputs": {p.relative_to(root).as_posix(): sha(p) for p in outputs}}
    )
    return {**plan, "reused": False}


if __name__ == "__main__":
    result = prepare()
    print(json.dumps({key: value for key, value in result.items() if key != "sample"}), flush=True)
