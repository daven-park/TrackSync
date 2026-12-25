"""Loopback-only assisted review, with durable actions separate from machine drafts."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit
from urllib.request import Request, url2pathname, urlopen

from assist_037 import DraftRecord, load_config, write_json
from mlflow_endpoint import DEV_MLFLOW_URI
from pydantic import JsonValue, ValidationError
from review_catalog_039 import ReviewCatalogStore
from review_youtube_040 import YoutubeCatalogError

from setlister.catalog.itunes import ItunesError
from setlister.pipeline.assisted_review import ReviewAction, validate_action
from setlister.pipeline.review_catalog import CatalogQuery, CatalogSelection
from setlister.pipeline.review_youtube import YoutubeSelection


class ReviewStore:
    def __init__(self, root: Path, legacy: Path, catalog_store: ReviewCatalogStore | None = None) -> None:
        self.root = root.resolve()
        self.legacy = legacy.resolve()
        self.config = load_config(root)
        self.catalog_store = (
            catalog_store
            if catalog_store is not None
            else ReviewCatalogStore(
                root, self.config.catalog, self.config.source_packet_sha256, synthetic=self.config.synthetic
            )
        )
        self.lock = threading.Lock()
        self.executor = ThreadPoolExecutor(max_workers=1)
        self.sync_lock = threading.Lock()
        self.sync_queued = False

    def request_sync(self) -> None:
        with self.sync_lock:
            if not self.sync_queued:
                self.sync_queued = True
                self.executor.submit(self.sync_mlflow)

    def sync_mlflow(self) -> None:
        path = self.root / "mlflow-sync.json"
        synchronized: dict[str, str] = {}
        receipt: dict[str, JsonValue] = {}
        try:
            with self.lock:
                actions = self.actions()
            catalog = self.catalog_store.snapshot()
            if not actions and not catalog["catalog_additions"]:
                return
            receipt_path = self.root / "mlflow-receipt.json"
            if not receipt_path.exists():
                write_json(path, {"status": "pending", "detail": "analysis snapshot not published yet"})
                return
            receipt = json.loads(receipt_path.read_text(encoding="utf-8"))
            previous = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
            if previous.get("run_id") == receipt["run_id"]:
                synchronized = previous.get("synced_actions", {})
            if (
                previous.get("run_id") == receipt["run_id"]
                and previous.get("status") == "synced"
                and previous.get("action_count") == len(actions)
                and previous.get("catalog_version") == catalog["current_catalog_version"]
            ):
                return
            traces = receipt.get("traces_by_item", {})
            for action in actions:
                checksum = hashlib.sha256(action.model_dump_json().encode()).hexdigest()
                if checksum in synchronized:
                    continue
                trace_id = traces.get(action.item_id)
                if trace_id is not None:
                    timestamp = action.recorded_at.isoformat()
                    body = {
                        "assessment": {
                            "assessment_name": "assisted_review_decision",
                            "trace_id": trace_id,
                            "source": {
                                "source_type": "CODE" if self.config.synthetic else "HUMAN",
                                "source_id": "037-synthetic-ui-test"
                                if self.config.synthetic
                                else action.actor,
                            },
                            "create_time": timestamp,
                            "last_update_time": timestamp,
                            "feedback": {"value": action.decision.value},
                            "metadata": {
                                "dataset_role": "assisted_review",
                                "eligible_for_independent_test": "false",
                                "review_scope": "displayed_window_identity_only",
                                "song_id": action.song_id or "",
                                "action_sha256": checksum,
                                "synthetic": str(self.config.synthetic).lower(),
                                "catalog_version": str(catalog["current_catalog_version"]),
                                "original_catalog_match": str(
                                    action.song_id in {s.song_id for s in self.config.catalog}
                                ).lower(),
                                "reference_state": "indexed_snapshot"
                                if action.song_id in {s.song_id for s in self.config.catalog}
                                else "registration_pending"
                                if action.song_id is not None
                                else "not_applicable",
                            },
                        }
                    }
                    request = Request(
                        f"{DEV_MLFLOW_URI}/api/3.0/mlflow/traces/{trace_id}/assessments",
                        data=json.dumps(body).encode(),
                        headers={"Content-Type": "application/json"},
                    )
                    with urlopen(request, timeout=5) as response:
                        assessment = json.load(response)
                    synchronized[checksum] = assessment["assessment"]["assessment_id"]
                else:
                    synchronized[checksum] = "action_artifact_only"
                write_json(
                    path, {"status": "pending", "run_id": receipt["run_id"], "synced_actions": synchronized}
                )
            uri = urlsplit(str(receipt["artifact_uri"]))
            target = Path(url2pathname(uri.path)).resolve()
            allowed = Path("E:/TrackSync/experiments/mlflow/artifacts").resolve()
            if uri.scheme != "file" or not target.is_relative_to(allowed):
                raise ValueError("unexpected MLflow artifact location")
            write_json(
                target / "review/actions.json",
                {
                    "dataset_role": "assisted_review",
                    "eligible_for_independent_test": False,
                    "review_scope": "displayed_window_identity_only",
                    "synthetic": self.config.synthetic,
                    "actions": [a.model_dump(mode="json") for a in actions],
                    "catalog_additions": catalog["catalog_additions"],
                    "catalog_version": catalog["current_catalog_version"],
                    "inference_catalog_size": len(self.config.catalog),
                    "catalog_targets": {
                        song.song_id: {
                            "title": song.title,
                            "artist": song.artist,
                            "original_catalog_match": song.song_id
                            in {base.song_id for base in self.config.catalog},
                        }
                        for song in self.catalog_store.entries()
                        if song.song_id in {a.song_id for a in actions}
                    },
                },
            )
            latest = {a.item_id: a for a in actions}
            confirmed = sum(a.decision.value != "unsure" for a in latest.values())
            metrics = {
                "human_actions": len(actions),
                "human_decided_items": confirmed,
                "human_unsure_items": len(latest) - confirmed,
                "review_catalog_additions": catalog["reference_registration_pending"],
            }
            body = {
                "run_id": receipt["run_id"],
                "metrics": [
                    {"key": key, "value": value, "timestamp": int(time.time() * 1000), "step": len(actions)}
                    for key, value in metrics.items()
                ],
            }
            request = Request(
                f"{DEV_MLFLOW_URI}/api/2.0/mlflow/runs/log-batch",
                data=json.dumps(body).encode(),
                headers={"Content-Type": "application/json"},
            )
            with urlopen(request, timeout=5) as response:
                response.read()
            write_json(
                path,
                {
                    "status": "synced",
                    "run_id": receipt["run_id"],
                    "synced_actions": synchronized,
                    "action_count": len(actions),
                    "catalog_version": catalog["current_catalog_version"],
                    "updated_at": datetime.now(UTC).isoformat(),
                },
            )
        except (OSError, ValueError, KeyError) as error:
            write_json(
                path,
                {
                    "status": "error",
                    "detail": str(error),
                    "run_id": receipt.get("run_id"),
                    "synced_actions": synchronized,
                },
            )
        finally:
            with self.sync_lock:
                self.sync_queued = False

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
            **self.catalog_store.snapshot(),
            "audit": [window.model_dump(mode="json") for window in self.config.audit],
            "candidates": [record.model_dump(mode="json") for record in self.records()],
            "actions": [action.model_dump(mode="json") for action in actions],
            "jobs": [
                json.loads(path.read_text(encoding="utf-8"))
                for path in sorted((self.root / "jobs").glob("*.json"))
            ],
            "source_packet_sha256": self.config.source_packet_sha256,
            "human_review_scope": "displayed_window_identity_only",
            "mlflow_sync": json.loads((self.root / "mlflow-sync.json").read_text(encoding="utf-8"))
            if (self.root / "mlflow-sync.json").exists()
            else {"status": "idle"},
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
        validate_action(
            action, action.item_id, suggestion, {song.song_id for song in self.catalog_store.entries()}
        )
        action = action.model_copy(update={"recorded_at": datetime.now(UTC)})
        with self.lock, (self.root / "actions.jsonl").open("a", encoding="utf-8", newline="\n") as stream:
            stream.write(action.model_dump_json() + "\n")
            stream.flush()
            os.fsync(stream.fileno())
        self.request_sync()
        return action


def handler_for(store: ReviewStore) -> type[BaseHTTPRequestHandler]:
    class Handler(BaseHTTPRequestHandler):
        def reply(self, code: int, value: JsonValue) -> None:
            body = json.dumps(value, ensure_ascii=False).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Referrer-Policy", "strict-origin-when-cross-origin")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self) -> None:
            path = urlsplit(self.path).path
            try:
                if path == "/" and urlsplit("http://" + self.headers.get("Host", "")).hostname == "127.0.0.1":
                    self.send_response(307)
                    self.send_header("Location", f"http://localhost:{self.server.server_port}/")
                    self.send_header("Referrer-Policy", "strict-origin-when-cross-origin")
                    self.send_header("Content-Length", "0")
                    self.end_headers()
                    return
                if path in ("/api/state", "/api/export"):
                    store.request_sync()
                    self.reply(200, store.state())
                    return
                if path in ("/api/catalog/search", "/api/catalog/youtube/search"):
                    try:
                        parameters = parse_qs(urlsplit(self.path).query, keep_blank_values=True)
                        allowed = {"q"} if path == "/api/catalog/youtube/search" else {"q", "country"}
                        if set(parameters) - allowed or any(
                            len(values) != 1 for values in parameters.values()
                        ):
                            raise ValueError("invalid search parameters")
                        query = CatalogQuery(
                            term=parameters.get("q", [""])[0], country=parameters.get("country", ["US"])[0]
                        )
                    except ValueError:
                        self.reply(400, {"detail": "검색어와 국가를 확인해 주세요."})
                        return
                    try:
                        self.reply(
                            200,
                            store.catalog_store.youtube.search(query)
                            if path == "/api/catalog/youtube/search"
                            else store.catalog_store.search(query),
                        )
                    except (ItunesError, YoutubeCatalogError):
                        self.reply(
                            502, {"detail": "곡 검색 서비스에 연결하지 못했어요. 잠시 후 다시 시도해 주세요."}
                        )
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
                self.send_header("Referrer-Policy", "strict-origin-when-cross-origin")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
            except (OSError, ValueError) as error:
                self.reply(500, {"detail": str(error)})

        def do_POST(self) -> None:
            path = urlsplit(self.path).path
            if path not in ("/api/review", "/api/catalog/add", "/api/catalog/youtube/add"):
                self.reply(404, {"detail": "not found"})
                return
            origin = self.headers.get("Origin")
            allowed_origins = {
                f"http://{host}:{self.server.server_port}" for host in ("127.0.0.1", "localhost")
            }
            if origin is not None and origin not in allowed_origins:
                self.reply(403, {"detail": "origin rejected"})
                return
            try:
                length = int(self.headers.get("Content-Length", "0"))
                if (
                    not 0 < length <= 65536
                    or self.headers.get("Content-Type", "").split(";")[0] != "application/json"
                ):
                    raise ValueError("expected a small JSON review action")
                content = self.rfile.read(length)
                if path == "/api/catalog/add":
                    selection = CatalogSelection.model_validate_json(content)
                    result = store.catalog_store.add(selection)
                    store.request_sync()
                elif path == "/api/catalog/youtube/add":
                    result = store.catalog_store.add_youtube(YoutubeSelection.model_validate_json(content))
                    store.request_sync()
                else:
                    action = ReviewAction.model_validate_json(content)
                    result = store.save(action).model_dump(mode="json")
            except (ItunesError, YoutubeCatalogError):
                self.reply(502, {"detail": "곡 정보를 확인하지 못했어요. 잠시 후 다시 시도해 주세요."})
            except KeyError:
                self.reply(
                    404,
                    {
                        "detail": "provider song not found"
                        if path == "/api/catalog/add"
                        else "unknown review item"
                    },
                )
            except (ValueError, ValidationError) as error:
                self.reply(400, {"detail": str(error)})
            except OSError as error:
                self.reply(500, {"detail": f"save failed: {error}"})
            else:
                self.reply(200, result)

    return Handler


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path("E:/TrackSync/experiments/review-037"))
    parser.add_argument("--legacy", type=Path, default=Path("E:/TrackSync/experiments/review-036"))
    parser.add_argument("--port", type=int, default=8765)
    options = parser.parse_args()
    store = ReviewStore(options.root, options.legacy)
    store.request_sync()
    with ThreadingHTTPServer(("127.0.0.1", options.port), handler_for(store)) as server:
        print(f"Assisted review: http://127.0.0.1:{options.port}/", flush=True)
        try:
            server.serve_forever()
        finally:
            store.executor.shutdown(wait=True)
            store.catalog_store.close()


if __name__ == "__main__":
    main()
