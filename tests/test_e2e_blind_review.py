"""Real HTTP protection for durable human labels, using an isolated synthetic packet."""

from __future__ import annotations

import hashlib
import json
import socket
import subprocess
import sys
import time
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

import httpx
import pytest
from pydantic import JsonValue

pytestmark = pytest.mark.e2e
SCRIPT = Path(__file__).resolve().parents[1] / "scripts/blind_044_server.py"


@contextmanager
def running_blind_server(root: Path) -> Iterator[httpx.Client]:
    with socket.socket() as reservation:
        reservation.bind(("127.0.0.1", 0))
        port = reservation.getsockname()[1]
    with (root / "server.log").open("a", encoding="utf-8") as log:
        process = subprocess.Popen(
            [sys.executable, str(SCRIPT), "--root", str(root), "--port", str(port)],
            stdout=log,
            stderr=subprocess.STDOUT,
        )
        try:
            with httpx.Client(base_url=f"http://127.0.0.1:{port}", timeout=3) as client:
                for _ in range(100):
                    try:
                        if client.get("/health").status_code == 200:
                            break
                    except httpx.ConnectError:
                        pass
                    assert process.poll() is None, (root / "server.log").read_text(encoding="utf-8")
                    time.sleep(0.1)
                else:
                    pytest.fail("isolated blind server did not become ready")
                yield client
        finally:
            process.terminate()
            process.wait(timeout=10)


