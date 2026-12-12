"""Preserve metadata aliases separately from frozen review packets and human declarations."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Literal

from audit_049 import Document, read, sha, write_once
from blind_044 import verify_packet
from pydantic import BaseModel, ConfigDict, Field
from review_036 import ReviewPacket

from setlister.pipeline.review_search import ReviewSearchAlias, search_review_catalog

BUNDLE = "catalog-search-aliases.json"
SOURCE = "catalog-search-source.json"
MANIFEST = "catalog-search-manifest.json"
DEFAULT_ROOT = Path("E:/TrackSync/experiments/review-052")
DEFAULT_PLAN = Path("E:/TrackSync/experiments/review-047/reference-plan.json")


class AliasBundle(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    schema_version: Literal[1] = 1
    packet_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    aliases: list[ReviewSearchAlias]


def load_aliases(root: Path, packet: ReviewPacket) -> list[ReviewSearchAlias]:
    present = [(root / name).exists() for name in (BUNDLE, SOURCE, MANIFEST)]
    if not any(present):
        return []
    assert all(present), "incomplete catalog alias sidecars"
    manifest = read(root / MANIFEST)
    assert manifest["packet_sha256"] == packet.packet_sha256, "alias manifest belongs to another packet"
    assert set(manifest["files"]) == {BUNDLE, SOURCE}
    for name, digest in manifest["files"].items():
        assert sha(root / name) == digest, "catalog alias sidecar changed"
    bundle = AliasBundle.model_validate_json((root / BUNDLE).read_bytes())
    assert bundle.packet_sha256 == packet.packet_sha256, "aliases belong to another packet"
    search_review_catalog(packet.payload.catalog, "", aliases=bundle.aliases)
    return bundle.aliases


def prepare(root: Path, reference_plan: Path) -> Document:
    packet = verify_packet(root)
    if (root / MANIFEST).exists():
        manifest = read(root / MANIFEST)
        assert manifest["producer_sha256"] == sha(Path(__file__)), "alias producer changed"
        assert manifest["reference_plan_sha256"] == sha(reference_plan), "alias reference plan changed"
        aliases = load_aliases(root, packet)
        return {"reused": True, "alias_count": len(aliases), "packet_sha256": packet.packet_sha256}
    assert not any((root / name).exists() for name in (BUNDLE, SOURCE)), "partial alias preparation exists"
    catalog = {entry.song_id: entry for entry in packet.payload.catalog}
    rows = json.loads(reference_plan.read_bytes())
    seen: set[str] = set()
    aliases: list[ReviewSearchAlias] = []
    excluded: list[dict[str, str]] = []
    unchanged = 0
    for row in rows:
        song_id = row["song_id"]
        assert song_id in catalog and song_id not in seen, "unknown or duplicate plan song ID"
        seen.add(song_id)
        entry = catalog[song_id]
        assert row["catalog_entry"] == entry.model_dump(mode="json"), "plan canonical identity differs"
        if row["status"] != "ready":
            excluded.append({"song_id": song_id, "reason": "reference_not_ready"})
            continue
        provider = row.get("provider_metadata", {})
        if "trackId" not in provider:
            excluded.append({"song_id": song_id, "reason": "provider_track_identity_unavailable"})
            continue
        assert type(provider["trackId"]) is int
        assert entry.itunes_track_id == row["itunes_track_id"] == provider["trackId"], "provider ID differs"
        alias = ReviewSearchAlias(song_id=song_id, title=provider["trackName"], artist=provider["artistName"])
        if (alias.title, alias.artist) == (entry.title, entry.artist):
            unchanged += 1
        else:
            aliases.append(alias)
    excluded += [
        {"song_id": song_id, "reason": "missing_plan_row"} for song_id in sorted(set(catalog) - seen)
    ]
    bundle = AliasBundle(packet_sha256=packet.packet_sha256, aliases=aliases)
    write_once(root / BUNDLE, bundle.model_dump(mode="json"))
    with (root / SOURCE).open("xb") as stream:
        stream.write(reference_plan.read_bytes())
    manifest = {
        "packet_sha256": packet.packet_sha256,
        "reference_plan_path": str(reference_plan.resolve()),
        "reference_plan_sha256": sha(reference_plan),
        "producer_sha256": sha(Path(__file__)),
        "files": {name: sha(root / name) for name in (BUNDLE, SOURCE)},
        "catalog_songs": len(catalog),
        "alias_count": len(aliases),
        "canonical_only_count": unchanged,
        "excluded": excluded,
        "metadata_only": True,
        "labels_created": 0,
        "recognition_inferences": 0,
    }
    write_once(root / MANIFEST, manifest)
    assert load_aliases(root, packet) == aliases
    return {"reused": False, "alias_count": len(aliases), "packet_sha256": packet.packet_sha256}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=DEFAULT_ROOT)
    parser.add_argument("--reference-plan", type=Path, default=DEFAULT_PLAN)
    args = parser.parse_args()
    print(json.dumps(prepare(args.root, args.reference_plan)))
