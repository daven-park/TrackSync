"""Freeze a sealed pilot and fixed reference identities without inspecting test labels."""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import subprocess
import uuid
from datetime import UTC, datetime
from pathlib import Path

import httpx
from assist_037 import write_json
from blind_044 import verify_packet
from diagnose_042 import read_json, sha
from pydantic import JsonValue

from setlister.catalog.itunes import ItunesClient
from setlister.catalog.models import ItunesTrack
from setlister.pipeline.blind_pilot import resolve_identity
from setlister.pipeline.label_review import ReviewDocument, validate_review

DEFAULT_ROOT = Path("E:/TrackSync/experiments/review-045")
SOURCE = Path("E:/TrackSync/experiments/review-044")
SEAL = "488c17040963b7456c0c675781013c6babea430363c2a181691f004b600dc426"
MODEL_ROOT = Path("data/spike-033/models").resolve()
CORE = [
    Path(__file__).resolve(),
    Path("src/setlister/pipeline/blind_pilot.py").resolve(),
    Path("src/setlister/pipeline/raw_distance.py").resolve(),
    Path("scripts/spike_033.py").resolve(),
    Path("src/setlister/pipeline/label_review.py").resolve(),
]


def verify_root(root: Path) -> None:
    manifest = read_json(root / "manifest.json")
    for name, checksum in manifest["files"].items():
        assert sha(root / name) == checksum, f"frozen input changed: {name}"
    for path, checksum in manifest["external"].items():
        assert sha(Path(path)) == checksum, f"external model/code/source changed: {path}"
    for path, checksum in manifest["source_seal"].items():
        assert sha(Path(path)) == checksum, f"sealed source changed: {path}"


