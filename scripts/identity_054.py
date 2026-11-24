"""Lock exact provider identity evidence before extracting any query vectors."""

from __future__ import annotations

import argparse
import json
import shutil
from pathlib import Path

from audit_049 import Document, read, sha, write_once
from prepare_054 import DEFAULT_ROOT, verify_input_lock
from review_036 import ReviewPacket
from review_aliases_053 import load_aliases

from setlister.pipeline.blind_pilot import ResolvedKind, resolve_identity
from setlister.pipeline.calibration_identity import resolve_calibration_identity
from setlister.pipeline.label_review import ReviewDocument


def freeze(root: Path) -> Document:
    verify_input_lock(root)
    packet = ReviewPacket.model_validate_json((root / "inputs/packet.json").read_bytes())
    source = Path(read(root / "protocol.json")["source_root"])
    aliases = load_aliases(source, packet)
    providers = {row["song_id"]: row for row in json.loads((root / "reference-plan.json").read_bytes())}
    catalog = {entry.song_id: entry for entry in packet.payload.catalog}
    for alias in aliases:
        row, entry = providers[alias.song_id], catalog[alias.song_id]
        provider = row["provider_metadata"]
        assert row["catalog_entry"] == entry.model_dump(mode="json")
        assert row["itunes_track_id"] == entry.itunes_track_id == provider["trackId"]
        assert (alias.title, alias.artist) == (provider["trackName"].strip(), provider["artistName"].strip())
    conditions = {
        "pre_inference_lock_sha256": sha(root / "pre-inference-lock.json"),
        "reference_plan_sha256": sha(root / "reference-plan.json"),
        "provider_alias_bundle_sha256": sha(source / "catalog-search-aliases.json") if aliases else None,
        "provider_alias_manifest_sha256": sha(source / "catalog-search-manifest.json") if aliases else None,
        "code": {
            str(path.resolve()): sha(path)
            for path in (Path(__file__), Path("src/setlister/pipeline/calibration_identity.py"))
        },
    }
    path = root / "identity-resolution.json"
    receipt_path = root / "identity-resolution-receipt.json"
    if receipt_path.exists():
        receipt = read(receipt_path)
        assert receipt["conditions"] == conditions and receipt["result_sha256"] == sha(path)
        return {"reused": True, "metadata_connected": read(path)["metadata_connected"]}
    assert not list((root / "parts").rglob("*.npz")), "identity mapping must precede query extraction"
    for file in conditions["code"]:
        shutil.copy2(file, root / "provenance" / Path(file).name)
    document = ReviewDocument.model_validate_json((root / "inputs/calibration.json").read_bytes())
    rows = []
    connected = 0
    for chapter in document.chapters:
        span = chapter.spans[0]
        strict = resolve_identity(span, packet.payload.catalog)
        mapped = resolve_calibration_identity(span, packet.payload.catalog, aliases)
        connected += strict != mapped and mapped.kind == ResolvedKind.KNOWN
        rows.append(
            {
                "identity": f"{chapter.video_id}:{chapter.chapter_index}",
                "original_span": span.model_dump(mode="json"),
                "strict": strict.model_dump(mode="json"),
                "metadata_resolved": mapped.model_dump(mode="json"),
            }
        )
    write_once(
        path,
        {
            "role": "calibration",
            "created_before_query_extraction": True,
            "human_labels_modified": False,
            "metadata_connected": connected,
            "rows": rows,
        },
    )
    write_once(receipt_path, {"conditions": conditions, "result_sha256": sha(path)})
    return {"reused": False, "metadata_connected": connected}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=DEFAULT_ROOT)
    print(json.dumps(freeze(parser.parse_args().root)))
