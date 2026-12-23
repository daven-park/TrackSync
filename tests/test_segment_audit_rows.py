from __future__ import annotations

import sqlite3
from contextlib import closing
from pathlib import Path

import pytest
from segment_audit_fixture import write_f096

from setlister.pipeline import segment_audit

pytestmark = pytest.mark.integration


@pytest.fixture
def f096(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("SETLISTER_DATABASE_URL", raising=False)
    path = tmp_path / "f096.db"
    write_f096(path)
    return path


def test_load_sources_reads_fixture_f096(f096: Path) -> None:
    before = f096.read_bytes()
    with closing(segment_audit.open_readonly(f096)) as connection:
        sources = segment_audit.load_sources(connection)

    assert f096.read_bytes() == before
    assert list(f096.parent.iterdir()) == [f096]
    assert [source.source_id for source in sources] == [1, 2, 3, 4, 5, 6]
    assert [source.status for source in sources] == [
        "done",
        "done",
        "partial",
        "segmenting",
        "done",
        "failed",
    ]
    assert [source.platform for source in sources] == [
        "youtube",
        None,
        "upload",
        "youtube",
        "youtube",
        "youtube",
    ]
    assert [source.duration_seconds for source in sources] == pytest.approx(
        [25.4, None, 20.0, 12.0, 10.0, 30.0], abs=1e-9
    )
    assert [source.stage for source in sources] == [
        "post_merge",
        "post_merge",
        "post_merge",
        "pre_merge",
        "mixed",
        "empty",
    ]
    assert [source.models for source in sources] == [
        {"panns@1": 8},
        {"heuristic@0": 2},
        {"panns@1": 1},
        {"panns@1": 4},
        {"panns@1": 2},
        {},
    ]
    assert [source.rejected for source in sources] == [
        {"invalid_span": count, "unknown_label": count} for count in (0, 0, 0, 1, 0, 0)
    ]
    assert [(source.loudness_length, source.loudness_unreadable) for source in sources] == [
        (26, False),
        (None, False),
        (None, False),
        (None, True),
        (None, False),
        (None, False),
    ]
    expected_segments = [
        [
            (None, "singing", 0.0, 5.0, 0.9),
            (None, "bgm", 6.0, 7.0, None),
            (None, "talk", 6.5, 7.5, None),
            (None, "singing", 8.0, 30.0, 0.42),
            (None, "talk", 10.0, 15.0, None),
            (None, "bgm", 12.0, 14.0, None),
            (None, "talk", 14.0, 16.0, None),
            (None, "humming", 26.0, 27.0, None),
        ],
        [(None, "singing", 0.0, 5.0, None), (None, "talk", 5.0, 10.0, None)],
        [(None, "singing", 0.0, 12.0, 0.7)],
        [(0, "talk", 0.0, 10.0, None), (1, "singing", 8.0, 12.0, None)],
        [(None, "singing", 0.0, 4.0, None), (0, "talk", 4.0, 8.0, None)],
        [],
    ]
    expected_chunks = [
        [(0, "done", 0.0, 15.0), (1, "done", 10.0, 25.4)],
        [],
        [(0, "done", 0.0, 15.0), (1, "failed", 10.0, 20.0)],
        [(0, "done", 0.0, 10.0), (1, "done", 8.0, 12.5)],
        [],
        [(0, "failed", 0.0, 30.0)],
    ]
    for source, segments, chunks in zip(sources, expected_segments, expected_chunks, strict=True):
        assert source.created_at == source.updated_at == "2026-01-01 00:00:00.000000"
        assert len(source.segments) == len(segments)
        for stored, (chunk_index, label, start, end, confidence) in zip(
            source.segments, segments, strict=True
        ):
            assert stored.chunk_index == chunk_index
            assert stored.span.label == label
            assert stored.span.model == next(iter(source.models))
            assert (stored.span.start, stored.span.end, stored.span.confidence) == pytest.approx(
                (start, end, confidence), abs=1e-9
            )
        assert len(source.chunks) == len(chunks)
        for chunk, (chunk_index, status, start, end) in zip(source.chunks, chunks, strict=True):
            assert (chunk.chunk_index, chunk.status, chunk.attempt_count) == (chunk_index, status, 0)
            assert (chunk.start_time, chunk.end_time) == pytest.approx((start, end), abs=1e-9)


@pytest.mark.parametrize(("source_ids", "expected"), [([4, 1, 99], [1, 4]), ([4, 4, 1], [1, 4]), ([], [])])
def test_load_sources_filters_by_source_id(f096: Path, source_ids: list[int], expected: list[int]) -> None:
    with closing(segment_audit.open_readonly(f096)) as connection:
        assert [source.source_id for source in segment_audit.load_sources(connection, source_ids)] == expected


def test_load_sources_never_returns_private_values(f096: Path) -> None:
    with closing(segment_audit.open_readonly(f096)) as connection:
        result = [source.model_dump_json() for source in segment_audit.load_sources(connection)]

    for row in result:
        for private_value in ("PRIVATE-", "private-096", "example.invalid", "private-sub-096"):
            assert private_value not in row


def test_load_sources_rejects_unsupported_schema(f096: Path) -> None:
    with closing(sqlite3.connect(f096)) as connection:
        connection.execute("DROP TABLE segments")
        connection.commit()

    with (
        closing(segment_audit.open_readonly(f096)) as connection,
        pytest.raises(segment_audit.AuditInputError, match="^unsupported schema$") as caught,
    ):
        segment_audit.load_sources(connection)

    assert caught.value.__cause__ is None
    assert caught.value.__suppress_context__
