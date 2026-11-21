"""Loopback-only assisted review, with durable actions separate from machine drafts."""

from __future__ import annotations

import argparse
import json
import os
import threading
from datetime import UTC, datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

from assist_037 import DraftRecord, load_config
from pydantic import JsonValue, ValidationError

from setlister.pipeline.assisted_review import ReviewAction, validate_action


class ReviewStore:
    def __init__(self, root: Path, legacy: Path) -> None:
        self.root = root.resolve()
        self.legacy = legacy.resolve()
        self.config = load_config(root)
        self.lock = threading.Lock()

    def records(self) -> list[DraftRecord]:
        return [
            DraftRecord.model_validate_json(path.read_text(encoding="utf-8"))
            for path in sorted((self.root / "candidates").glob("*.json"))
        ]

    def actions(self) -> list[ReviewAction]:
        path = self.root / "actions.jsonl"
        if not path.exists():
            return []
        return [
            ReviewAction.model_validate_json(line) for line in path.read_text(encoding="utf-8").splitlines()
        ]

    def state(self) -> dict[str, JsonValue]:
        with self.lock:
            actions = self.actions()
        return {
            "schema_version": 37,
            "dataset_role": "assisted_review",
            "eligible_for_independent_test": False,
            "synthetic": self.config.synthetic,
            "videos": [video.model_dump(mode="json") for video in self.config.videos],
            "catalog": [song.model_dump(mode="json") for song in self.config.catalog],
            "audit": [window.model_dump(mode="json") for window in self.config.audit],
            "candidates": [record.model_dump(mode="json") for record in self.records()],
            "actions": [action.model_dump(mode="json") for action in actions],
            "jobs": [
                json.loads(path.read_text(encoding="utf-8"))
                for path in sorted((self.root / "jobs").glob("*.json"))
            ],
            "source_packet_sha256": self.config.source_packet_sha256,
        }

    def save(self, action: ReviewAction) -> ReviewAction:
        records = {record.candidate.item_id: record for record in self.records()}
        audits = {window.item_id for window in self.config.audit}
        if action.item_id not in records and action.item_id not in audits:
            raise KeyError("unknown review item")
        record = records.get(action.item_id)
        suggestion = (
            record.candidate.top1_id
            if record is not None and record.triage.disposition != "auto_deferred"
            else None
        )
        validate_action(action, action.item_id, suggestion, {song.song_id for song in self.config.catalog})
        action = action.model_copy(update={"recorded_at": datetime.now(UTC)})
        with self.lock, (self.root / "actions.jsonl").open("a", encoding="utf-8", newline="\n") as stream:
            stream.write(action.model_dump_json() + "\n")
            stream.flush()
            os.fsync(stream.fileno())
        return action


def handler_for(store: ReviewStore) -> type[BaseHTTPRequestHandler]:
    class Handler(BaseHTTPRequestHandler):
        def reply(self, code: int, value: JsonValue) -> None:
            body = json.dumps(value, ensure_ascii=False).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self) -> None:
            path = urlsplit(self.path).path
            try:
                if path in ("/api/state", "/api/export"):
                    self.reply(200, store.state())
                    return
                files = {
                    "/": Path(__file__).with_name("assist_037.html"),
                    "/legacy/": store.legacy / "index.html",
                    "/legacy/review-data.json": store.legacy / "review-data.json",
                }
                source = files.get(path)
                if source is None or not source.is_file():
                    self.reply(404, {"detail": "not found"})
                    return
                body = source.read_bytes()
                self.send_response(200)
                self.send_header(
                    "Content-Type",
                    "application/json" if source.suffix == ".json" else "text/html; charset=utf-8",
                )
                self.send_header("Cache-Control", "no-store")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
            except (OSError, ValueError) as error:
                self.reply(500, {"detail": str(error)})

        def do_POST(self) -> None:
            if urlsplit(self.path).path != "/api/review":
                self.reply(404, {"detail": "not found"})
                return
            origin = self.headers.get("Origin")
            if origin is not None and origin != f"http://127.0.0.1:{self.server.server_port}":
                self.reply(403, {"detail": "origin rejected"})
                return
            try:
                length = int(self.headers.get("Content-Length", "0"))
                if (
                    not 0 < length <= 65536
                    or self.headers.get("Content-Type", "").split(";")[0] != "application/json"
                ):
                    raise ValueError("expected a small JSON review action")
                action = ReviewAction.model_validate_json(self.rfile.read(length))
                saved = store.save(action)
            except KeyError:
                self.reply(404, {"detail": "unknown review item"})
            except (ValueError, ValidationError) as error:
                self.reply(400, {"detail": str(error)})
            except OSError as error:
                self.reply(500, {"detail": f"save failed: {error}"})
            else:
                self.reply(200, saved.model_dump(mode="json"))

    return Handler


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path("E:/TrackSync/experiments/review-037"))
    parser.add_argument("--legacy", type=Path, default=Path("E:/TrackSync/experiments/review-036"))
    parser.add_argument("--port", type=int, default=8765)
    options = parser.parse_args()
    store = ReviewStore(options.root, options.legacy)
    with ThreadingHTTPServer(("127.0.0.1", options.port), handler_for(store)) as server:
        print(f"Assisted review: http://127.0.0.1:{options.port}/", flush=True)
        server.serve_forever()


if __name__ == "__main__":
    main()
