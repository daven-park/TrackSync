from __future__ import annotations

import hashlib
import json
import sqlite3
from contextlib import closing
from pathlib import Path

import pytest
from segment_audit_fixture import write_f096

from setlister.pipeline import segment_audit as audit

pytestmark = pytest.mark.integration


@pytest.fixture
def db(tmp_path: Path) -> Path:
    path = tmp_path / "audit.db"
    write_f096(path)
    return path


def test_main_writes_identical_bytes_twice(db: Path, tmp_path: Path) -> None:
    before = hashlib.sha256(db.read_bytes()).hexdigest()
    a, b = tmp_path / "a.json", tmp_path / "b.json"
    for output in (a, b):
        assert audit.main([str(db), "--out", str(output)]) == 0
        assert hashlib.sha256(db.read_bytes()).hexdigest() == before
    assert a.read_bytes() == b.read_bytes()
    expected = json.dumps(json.loads(a.read_bytes()), sort_keys=True, indent=2, ensure_ascii=False) + "\n"
    assert a.read_bytes() == expected.encode()
    assert set(tmp_path.iterdir()) == {db, a, b}


def test_report_carries_provenance_and_determinability(db: Path, tmp_path: Path) -> None:
    with closing(sqlite3.connect(db.as_uri() + "?mode=ro", uri=True)) as conn:
        rows = conn.execute("SELECT type, name, sql FROM sqlite_master").fetchall()
    schema = "\n".join(f"{kind}\t{name}\t{sql or ''}" for kind, name, sql in sorted(rows))
    text = audit.render_report(audit.build_report(db))
    report = json.loads(text)
    sources = report.pop("sources")
    assert [source["source_id"] for source in sources] == list(range(1, 7))
    assert report == {
        "report_schema": "096.1",
        "coverage_contract": "092",
        "input": {
            "file_name": db.name,
            "sha256": hashlib.sha256(db.read_bytes()).hexdigest(),
            "size_bytes": db.stat().st_size,
            "schema_sha256": hashlib.sha256(schema.encode()).hexdigest(),
            "read_mode": "sqlite mode=ro + query_only + authorizer allowlist",
        },
        "source_ids": None,
        "source_ids_not_found": [],
        "determinability": {
            "H1": {
                "from_rows": [
                    "coverage.raw_seconds and coverage.labels.*.raw of the stored rows",
                    "stage: whether the stored rows are post_merge",
                ],
                "needs_telemetry": [
                    "the aggregation query behind the handoff totals",
                    "raw seconds before merging for finished analyses",
                ],
            },
            "H2": {
                "from_rows": [
                    "coverage.out_of_range_seconds",
                    "attribution.cross_label_outside_overlap_seconds as a lower bound of merge gap filling",
                    "attribution.*_inside_overlap_seconds as the undetermined share",
                    "chunks.failed_only_seconds",
                ],
                "needs_telemetry": [
                    "pre_merge coverage recorded at finalize (092 X1-A)",
                    "the split of inside-overlap time between chunk overlap and gap filling",
                ],
            },
            "H3": {
                "from_rows": [
                    "loudness.actual, loudness.expected and loudness.delta",
                    "duration.fraction",
                    "duration.matches_last_chunk_end",
                ],
                "needs_telemetry": ["whether duration_seconds was probed or derived from the last chunk"],
            },
        },
    }
    for private in (
        str(tmp_path),
        tmp_path.as_posix(),
        tmp_path.name,
        "PRIVATE-",
        "private-096",
        "example.invalid",
    ):
        assert private not in text


def test_main_filters_sources_and_reports_unknown_ids(db: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert audit.main([str(db), "--source-id", "3", "--source-id", "99"]) == 0
    report = json.loads(capsys.readouterr().out)
    assert [source["source_id"] for source in report["sources"]] == [3]
    assert report["source_ids"] == [3, 99]
    assert report["source_ids_not_found"] == [99]
    assert audit.build_report(db, [99, 3, 99]) == audit.build_report(db, [3, 99])


def test_main_prints_to_stdout_without_out(db: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert audit.main([str(db)]) == 0
    assert capsys.readouterr() == (audit.render_report(audit.build_report(db)), "")


def test_main_refuses_existing_or_input_output(
    db: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    before = hashlib.sha256(db.read_bytes()).hexdigest()
    existing = tmp_path / "existing.json"
    existing.write_bytes(b"keep")
    for output in (existing, db):
        assert audit.main([str(db), "--out", str(output)]) == 2
        assert str(tmp_path) not in capsys.readouterr().err
    assert audit.main([str(tmp_path / "missing.db"), "--out", str(tmp_path / "new.json")]) == 2
    assert capsys.readouterr() == ("", "missing.db: not a regular file\n")
    assert existing.read_bytes() == b"keep"
    assert hashlib.sha256(db.read_bytes()).hexdigest() == before
    assert set(tmp_path.iterdir()) == {db, existing}


def test_configured_database_is_rejected_before_hashing(db: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SETLISTER_DATABASE_URL", f"sqlite:///{db}")

    def forbid_read(*args: object, **kwargs: object) -> None:
        pytest.fail("configured database opened")

    monkeypatch.setattr(Path, "open", forbid_read)
    with pytest.raises(audit.AuditInputError, match="^audit[.]db: configured database$"):
        audit.build_report(db)


def test_hash_error_hides_path(
    db: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    def fail_digest(file: object, digest: str) -> None:
        raise OSError(str(db))

    monkeypatch.setattr(hashlib, "file_digest", fail_digest)
    assert audit.main([str(db)]) == 2
    assert capsys.readouterr() == ("", "audit.db: unreadable\n")
