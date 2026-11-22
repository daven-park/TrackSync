"""Durable, metadata-only extensions to a frozen review catalog."""

from __future__ import annotations

import hashlib
import json
import os
import threading
import time
import uuid
from collections.abc import Callable, Sequence
from datetime import UTC, datetime
from pathlib import Path

import httpx
from assist_037 import write_json
from pydantic import JsonValue, ValidationError
from review_youtube_040 import YoutubeReviewStore

from setlister.catalog.itunes import USER_AGENT, ItunesClient, ItunesError
from setlister.catalog.models import CatalogEntry, ItunesTrack
from setlister.pipeline.review_catalog import (
    CatalogAddition,
    CatalogQuery,
    CatalogSelection,
    ReviewSong,
    StoreCountry,
    catalog_version,
    existing_song_id,
    song_from_track,
)
from setlister.pipeline.review_youtube import YoutubeSelection, YoutubeSong, youtube_catalog_version


class ReviewCatalogStore:
    def __init__(
        self,
        root: Path,
        base: Sequence[CatalogEntry],
        base_sha: str,
        http: httpx.Client | None = None,
        sleep: Callable[[float], None] = time.sleep,
        clock: Callable[[], float] = time.monotonic,
        synthetic: bool = False,
    ) -> None:
        self.root = root
        self.root.mkdir(parents=True, exist_ok=True)
        self.base = list(base)
        self.base_sha = base_sha
        self.metadata_lock = threading.RLock()
        self.request_lock = threading.Lock()
        self.http = http if http is not None else httpx.Client(timeout=8, follow_redirects=True)
        self.http.headers["User-Agent"] = USER_AGENT
        self.http.event_hooks["response"].append(self._archive_response)
        self.client = ItunesClient(self.http, sleep=sleep)
        self.clock = clock
        self.synthetic = synthetic
        self.cache: dict[tuple[str, str], tuple[float, list[ItunesTrack]]] = {}
        self.last_response_sha256 = ""
        self.last_response_content = b""
        self.youtube = YoutubeReviewStore(root, base_sha, synthetic=synthetic)

    def close(self) -> None:
        self.http.close()
        self.youtube.close()

    def _archive_response(self, response: httpx.Response) -> None:
        content = response.read()
        checksum = hashlib.sha256(content).hexdigest()
        directory = self.root / "receipts/catalog-http"
        directory.mkdir(parents=True, exist_ok=True)
        path = directory / (checksum + ".body")
        if not path.exists():
            temporary = directory / (uuid.uuid4().hex + ".tmp")
            with temporary.open("wb") as stream:
                stream.write(content)
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temporary, path)
        elif hashlib.sha256(path.read_bytes()).hexdigest() != checksum:
            raise OSError("archived provider response checksum mismatch")
        write_json(
            directory / (uuid.uuid4().hex + ".json"),
            {
                "schema_version": 39,
                "synthetic": self.synthetic,
                "url": str(response.request.url),
                "status_code": response.status_code,
                "retrieved_at": datetime.now(UTC).isoformat(),
                "response_sha256": checksum,
                "response_bytes": len(content),
            },
        )
        self.last_response_sha256 = checksum
        self.last_response_content = content

    def _is_song(self, track_id: int) -> bool:
        payload: dict[str, JsonValue] = json.loads(self.last_response_content)
        rows = payload["results"]
        return isinstance(rows, list) and any(
            isinstance(row, dict) and row.get("trackId") == track_id and row.get("kind") == "song"
            for row in rows
        )

    def additions(self) -> list[CatalogAddition]:
        with self.metadata_lock:
            path = self.root / "catalog-additions.jsonl"
            if not path.exists():
                return []
            records = [
                CatalogAddition.model_validate_json(line)
                for line in path.read_text(encoding="utf-8").splitlines()
            ]
            catalog_version(self.base_sha, records)
            ids = [record.song.itunes_track_id for record in records]
            if len(set(ids)) != len(ids) or any(
                existing_song_id(track_id, self.base, []) for track_id in ids
            ):
                raise ValueError("duplicate provider ID in review catalog additions")
            return records

    def entries(self) -> list[CatalogEntry | ReviewSong | YoutubeSong]:
        return [
            *self.base,
            *(record.song for record in self.additions()),
            *(record.song for record in self.youtube.records()),
        ]

    def snapshot(self) -> dict[str, JsonValue]:
        records = self.additions()
        youtube = self.youtube.records()
        entries = [
            {
                **entry.model_dump(mode="json"),
                "original_catalog_match": True,
                "reference_state": "indexed_snapshot",
            }
            for entry in self.base
        ]
        entries += [
            {
                **record.song.model_dump(mode="json"),
                "origin": "user_added",
                "original_catalog_match": False,
                "reference_state": record.reference_state,
            }
            for record in records
        ]
        entries += [
            {
                **record.song.model_dump(mode="json"),
                "origin": "user_added",
                "original_catalog_match": False,
                "reference_state": record.reference_state,
            }
            for record in youtube
        ]
        return {
            "catalog": entries,
            "catalog_additions": [record.model_dump(mode="json") for record in [*records, *youtube]],
            "current_catalog_version": youtube_catalog_version(
                self.base_sha, catalog_version(self.base_sha, records), youtube
            ),
            "inference_catalog_size": len(self.base),
            "reference_registration_pending": len(records) + len(youtube),
        }

    def search(self, query: CatalogQuery) -> dict[str, JsonValue]:
        key = (query.term.casefold(), query.country.value)
        with self.request_lock:
            cached = self.cache.get(key)
            if cached is not None and self.clock() - cached[0] < 600:
                tracks = cached[1]
            else:
                tracks = self.client.search_tracks(query.term, country=query.country.value)
                # Validate before caching so malformed metadata never becomes an empty-success cache entry.
                for track in tracks:
                    if not self._is_song(track.trackId):
                        raise ItunesError("provider returned a non-song result")
                    self._song(track, query.country)
                self.cache[key] = (self.clock(), tracks)
        if not tracks and query.country != StoreCountry.US:
            fallback = self.search(CatalogQuery(term=query.term, country=StoreCountry.US))
            return {
                **fallback,
                "requested_country": query.country.value,
                "searched_countries": [query.country.value, "US"],
                "note": f"{query.country.value} 목록에 결과가 없어 미국 목록도 검색했어요.",
            }
        records = self.additions()
        base_ids = {entry.itunes_track_id for entry in self.base}
        return {
            "query": query.term,
            "country": query.country.value,
            "requested_country": query.country.value,
            "searched_countries": [query.country.value],
            "note": "",
            "results": [
                {
                    "song": self._song(track, query.country).model_dump(mode="json"),
                    "existing_song_id": existing_song_id(track.trackId, self.base, records),
                    "original_catalog_match": track.trackId in base_ids,
                }
                for track in tracks
            ],
        }

    @staticmethod
    def _song(track: ItunesTrack, country: StoreCountry) -> ReviewSong:
        try:
            return song_from_track(track, country)
        except ValidationError as error:
            raise ItunesError("provider returned invalid song metadata") from error

    def _registered(self, song_id: str, added: bool) -> dict[str, JsonValue]:
        snapshot = self.snapshot()
        entry = next(row for row in snapshot["catalog"] if row["song_id"] == song_id)
        return {
            "song_id": song_id,
            "entry": entry,
            "added": added,
            "catalog_version": snapshot["current_catalog_version"],
            "reference_state": entry["reference_state"],
        }

    def add(self, selection: CatalogSelection) -> dict[str, JsonValue]:
        with self.metadata_lock:
            known = existing_song_id(selection.itunes_track_id, self.base, self.additions())
            if known is not None:
                return self._registered(known, False)
        with self.request_lock:
            tracks = self.client.lookup_tracks([selection.itunes_track_id], country=selection.country.value)
            chosen = next((track for track in tracks if track.trackId == selection.itunes_track_id), None)
            if chosen is None or not self._is_song(selection.itunes_track_id):
                raise KeyError("provider song not found")
            song = self._song(chosen, selection.country)
            response_sha = self.last_response_sha256
        with self.metadata_lock:
            known = existing_song_id(selection.itunes_track_id, self.base, self.additions())
            if known is not None:
                return self._registered(known, False)
            record = CatalogAddition(
                song=song,
                base_packet_sha256=self.base_sha,
                source_response_sha256=response_sha,
                actor="synthetic_test" if self.synthetic else "local_operator",
            )
            with (self.root / "catalog-additions.jsonl").open("a", encoding="utf-8", newline="\n") as stream:
                stream.write(record.model_dump_json() + "\n")
                stream.flush()
                os.fsync(stream.fileno())
            return self._registered(song.song_id, True)

    def add_youtube(self, selection: YoutubeSelection) -> dict[str, JsonValue]:
        song, added = self.youtube.add(selection)
        return self._registered(song.song_id, added)