def write_synthetic_packet(
    tmp_path: Path, title: str = "synthetic song", artist: str = "synthetic artist"
) -> str:
    payload: dict[str, JsonValue] = {
        "schema_version": 1,
        "synthetic": True,
        "sources": {"synthetic_fixture": "0" * 64},
        "videos": [
            {
                "video_id": "synthetic01",
                "title": "synthetic fixture",
                "url": "https://example.com",
                "assigned_split": "calibration",
            }
        ],
        "chapters": [
            {
                "video_id": "synthetic01",
                "chapter_index": 0,
                "start": 0.0,
                "end": 20.0,
                "title": "synthetic window",
            }
        ],
        "catalog": [
            {
                "song_id": "synthetic-track",
                "title": title,
                "artist": artist,
                "itunes_track_id": 1,
                "duration_seconds": 120.0,
                "origin": "seed",
            }
        ],
    }
    canonical = json.dumps(payload, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    packet_sha = hashlib.sha256(canonical.encode()).hexdigest()
    packet = {"packet_sha256": packet_sha, "payload": payload}
    (tmp_path / "review-data.json").write_text(json.dumps(packet), encoding="utf-8")
    (tmp_path / "protocol.json").write_text(json.dumps({"synthetic": True}), encoding="utf-8")
    manifest = {
        "packet_sha256": packet_sha,
        "synthetic": True,
        "files": {
            name: hashlib.sha256((tmp_path / name).read_bytes()).hexdigest()
            for name in ("review-data.json", "protocol.json")
        },
    }
    (tmp_path / "packet-manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    return packet_sha


def test_blind_review_persists_attested_labels_and_seals_after_restart(tmp_path: Path) -> None:
    packet_sha = write_synthetic_packet(tmp_path)
    request: dict[str, JsonValue] = {
        "packet_sha256": packet_sha,
        "video_id": "synthetic01",
        "chapter_index": 0,
        "reviewer": "synthetic_e2e_operator",
        "kind": "singing",
        "target": "catalog_song",
        "song_id": "synthetic-track",
        "title": "",
        "artist": "",
        "listened_independently": True,
        "predictions_seen": False,
    }
    with running_blind_server(tmp_path) as client:
        assert client.post("/api/seal", json={}).status_code == 422
        for field, value in (
            ("song_id", "unknown"),
            ("listened_independently", False),
            ("predictions_seen", True),
            ("kind", "talk"),
            ("packet_sha256", "0" * 64),
        ):
            assert client.post("/api/review", json={**request, field: value}).status_code == 422
        assert (
            client.post("/api/review", json=request, headers={"Origin": "https://example.com"}).status_code
            == 403
        )
        assert client.get("/health", headers={"Host": "example.com"}).status_code == 403
        assert client.get("/protocol.json").status_code == 404
        assert client.post("/api/review", json=request).json()["duplicate"] is False
        assert client.post("/api/review", json=request).json()["duplicate"] is True
        assert len((tmp_path / "reviews.jsonl").read_text(encoding="utf-8").splitlines()) == 1
        uncertain = {**request, "kind": "uncertain", "target": "unresolved", "song_id": None}
        assert client.post("/api/review", json=uncertain).status_code == 200
        seal = client.post("/api/seal", json={}).json()
        assert seal["sealed"] and seal["synthetic"]
    with running_blind_server(tmp_path) as client:
        assert client.get("/api/state").json()["reviewed"] == 1
        assert client.post("/api/seal", json={}).json() == seal
        document = client.get("/api/export").json()
        assert document["chapters"][0]["spans"][0]["target"] == "unresolved"
    snapshot = tmp_path / "sealed" / seal["review_sha256"]
    assert json.loads((snapshot / "manifest.json").read_text())["label_source"] == "synthetic_fixture"


def test_catalog_search_is_metadata_only_and_does_not_rewrite_seals(tmp_path: Path) -> None:
    packet_sha = write_synthetic_packet(tmp_path, "Señorita", "Shawn Mendes & Camila Cabello")
    with running_blind_server(tmp_path) as client:
        assert (
            client.post(
                "/api/review",
                json={
                    "packet_sha256": packet_sha,
                    "video_id": "synthetic01",
                    "chapter_index": 0,
                    "reviewer": "synthetic_search_operator",
                    "kind": "uncertain",
                    "target": "unresolved",
                    "song_id": None,
                    "listened_independently": True,
                    "predictions_seen": False,
                },
            ).status_code
            == 200
        )
        assert client.post("/api/seal", json={}).status_code == 200
        before = {p.relative_to(tmp_path): p.read_bytes() for p in tmp_path.rglob("*.json*")}
        state_before = client.get("/api/state").json()
        for query, kind in (("senorita shawn", "text"), ("senorita shawn mendex", "spelling")):
            response = client.get("/api/catalog-search", params={"q": query})
            assert response.status_code == 200
            assert response.json() == {
                "query": query,
                "total": 1,
                "metadata_only": True,
                "matches": [
                    {
                        "song_id": "synthetic-track",
                        "title": "Señorita",
                        "artist": "Shawn Mendes & Camila Cabello",
                        "match_kind": kind,
                    }
                ],
            }
            assert response.headers["Cache-Control"] == "no-store"
        assert client.get("/api/catalog-search").json()["total"] == 1
        assert client.get("/api/catalog-search?q=unknown").json()["matches"] == []
        for path in ("?q=a&q=b", "?other=x", "?q=x&other=y"):
            response = client.get("/api/catalog-search" + path)
            assert response.status_code == 422
            assert response.json() == {"detail": "검색어 q 하나만 사용할 수 있어요."}
        response = client.get("/api/catalog-search", params={"q": "x" * 201})
        assert response.status_code == 422
        assert response.json() == {"detail": "검색어는 200자 이내로 입력해 주세요."}
        assert client.get("/api/catalog-search", headers={"Host": "example.com"}).status_code == 403
        assert client.get("/reviews.jsonl").status_code == 404
        assert client.get("/api/state").json() == state_before
        assert {p.relative_to(tmp_path): p.read_bytes() for p in tmp_path.rglob("*.json*")} == before


def test_blind_search_uses_verified_metadata_aliases(tmp_path: Path) -> None:
    packet_sha = write_synthetic_packet(tmp_path, "Catch Catch", "YENA")
    bundle = {
        "schema_version": 1,
        "packet_sha256": packet_sha,
        "aliases": [{"song_id": "synthetic-track", "title": "캐치 캐치", "artist": "최예나"}],
    }
    (tmp_path / "catalog-search-aliases.json").write_text(json.dumps(bundle), encoding="utf-8")
    (tmp_path / "catalog-search-source.json").write_text("[]", encoding="utf-8")
    manifest = {
        "packet_sha256": packet_sha,
        "files": {
            name: hashlib.sha256((tmp_path / name).read_bytes()).hexdigest()
            for name in ("catalog-search-aliases.json", "catalog-search-source.json")
        },
    }
    (tmp_path / "catalog-search-manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    before = {p.name: p.read_bytes() for p in tmp_path.glob("*.json*")}
    with running_blind_server(tmp_path) as client:
        for query in ("캐치", "최예나", "catch 최예나", "캐치 yena"):
            result = client.get("/api/catalog-search", params={"q": query}).json()
            assert result["total"] == 1 and result["metadata_only"]
            assert result["matches"] == [
                {"song_id": "synthetic-track", "title": "Catch Catch", "artist": "YENA", "match_kind": "text"}
            ]
        assert client.get("/api/state").json()["reviewed"] == 0
        assert client.get("/catalog-search-aliases.json").status_code == 404
        assert client.get("/catalog-search-source.json").status_code == 404
        assert (
            client.get("/api/catalog-search?q=캐치", headers={"Host": "foreign.example"}).status_code == 403
        )
    assert {p.name: p.read_bytes() for p in tmp_path.glob("*.json*")} == before
    assert not (tmp_path / "reviews.jsonl").exists()
    (tmp_path / "catalog-search-aliases.json").write_text("{}", encoding="utf-8")
    failed = subprocess.run(
        [sys.executable, str(SCRIPT), "--root", str(tmp_path), "--port", "0"],
        capture_output=True,
        timeout=20,
    )
    assert failed.returncode != 0 and b"catalog alias sidecar changed" in failed.stderr
