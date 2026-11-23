"""Report readiness without displaying blind test labels; partition only sealed reviews."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from assist_037 import write_json
from blind_044 import DEFAULT_ROOT
from blind_044_server import BlindStore
from diagnose_042 import read_json, sha

from setlister.pipeline.label_review import validate_review


def status(root: Path) -> None:
    store = BlindStore(root)
    roles = {v.video_id: v.assigned_split for v in store.packet.payload.videos}
    counts = {
        role: {
            "reviewed": sum(roles[v] == role for v, _ in store.latest),
            "total": sum(roles[c.video_id] == role for c in store.packet.payload.chapters),
        }
        for role in sorted(set(roles.values()))
    }
    sealed = False
    files: dict[str, str] = {}
    if store.state()["ready_to_seal"]:
        document = store.export()
        digest = validate_review(
            document, store.packet.packet_sha256, store.packet.payload.chapters, store.catalog_ids
        )
        destination = root / "sealed" / digest
        if (destination / "manifest.json").is_file():
            assert read_json(destination / "review.json") == document.model_dump(mode="json")
            assert read_json(destination / "packet.json") == store.packet.model_dump(mode="json")
            sealed = True
            directory = destination / "splits"
            directory.mkdir(exist_ok=True)
            manifest = {
                "source_review_sha256": digest,
                "test_access": "after_calibration_configuration_lock_once",
                "synthetic": store.packet.payload.synthetic,
                "files": {},
            }
            for role in counts:
                selected = document.model_copy(
                    update={"chapters": [c for c in document.chapters if roles[c.video_id] == role]}
                )
                chapters = [c for c in store.packet.payload.chapters if roles[c.video_id] == role]
                split_digest = validate_review(
                    selected, store.packet.packet_sha256, chapters, store.catalog_ids
                )
                path = directory / f"{role}-review.json"
                if path.exists():
                    assert read_json(path) == selected.model_dump(mode="json"), "sealed split changed"
                else:
                    write_json(path, selected.model_dump(mode="json"))
                manifest["files"][role] = {
                    "path": path.name,
                    "file_sha256": sha(path),
                    "canonical_review_sha256": split_digest,
                }
                files[role] = str(path)
            target = directory / "manifest.json"
            if target.exists():
                assert read_json(target) == manifest, "split manifest changed"
            else:
                write_json(target, manifest)
    print(
        json.dumps(
            {
                "packet_sha256": store.packet.packet_sha256,
                "synthetic": store.packet.payload.synthetic,
                "reviewed": len(store.latest),
                "total": len(store.chapters),
                "splits": counts,
                "sealed": sealed,
                "split_files": files,
                "test_label_contents_displayed": False,
                "next_step": "calibration_protocol_and_raw_inputs" if sealed else "human_listening_and_seal",
            }
        ),
        flush=True,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=DEFAULT_ROOT)
    status(parser.parse_args().root)
