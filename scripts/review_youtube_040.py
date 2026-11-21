"""Metadata-only YouTube search and durable, separately versioned review additions."""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
import threading
import time
import uuid
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path

from assist_037 import write_json
from pydantic import JsonValue

from setlister.pipeline.review_catalog import CatalogQuery
from setlister.pipeline.review_youtube import (
    SourceEvidence,
    YoutubeAddition,
    YoutubeMetadata,
    YoutubeSelection,
    YoutubeSong,
    youtube_catalog_version,
    youtube_song,
)


class YoutubeCatalogError(Exception):
    """Metadata lookup failed; never a successful empty result."""


class YoutubeReviewStore:
    def __init__(
        self,
        root: Path,
        base_sha: str,
        synthetic: bool = False,
        runner: Callable[[list[str]], subprocess.CompletedProcess[str]] | None = None,
    ) -> None:
        self.root = root
        self.base_sha = base_sha
        self.synthetic = synthetic
        self.runner = runner if runner is not None else self._execute
        self.request_lock = threading.Lock()
        self.metadata_lock = threading.RLock()
        self.cache: dict[str, tuple[float, list[YoutubeSong]]] = {}

    @staticmethod
    def _execute(arguments: list[str]) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            arguments, capture_output=True, text=True, encoding="utf-8", timeout=35, check=False
        )

    def records(self) -> list[YoutubeAddition]:
        with self.metadata_lock:
            path = self.root / "catalog-youtube-additions.jsonl"
            rows = (
                [
                    YoutubeAddition.model_validate_json(line)
                    for line in path.read_text(encoding="utf-8").splitlines()
                ]
                if path.exists()
                else []
            )
            youtube_catalog_version(self.base_sha, "", rows)
            if len({row.song.song_id for row in rows}) != len(rows):
                raise ValueError("duplicate YouTube additions")
            return rows

    def _call(self, target: str, search: bool) -> tuple[dict[str, JsonValue], str]:
        arguments = [
            sys.executable,
            "-m",
            "yt_dlp",
            "--ignore-config",
            "--no-cache-dir",
            "--skip-download",
            "--dump-single-json",
            "--socket-timeout",
            "10",
            "--retries",
            "0",
            "--extractor-retries",
            "0",
        ]
        arguments += (
            ["--flat-playlist"]
            if search
            else [
                "--no-playlist",
                "--no-check-formats",
                "--ignore-no-formats-error",
                "--extractor-args",
                "youtube:skip=hls,dash",
            ]
        )
        arguments.append(target)
        directory = self.root / "receipts/catalog-youtube"
        directory.mkdir(parents=True, exist_ok=True)
        receipt: dict[str, JsonValue] = {
            "schema_version": 40,
            "synthetic": self.synthetic,
            "target": target,
            "operation": "search" if search else "lookup",
            "retrieved_at": datetime.now(UTC).isoformat(),
            "metadata_only": True,
            "response_kind": "yt_dlp_extractor_output",
        }
        try:
            result = self.runner(arguments)
            content = result.stdout.encode("utf-8")
            checksum = hashlib.sha256(content).hexdigest()
            receipt.update(
                {"exit_code": result.returncode, "response_sha256": checksum, "stderr": result.stderr}
            )
            path = directory / (checksum + ".json")
            if path.exists():
                if path.read_bytes() != content:
                    raise OSError("YouTube response checksum mismatch")
            else:
                temporary = directory / (uuid.uuid4().hex + ".tmp")
                with temporary.open("wb") as stream:
                    stream.write(content)
                    stream.flush()
                    os.fsync(stream.fileno())
                os.replace(temporary, path)
            if result.returncode:
                raise YoutubeCatalogError("YouTube metadata service failed")
            data = json.loads(content)
            if not isinstance(data, dict):
                raise ValueError("invalid YouTube metadata object")
            receipt["status"] = "ok"
            return data, checksum
        except (OSError, ValueError, subprocess.TimeoutExpired, YoutubeCatalogError) as error:
            receipt.update({"status": "error", "error": str(error)})
            raise YoutubeCatalogError("YouTube 조회가 실패했어요. 잠시 후 다시 시도해 주세요.") from error
        finally:
            write_json(directory / ("request-" + uuid.uuid4().hex + ".json"), receipt)

    @staticmethod
    def _song(data: JsonValue) -> YoutubeSong:
        if not isinstance(data, dict):
            raise YoutubeCatalogError("invalid YouTube result")
        clean = {key: value for key, value in data.items() if value is not None}
        try:
            return youtube_song(YoutubeMetadata.model_validate(clean))
        except ValueError as error:
            raise YoutubeCatalogError("YouTube 곡 정보를 확인하지 못했어요.") from error

    def search(self, query: CatalogQuery) -> dict[str, JsonValue]:
        key = query.term.casefold()
        with self.request_lock:
            cached = self.cache.get(key)
            if cached is not None and time.monotonic() - cached[0] < 600:
                songs = cached[1]
            else:
                data, _ = self._call("ytsearch8:" + query.term + " official audio", True)
                entries = data.get("entries")
                if not isinstance(entries, list):
                    raise YoutubeCatalogError("invalid YouTube search response")
                songs = [self._song(row) for row in entries]
                self.cache[key] = (time.monotonic(), songs)
        registered = {record.song.song_id for record in self.records()}
        return {
            "query": query.term,
            "provider": "youtube",
            "results": [
                {
                    "song": song.model_dump(mode="json"),
                    "existing_song_id": song.song_id if song.song_id in registered else None,
                    "original_catalog_match": False,
                }
                for song in songs
            ],
        }

    def add(self, selection: YoutubeSelection) -> tuple[YoutubeSong, bool]:
        song_id = "yt:" + selection.video_id
        with self.metadata_lock:
            known = next((row.song for row in self.records() if row.song.song_id == song_id), None)
            if known is not None:
                return known, False
        with self.request_lock:
            data, checksum = self._call("https://www.youtube.com/watch?v=" + selection.video_id, False)
            song = self._song(data)
            if song.youtube_video_id != selection.video_id:
                raise ValueError("YouTube 응답 ID가 선택한 영상과 달라요.")
            if song.source_evidence == SourceEvidence.UNVERIFIED:
                raise ValueError(
                    "공식 채널 또는 유통 음원 출처를 확인하지 못했어요. 다른 음원을 선택해 주세요."
                )
        with self.metadata_lock:
            known = next((row.song for row in self.records() if row.song.song_id == song_id), None)
            if known is not None:
                return known, False
            record = YoutubeAddition(
                song=song,
                base_packet_sha256=self.base_sha,
                source_response_sha256=checksum,
                actor="synthetic_test" if self.synthetic else "local_operator",
            )
            with (self.root / "catalog-youtube-additions.jsonl").open(
                "a", encoding="utf-8", newline="\n"
            ) as stream:
                stream.write(record.model_dump_json() + "\n")
                stream.flush()
                os.fsync(stream.fileno())
            return song, True
