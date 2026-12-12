"""Versioned accepted-sample review; prior scoring is recorded while predictions stay hidden."""

from __future__ import annotations

import argparse
import json
import os
import threading
from datetime import UTC, datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Literal
from urllib.parse import parse_qs, urlsplit

from assist_037 import write_json
from blind_044 import verify_packet
from diagnose_042 import sha
from prepare_062 import ROOT
from pydantic import BaseModel, ConfigDict, Field, JsonValue, ValidationError
from review_aliases_053 import load_aliases

from setlister.pipeline.label_review import (
    ChapterReview,
    ReviewChapter,
    ReviewDocument,
    ReviewKind,
    ReviewSpan,
    ReviewTarget,
    validate_review,
)
from setlister.pipeline.review_search import search_review_catalog

DEFAULT_ROOT = ROOT / "review/batch-01"


class ClipInput(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", str_strip_whitespace=True)

    packet_sha256: str
    video_id: str
    chapter_index: int = Field(ge=0)
    reviewer: str = Field(min_length=1, max_length=80)
    kind: ReviewKind
    target: ReviewTarget
    song_id: str | None
    title: str = Field(default="", max_length=300)
    artist: str = Field(default="", max_length=300)
    listened_independently: Literal[True]
    predictions_seen: Literal[False]


class ClipRecord(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    schema_version: Literal[44] = 44
    synthetic: bool
    request: ClipInput
    review: ReviewDocument
    review_sha256: str


class BlindStore:
    def __init__(self, root: Path) -> None:
        self.root = root.resolve()
        self.packet = verify_packet(root)
        self.aliases = load_aliases(root, self.packet)
        self.lock = threading.RLock()
        self.chapters = {(c.video_id, c.chapter_index): c for c in self.packet.payload.chapters}
        self.catalog_ids = {s.song_id for s in self.packet.payload.catalog}
        self.latest: dict[tuple[str, int], ClipRecord] = {}
        path = self.root / "reviews.jsonl"
        if path.exists():
            for line in path.read_text(encoding="utf-8").splitlines():
                record = ClipRecord.model_validate_json(line)
                expected = self.document(record.request, record.review.reviewed_at)
                assert record.review == expected and record.synthetic == self.packet.payload.synthetic
                chapter = self.chapter(record.request)
                assert record.review_sha256 == validate_review(
                    expected, self.packet.packet_sha256, [chapter], self.catalog_ids
                )
                self.latest[(chapter.video_id, chapter.chapter_index)] = record

    def chapter(self, request: ClipInput) -> ReviewChapter:
        if request.packet_sha256 != self.packet.packet_sha256:
            raise ValueError("검수 자료가 변경됐어요. 새로고침해 주세요.")
        key = (request.video_id, request.chapter_index)
        if key not in self.chapters:
            raise LookupError("알 수 없는 청취 항목이에요.")
        return self.chapters[key]

    def document(self, request: ClipInput, timestamp: datetime) -> ReviewDocument:
        clip = self.chapter(request)
        span = ReviewSpan(
            start=clip.start,
            end=clip.end,
            kind=request.kind,
            target=request.target,
            expected_song_id=request.song_id,
            title=request.title,
            artist=request.artist,
            evidence="explicit_whole_window_listening_attestation",
        )
        document = ReviewDocument(
            schema_version=1,
            packet_sha256=self.packet.packet_sha256,
            reviewer=request.reviewer,
            reviewed_at=timestamp,
            listened_independently=request.listened_independently,
            predictions_seen=request.predictions_seen,
            chapters=[
                ChapterReview(
                    video_id=clip.video_id, chapter_index=clip.chapter_index, reviewed=True, spans=[span]
                )
            ],
        )
        validate_review(document, self.packet.packet_sha256, [clip], self.catalog_ids)
        return document

    def save(self, request: ClipInput) -> dict[str, JsonValue]:
        document = self.document(request, datetime.now(UTC))
        chapter = self.chapter(request)
        key = (chapter.video_id, chapter.chapter_index)
        with self.lock:
            previous = self.latest.get(key)
            if previous is not None and previous.request == request:
                return {
                    "saved": True,
                    "duplicate": True,
                    "reviewed": len(self.latest),
                    "total": len(self.chapters),
                }
            record = ClipRecord(
                synthetic=self.packet.payload.synthetic,
                request=request,
                review=document,
                review_sha256=validate_review(
                    document, self.packet.packet_sha256, [chapter], self.catalog_ids
                ),
            )
            with (self.root / "reviews.jsonl").open("a", encoding="utf-8", newline="\n") as stream:
                stream.write(record.model_dump_json() + "\n")
                stream.flush()
                os.fsync(stream.fileno())
            self.latest[key] = record
            return {
                "saved": True,
                "duplicate": False,
                "reviewed": len(self.latest),
                "total": len(self.chapters),
            }

    def state(self) -> dict[str, JsonValue]:
        with self.lock:
            reviewers = {r.request.reviewer for r in self.latest.values()}
            return {
                "total": len(self.chapters),
                "reviewed": len(self.latest),
                "ready_to_seal": len(self.latest) == len(self.chapters) and len(reviewers) == 1,
                "synthetic": self.packet.payload.synthetic,
                "reviews": {
                    f"{v}:{i}": r.request.model_dump(mode="json") for (v, i), r in self.latest.items()
                },
            }

    def export(self) -> ReviewDocument:
        with self.lock:
            reviewers = {r.request.reviewer for r in self.latest.values()}
            reviewer = next(iter(reviewers)) if len(reviewers) == 1 else "mixed_or_pending_reviewers"
            chapters = []
            for key, chapter in self.chapters.items():
                record = self.latest.get(key)
                chapters.append(
                    record.review.chapters[0]
                    if record
                    else ChapterReview(
                        video_id=chapter.video_id,
                        chapter_index=chapter.chapter_index,
                        reviewed=False,
                        spans=[],
                    )
                )
            timestamp = max((r.review.reviewed_at for r in self.latest.values()), default=datetime.now(UTC))
            return ReviewDocument(
                schema_version=1,
                packet_sha256=self.packet.packet_sha256,
                reviewer=reviewer,
                reviewed_at=timestamp,
                listened_independently=True,
                predictions_seen=False,
                chapters=chapters,
            )

    def seal(self) -> dict[str, JsonValue]:
        with self.lock:
            verify_packet(self.root)
            if not self.state()["ready_to_seal"]:
                raise ValueError("같은 검수자로 모든 항목을 저장한 뒤 봉인할 수 있어요.")
            document = self.export()
            digest = validate_review(
                document, self.packet.packet_sha256, self.packet.payload.chapters, self.catalog_ids
            )
            destination = self.root / "sealed" / digest
            destination.mkdir(parents=True, exist_ok=True)
            values = {
                "review.json": document.model_dump(mode="json"),
                "packet.json": self.packet.model_dump(mode="json"),
                "manifest.json": {
                    "review_sha256": digest,
                    "packet_sha256": self.packet.packet_sha256,
                    "synthetic": self.packet.payload.synthetic,
                    "protocol_sha256": sha(self.root / "protocol.json"),
                    "recognition_scored": True,
                    "predictions_exposed_to_reviewer": False,
                    "scope": "displayed_20s_windows",
                    "label_source": "synthetic_fixture"
                    if self.packet.payload.synthetic
                    else "human_reviewer_attestation",
                },
            }
            for name, value in values.items():
                path = destination / name
                if path.exists():
                    assert json.loads(path.read_text(encoding="utf-8")) == value, "sealed content changed"
                else:
                    write_json(path, value)
            return {"sealed": True, "review_sha256": digest, "synthetic": self.packet.payload.synthetic}


def make_server(root: Path, port: int) -> ThreadingHTTPServer:
    store = BlindStore(root)

    class Handler(BaseHTTPRequestHandler):
        def send_json(self, code: int, value: JsonValue) -> None:
            self.send_bytes(code, json.dumps(value, ensure_ascii=False).encode("utf-8"), "application/json")

        def send_bytes(self, code: int, body: bytes, content_type: str) -> None:
            self.send_response(code)
            self.send_header("Content-Type", content_type + "; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.end_headers()
            self.wfile.write(body)

        def local_host(self) -> bool:
            try:
                parsed = urlsplit("//" + self.headers.get("Host", ""))
                return (
                    parsed.hostname in ("localhost", "127.0.0.1") and parsed.port == self.server.server_port
                )
            except ValueError:
                return False

        def do_GET(self) -> None:
            if not self.local_host():
                self.send_json(403, {"detail": "로컬 주소에서만 열 수 있어요."})
                return
            path = urlsplit(self.path).path
            if path == "/" and self.headers["Host"].startswith("127.0.0.1"):
                self.send_response(307)
                self.send_header("Location", f"http://localhost:{self.server.server_port}/")
                self.send_header("Content-Length", "0")
                self.end_headers()
            elif path == "/":
                html = Path(__file__).with_name("blind_044.html")
                if html.is_file():
                    self.send_bytes(200, html.read_bytes(), "text/html")
                else:
                    self.send_json(503, {"detail": "검수 화면을 준비하고 있어요."})
            elif path == "/health":
                self.send_json(
                    200,
                    {
                        "status": "ok",
                        "synthetic": store.packet.payload.synthetic,
                        "packet_sha256": store.packet.packet_sha256,
                    },
                )
            elif path == "/api/packet":
                self.send_json(200, store.packet.model_dump(mode="json"))
            elif path == "/api/catalog-search":
                try:
                    parameters = parse_qs(urlsplit(self.path).query, keep_blank_values=True)
                    if set(parameters) - {"q"} or len(parameters.get("q", [])) > 1:
                        raise ValueError("검색어 q 하나만 사용할 수 있어요.")
                    result = search_review_catalog(
                        store.packet.payload.catalog, parameters.get("q", [""])[0], aliases=store.aliases
                    )
                    self.send_json(200, result.model_dump(mode="json"))
                except ValueError as error:
                    self.send_json(422, {"detail": str(error)})
            elif path == "/api/state":
                self.send_json(200, store.state())
            elif path == "/api/export":
                self.send_json(200, store.export().model_dump(mode="json"))
            else:
                self.send_json(404, {"detail": "페이지를 찾을 수 없어요."})

        def do_POST(self) -> None:
            allowed_origins = {
                f"http://{host}:{self.server.server_port}" for host in ("localhost", "127.0.0.1")
            }
            if not self.local_host() or self.headers.get("Origin") not in (None, *allowed_origins):
                self.send_json(403, {"detail": "같은 로컬 검수 화면에서만 저장할 수 있어요."})
                return
            try:
                size = int(self.headers.get("Content-Length", "0"))
                if not 0 < size <= 65536:
                    self.send_json(413, {"detail": "요청 크기를 확인해 주세요."})
                    return
                value = json.loads(self.rfile.read(size))
                if self.headers.get("Content-Type", "").split(";")[0] != "application/json":
                    raise ValueError("JSON 요청만 저장할 수 있어요.")
                if self.path == "/api/review":
                    result = store.save(ClipInput.model_validate(value))
                elif self.path == "/api/seal":
                    if value != {}:
                        raise ValueError("봉인 요청은 빈 JSON이어야 해요.")
                    result = store.seal()
                else:
                    self.send_json(404, {"detail": "알 수 없는 저장 경로예요."})
                    return
                self.send_json(200, result)
            except LookupError as error:
                self.send_json(404, {"detail": str(error)})
            except (ValueError, ValidationError, AssertionError) as error:
                self.send_json(422, {"detail": str(error)})
            except OSError:
                self.send_json(500, {"detail": "디스크 저장에 실패했어요. 같은 항목을 다시 저장해 주세요."})

    return ThreadingHTTPServer(("127.0.0.1", port), Handler)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=DEFAULT_ROOT)
    parser.add_argument("--port", type=int, default=8773)
    options = parser.parse_args()
    server = make_server(options.root, options.port)
    print(f"Blind review: http://localhost:{options.port}/", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
