"""Freeze human-reviewed development diagnostics without changing their source data."""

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
from assist_037 import VECTOR_ROOT, DraftRecord, load_config, write_json
from pydantic import JsonValue

from setlister.catalog.itunes import ItunesClient, ItunesError
from setlister.pipeline.assisted_review import ReviewAction, ReviewDecision
from setlister.pipeline.review_diagnostics import ReviewedIdentity, audit_catalog, reviewed_summary
from setlister.pipeline.review_youtube import music_song

DEFAULT_ROOT = Path("E:/TrackSync/experiments/review-042")
DEFAULT_SOURCE = Path("E:/TrackSync/experiments/review-037")


def sha(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def read_json(path: Path) -> dict[str, JsonValue]:
    return json.loads(path.read_text(encoding="utf-8"))


def verify_inputs(root: Path) -> None:
    manifest = read_json(root / "manifest.json")
    assert sha(root / "protocol.json") == manifest["protocol_sha256"], "protocol changed"
    assert sha(root / "inputs/export.json") == read_json(root / "protocol.json")["export_sha256"], (
        "export changed"
    )
    assert sha(root / "inputs/config.json") == manifest["files"][0]["sha256"], "config copy changed"
    for entry in manifest["files"]:
        path = Path(entry["source"])
        assert sha(root / entry["snapshot"]) == entry["sha256"], f"snapshot changed: {path}"
        if entry["allow_append"]:
            assert path.read_bytes().startswith((root / entry["snapshot"]).read_bytes()), (
                f"source prefix changed: {path}"
            )
        else:
            assert sha(path) == entry["sha256"], f"source changed: {path}"


def freeze(root: Path, source: Path) -> None:
    if (root / "manifest.json").exists():
        verify_inputs(root)
        return
    root.mkdir(parents=True, exist_ok=True)
    (root / "provenance").mkdir(exist_ok=True)
    shutil.copy2(__file__, root / "provenance/diagnose_042.py")
    shutil.copy2("src/setlister/pipeline/review_diagnostics.py", root / "provenance/review_diagnostics.py")
    response = httpx.get("http://localhost:8765/api/export", timeout=10)
    response.raise_for_status()
    export = response.json()
    assert export["synthetic"] == load_config(source).synthetic
    write_json(root / "inputs/export.json", export)
    files: list[dict[str, JsonValue]] = []
    paths = [
        source / "config.json",
        *sorted((source / "candidates").glob("*.json")),
        *sorted((source / "vectors").glob("*.npz")),
    ]
    paths += [
        p
        for p in (
            source / "actions.jsonl",
            source / "catalog-additions.jsonl",
            source / "catalog-youtube-additions.jsonl",
        )
        if p.exists()
    ]
    paths += [Path("data/catalog.csv"), Path("data/spike-017/answers.csv")]
    paths += [VECTOR_ROOT / model / "w20h10/refs.npz" for model in ("clews", "cqtnet")]
    for index, path in enumerate(paths):
        target = root / "inputs/files" / f"{index:03d}-{path.name}"
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(path, target)
        assert sha(path) == sha(target)
        files.append(
            {
                "source": str(path.resolve()),
                "snapshot": target.relative_to(root).as_posix(),
                "sha256": sha(target),
                "allow_append": path.name.endswith(".jsonl"),
            }
        )
    shutil.copy2(source / "config.json", root / "inputs/config.json")
    config = load_config(source)
    protocol = {
        "dataset_role": "assisted_development_diagnostic",
        "synthetic": export["synthetic"],
        "eligible_for_independent_test": False,
        "primary_scope": "original_reviewed_preview_window",
        "secondary_scope": "whole_original_candidate",
        "threshold": config.threshold,
        "margin": config.margin_threshold,
        "window_agreement": config.window_agreement,
        "models": ["clews", "cqtnet"],
        "distance": "l2_normalized_cosine",
        "window": 20,
        "hop": 10,
        "training": False,
        "threshold_tuning": False,
        "source_root": str(source.resolve()),
        "created_at": datetime.now(UTC).isoformat(),
        "export_sha256": sha(root / "inputs/export.json"),
    }
    write_json(root / "protocol.json", protocol)
    write_json(
        root / "manifest.json",
        {
            "files": files,
            "protocol_sha256": sha(root / "protocol.json"),
            "source_root": str(source.resolve()),
        },
    )
    verify_inputs(root)


def _fold(value: str) -> str:
    import re
    import unicodedata

    return re.sub(r"[\W_]+", "", unicodedata.normalize("NFKC", value).casefold())


def prepare(root: Path, source: Path) -> None:
    freeze(root, source)
    if (root / "reference-plan.json").exists():
        return
    config = load_config(root / "inputs")
    export = read_json(root / "inputs/export.json")
    actions = [ReviewAction.model_validate(row) for row in export["actions"]]
    candidate_files = [
        root / row["snapshot"]
        for row in read_json(root / "manifest.json")["files"]
        if "candidates" in row["source"]
    ]
    records = [DraftRecord.model_validate_json(path.read_text(encoding="utf-8")) for path in candidate_files]
    known = {record.candidate.item_id for record in records}
    candidate_actions = [a for a in actions if a.item_id in known]
    latest = {a.item_id: a for a in sorted(candidate_actions, key=lambda a: a.recorded_at)}
    catalog = {row["song_id"]: row for row in export["catalog"]}
    plan: list[dict[str, JsonValue]] = []
    catalog_audits: list[JsonValue] = []
    provider = root / "providers"
    provider.mkdir(exist_ok=True)
    last_response = [""]

    def archive(response: httpx.Response) -> None:
        content = response.read()
        checksum = hashlib.sha256(content).hexdigest()
        (provider / (checksum + ".body")).write_bytes(content)
        write_json(
            provider / (uuid.uuid4().hex + ".json"),
            {
                "url": str(response.request.url),
                "method": response.request.method,
                "status": response.status_code,
                "retrieved_at": datetime.now(UTC).isoformat(),
                "response_sha256": checksum,
            },
        )
        last_response[0] = checksum

    with httpx.Client(timeout=15, follow_redirects=True, event_hooks={"response": [archive]}) as http:
        itunes = ItunesClient(http)
        for action in latest.values():
            if action.decision not in (ReviewDecision.CONFIRM, ReviewDecision.CORRECT):
                continue
            selected = catalog[action.song_id]
            identity = ReviewedIdentity(
                song_id=selected["song_id"],
                title=selected["title"],
                artist=selected["artist"],
                itunes_track_id=selected.get("itunes_track_id"),
            )
            candidates = []
            error = None
            metadata_sha = ""
            try:
                country = selected.get("country", "US")
                if selected.get("youtube_video_id"):
                    response = http.post(
                        "https://music.youtube.com/youtubei/v1/player",
                        json={
                            "context": {
                                "client": {
                                    "clientName": "WEB_REMIX",
                                    "clientVersion": "1.20261118.01.00",
                                    "hl": "en",
                                    "gl": "KR",
                                }
                            },
                            "videoId": selected["youtube_video_id"],
                        },
                    )
                    response.raise_for_status()
                    music = music_song(response.json())
                    write_json(
                        root / "music-identity.json",
                        {"identity": music.model_dump(mode="json"), "response_sha256": last_response[0]},
                    )
                    identity = ReviewedIdentity(
                        song_id=selected["song_id"], title=music.title, artist=music.artist
                    )
                    tracks = itunes.search_tracks(music.title + " " + music.artist, country="US")
                    candidates = [
                        track
                        for track in tracks
                        if _fold(track.trackName) == _fold(music.title)
                        and _fold(track.artistName) == _fold(music.artist)
                    ]
                else:
                    tracks = itunes.lookup_tracks([identity.itunes_track_id], country=country)
                    candidates = [track for track in tracks if track.trackId == identity.itunes_track_id]
                    if candidates:
                        identity = identity.model_copy(
                            update={"title": candidates[0].trackName, "artist": candidates[0].artistName}
                        )
                metadata_sha = last_response[0]
            except (ValueError, OSError, RuntimeError, httpx.HTTPError, ItunesError) as caught:
                error = str(caught)
            audit = audit_catalog(identity, config.catalog)
            catalog_audits.append(
                {
                    "item_id": action.item_id,
                    "audit": audit.model_dump(mode="json"),
                    "reviewed_metadata": selected,
                }
            )
            if action.decision != ReviewDecision.CORRECT:
                continue
            chosen = candidates[0] if len(candidates) == 1 else None
            ready = (
                chosen is not None
                and bool(chosen.previewUrl)
                and audit.kind.value not in ("exact_reference", "possible_same_song")
            )
            plan.append(
                {
                    "reviewed_song_id": action.song_id,
                    "item_id": action.item_id,
                    "identity": identity.model_dump(mode="json"),
                    "status": "ready" if ready else "blocked_reference",
                    "error": error,
                    "candidate_count": len(candidates),
                    "metadata_response_sha256": metadata_sha,
                    "itunes_track_id": chosen.trackId if chosen else None,
                    "preview_url": chosen.previewUrl if chosen else None,
                    "source_country": country,
                    "provider_metadata": chosen.model_dump(mode="json") if chosen else None,
                    "selection_rule": "selected_provider_id_or_unique_exact_music_title_and_artist",
                }
            )
    write_json(root / "catalog-audit.json", catalog_audits)
    write_json(root / "reference-plan.json", plan)
    summary = reviewed_summary([r.candidate for r in records], candidate_actions)
    write_json(root / "baseline-summary.json", summary.model_dump(mode="json"))
    write_json(
        root / "candidate-diagnostics.json",
        [
            {
                "item_id": r.candidate.item_id,
                "triage": r.triage.model_dump(mode="json"),
                "score": r.candidate.score,
                "margin": r.candidate.score - r.candidate.second_score,
                "window_agreement": r.candidate.window_agreement,
                "preview_seconds": r.preview_end - r.preview_start,
                "candidate_seconds": r.candidate.end - r.candidate.start,
                "human_decision": latest[r.candidate.item_id].decision.value
                if r.candidate.item_id in latest
                else "unreviewed",
            }
            for r in records
        ],
    )
    write_json(
        root / "code.json",
        {
            "head": subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip(),
            "script_sha256": sha(Path(__file__)),
        },
    )
    print(
        json.dumps(
            {
                "records": len(records),
                "actions": len(latest),
                "reference_ready": sum(row["status"] == "ready" for row in plan),
                "summary": summary.model_dump(mode="json"),
            }
        ),
        flush=True,
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=DEFAULT_ROOT)
    parser.add_argument("--source", type=Path, default=DEFAULT_SOURCE)
    parser.add_argument("--stage", choices=["prepare", "compare"], required=True)
    options = parser.parse_args()
    if options.stage == "prepare":
        prepare(options.root.resolve(), options.source.resolve())
    else:
        from compare_042 import combine, compare

        for model in ("clews", "cqtnet"):
            compare(options.root.resolve(), model, 5)
        combine(options.root.resolve())


if __name__ == "__main__":
    main()
