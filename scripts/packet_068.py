"""Expose fresh clips while keeping source hints and predictions outside the reviewer packet."""

from __future__ import annotations

import json
from pathlib import Path

from audit_049 import Document, read, write_once
from blind_044 import verify_packet
from prepare_058 import sha
from prepare_068_recovered import ROOT, verify
from review_036 import ReviewPacket
from review_aliases_053 import prepare as prepare_aliases
from sample_062 import packet_for


def validate(root: Path = ROOT) -> ReviewPacket:
    frame = verify(root)
    lock = read(root / "preparation-lock.json")
    assert all(sha(Path(name)) == digest for name, digest in lock["external"].items())
    packet = verify_packet(root)
    assert len(packet.payload.chapters) == len(frame["windows"]) == 8
    assert len(packet.payload.catalog) == 408 and not packet.payload.synthetic
    assert all(video.assigned_split == "test" for video in packet.payload.videos)
    assert not read(root / "protocol.json")["recognition_scored"]
    return packet


def prepare(root: Path = ROOT) -> Document:
    if (root / "packet-manifest.json").exists():
        packet = validate(root)
        return {"reused": True, "windows": 8, "packet_sha256": packet.packet_sha256}
    frame = verify(root)
    packet = packet_for(
        {"sample": frame["windows"]},
        read(root / "catalog.json")["entries"],
        False,
        {"frame": sha(root / "frame-lock.json"), "condition": sha(root / "condition.json")},
    )
    write_once(root / "review-data.json", packet.model_dump(mode="json"))
    provider = json.loads((root / "inputs/provider-plan.json").read_bytes())
    for source in read(root / "inputs/coverage-source-plan.json")["sources"]:
        locale = "JPN" if source["track_id"] == 1534620183 else "KOR"
        metadata = next(row for row in source["same_id_locales"] if row["country"] == locale)
        provider.append(
            {
                "song_id": source["song_id"],
                "itunes_track_id": source["track_id"],
                "catalog_entry": source["catalog_entry"],
                "provider_metadata": metadata,
                "status": "ready",
            }
        )
    with (root / "alias-provider-plan.json").open("x", encoding="utf-8") as stream:
        json.dump(provider, stream, ensure_ascii=False)
    paths = [
        Path(__file__),
        Path("scripts/sample_062.py"),
        Path("scripts/review_068_server.py"),
        Path("scripts/blind_068.html"),
        Path("scripts/review_aliases_053.py"),
        Path("specs/068-prescore-fresh-blind-review/review-ui-contract.md"),
    ]
    write_once(root / "preparation-lock.json", {"external": {str(p.resolve()): sha(p) for p in paths}})
    write_once(
        root / "packet-manifest.json",
        {
            "packet_sha256": packet.packet_sha256,
            "synthetic": False,
            "files": {p.relative_to(root).as_posix(): sha(p) for p in root.rglob("*") if p.is_file()},
        },
    )
    prepare_aliases(root, root / "alias-provider-plan.json")
    validate(root)
    return {"reused": False, "windows": 8, "packet_sha256": packet.packet_sha256, "new_inferences": 0}


if __name__ == "__main__":
    print(json.dumps(prepare()), flush=True)