def prepare(root: Path) -> None:
    if (root / "manifest.json").exists():
        verify_root(root)
        print(
            json.dumps({"reused": True, "test_parsed": False, "protocol_sha256": sha(root / "protocol.json")})
        )
        return
    packet = verify_packet(SOURCE)
    assert len(packet.payload.catalog) == 405 and len(packet.payload.chapters) == 12
    sealed = SOURCE / "sealed" / SEAL
    split_manifest = read_json(sealed / "splits/manifest.json")
    assert split_manifest["source_review_sha256"] == SEAL and not split_manifest["synthetic"]
    roles = {v.video_id: v.assigned_split for v in packet.payload.videos}
    cal_path, test_path = sealed / "splits/calibration-review.json", sealed / "splits/test-review.json"
    for role, path in (("calibration", cal_path), ("test", test_path)):
        assert sha(path) == split_manifest["files"][role]["file_sha256"]
    calibration = ReviewDocument.model_validate_json(cal_path.read_text(encoding="utf-8"))
    catalog_ids = {s.song_id for s in packet.payload.catalog}
    chapters = [c for c in packet.payload.chapters if roles[c.video_id] == "calibration"]
    digest = validate_review(calibration, packet.packet_sha256, chapters, catalog_ids)
    assert digest == split_manifest["files"]["calibration"]["canonical_review_sha256"]
    root.mkdir(parents=True, exist_ok=True)
    (root / "inputs").mkdir(exist_ok=True)
    source_files = {
        "packet.json": SOURCE / "review-data.json",
        "calibration.json": cal_path,
        "test.sealed.json": test_path,
        "split-manifest.json": sealed / "splits/manifest.json",
        "seal-manifest.json": sealed / "manifest.json",
    }
    for name, path in source_files.items():
        shutil.copy2(path, root / "inputs" / name)
    labels = []
    for chapter in calibration.chapters:
        assert len(chapter.spans) == 1
        span = chapter.spans[0]
        labels.append(
            {
                "video_id": chapter.video_id,
                "chapter_index": chapter.chapter_index,
                "start": span.start,
                "end": span.end,
                "original_span": span.model_dump(mode="json"),
                "resolved": resolve_identity(span, packet.payload.catalog).model_dump(mode="json"),
            }
        )
    write_json(root / "calibration-identities.json", labels)
    provider = root / "providers"
    provider.mkdir(exist_ok=True)

    def archive(response: httpx.Response) -> None:
        content = response.read()
        checksum = hashlib.sha256(content).hexdigest()
        (provider / f"{checksum}.body").write_bytes(content)
        write_json(
            provider / f"{uuid.uuid4().hex}.json",
            {
                "url": str(response.request.url),
                "status": response.status_code,
                "retrieved_at": datetime.now(UTC).isoformat(),
                "response_sha256": checksum,
            },
        )

    ids = sorted({entry.itunes_track_id for entry in packet.payload.catalog})
    found: dict[int, tuple[ItunesTrack, str]] = {}
    with httpx.Client(timeout=20, follow_redirects=True, event_hooks={"response": [archive]}) as http:
        client = ItunesClient(http)
        for country in ("KR", "US"):
            pending = [track for track in ids if track not in found]
            if not pending:
                break
            for track in client.lookup_tracks(pending, country=country):
                if track.trackId in pending and track.previewUrl:
                    if track.trackId in found:
                        assert found[track.trackId][0] == track, "conflicting provider ID metadata"
                    found[track.trackId] = track, country
    plan: list[dict[str, JsonValue]] = []
    for entry in packet.payload.catalog:
        selected = found.get(entry.itunes_track_id)
        plan.append(
            {
                "song_id": entry.song_id,
                "itunes_track_id": entry.itunes_track_id,
                "catalog_entry": entry.model_dump(mode="json"),
                "status": "ready" if selected else "blocked_reference",
                "preview_url": selected[0].previewUrl if selected else None,
                "country": selected[1] if selected else None,
                "provider_metadata": selected[0].model_dump(mode="json") if selected else None,
            }
        )
    write_json(root / "reference-plan.json", plan)
    checkpoint = MODEL_ROOT / "clews/dvi-clews/checkpoint_best.ckpt"
    config = checkpoint.parent / "configuration.yaml"
    code = MODEL_ROOT / "sony-clews"
    assert not subprocess.check_output(["git", "-C", str(code), "status", "--porcelain"], text=True).strip()
    official = [code / p for p in ("models/clews.py", "lib/tensor_ops.py", "lib/layers.py")]
    model_plan = {
        "checkpoint": str(checkpoint),
        "checkpoint_sha256": sha(checkpoint),
        "configuration": str(config),
        "configuration_sha256": sha(config),
        "code": str(code),
        "code_commit": subprocess.check_output(
            ["git", "-C", str(code), "rev-parse", "HEAD"], text=True
        ).strip(),
        "official_files": {str(p): sha(p) for p in official},
        "model": "clews_dvi_best",
        "precision": "float32",
        "device": "cuda",
        "seed": 33,
        "batch_size": 1,
        "reference_window": 20,
        "reference_hop": 10,
        "query_window": 20,
    }
    write_json(root / "model-plan.json", model_plan)
    protocol = {
        "created_at": datetime.now(UTC).isoformat(),
        "dataset_role": "independent_pilot_20s_scope",
        "packet_sha256": packet.packet_sha256,
        "source_seal": SEAL,
        "synthetic": False,
        "reference_songs": 405,
        "reference_provider_ids_fixed": True,
        "training": False,
        "primary_distance": "raw_squared_euclidean_divided_by_dimension_float64_accumulation",
        "secondary_distance": "l2_normalized_cosine_same_new_raw_vectors",
        "secondary_threshold": 0.6362808346748352,
        "primary_rule": "calibration_gap_midpoint_else_reject_all",
        "raw_norms_preserved": True,
        "query_scoring_unit": "original_20s_window",
        "identity_mapping": "declared_id_or_unique_exact_nfkc_title_artist_no_version_stripping",
        "test_access_before_lock": "opaque_bytes_sha256_only",
        "test_evaluations_allowed": 1,
        "unknown_scope": "human_declared_outside_without_exact_metadata_match",
        "service_approved": False,
        "whole_segmentation_evaluated": False,
        "model_plan_sha256": sha(root / "model-plan.json"),
        "reference_plan_sha256": sha(root / "reference-plan.json"),
        "code_commit": subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip(),
    }
    write_json(root / "protocol.json", protocol)
    provenance = root / "provenance"
    provenance.mkdir(exist_ok=True)
    for path in CORE:
        shutil.copy2(path, provenance / path.name)
    files = {p.relative_to(root).as_posix(): sha(p) for p in sorted(root.rglob("*")) if p.is_file()}
    external = {str(p): sha(p) for p in [*CORE, checkpoint, config, *official]}
    manifest = {
        "files": files,
        "external": external,
        "source_seal": {str(path): sha(path) for path in source_files.values()},
    }
    write_json(root / "manifest.json", manifest)
    verify_root(root)
    counts = {
        kind: sum(row["resolved"]["kind"] == kind for row in labels)
        for kind in ("known", "unknown", "non_singing", "unresolved", "ambiguous")
    }
    print(
        json.dumps(
            {
                "calibration": counts,
                "reference_ready": sum(p["status"] == "ready" for p in plan),
                "reference_total": len(plan),
                "test_parsed": False,
                "protocol_sha256": sha(root / "protocol.json"),
            }
        ),
        flush=True,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=DEFAULT_ROOT)
    prepare(parser.parse_args().root)
