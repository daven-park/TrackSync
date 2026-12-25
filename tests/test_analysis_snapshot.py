import ast
from datetime import UTC
from importlib.util import resolve_name
from pathlib import Path

import pytest
from analysis_snapshot_fixtures import (
    CREATED,
    SECRET,
    T0,
    UPDATED,
    add_source,
    capture_sql,
    memory_db,
    seed_s1,
    seed_s2,
)
from pydantic import ValidationError

from setlister.db.models import (
    SegmentLabel,
    SegmentRecord,
    SourceLoudnessRecord,
    SourceStatus,
    TrackKind,
    TrackMethod,
    TrackRecord,
    TrackSuggestionRecord,
)
from setlister.pipeline import analysis_snapshot as adapter
from setlister.pipeline.analysis_snapshot import read_analysis_snapshot
from setlister.tracking.outbox import Outcome

pytestmark = pytest.mark.unit


def test_s1_snapshot_matches_the_stored_rows() -> None:
    with memory_db() as (_, session, uid):
        snap = read_analysis_snapshot(session, seed_s1(session, uid))
    assert snap is not None
    assert (snap.outcome, snap.platform, snap.duration_seconds) == (Outcome.PARTIAL, "youtube", 25.4)
    assert (snap.created_at, snap.updated_at) == (CREATED, UPDATED)
    assert CREATED.replace(tzinfo=UTC).timestamp() * 1000 == T0
    assert [(c.chunk_index, c.status, c.attempt_count, c.start_time, c.end_time) for c in snap.chunks] == [
        (0, "done", 0, 0.0, 15.0),
        (1, "failed", 0, 13.0, 25.4),
    ]
    assert snap.segment_stage == "post_merge"
    assert [(s.label, s.start, s.end, s.confidence) for s in snap.segments] == [
        ("singing", 0, 5, 0.3),
        ("bgm", 6, 7, None),
        ("talk", 6.5, 7.5, None),
        ("singing", 8, 30, 0.8),
        ("talk", 10, 15, None),
        ("bgm", 12, 14, None),
        ("talk", 14, 16, None),
        ("humming", 26, 27, None),
    ]
    assert {s.model for s in snap.segments} == {"panns@1"}
    assert [
        (
            t.start_seconds,
            t.end_seconds,
            t.kind,
            t.method,
            t.singing_score,
            t.title_present,
            t.suggestion_count,
        )
        for t in snap.tracks
    ] == [
        (0.0, 5.0, "song", "segment", 0.42, False, 0),
        (0.0, None, "chapter", "manual", None, True, 0),
        (8.0, 25.4, "song", "segment", 0.9, False, 3),
    ]
    assert snap.loudness == (50,) * 26


def test_reading_twice_gives_the_same_snapshot_and_ignores_other_analyses() -> None:
    with memory_db() as (_, session, uid):
        sid = seed_s1(session, uid)
        first = read_analysis_snapshot(session, sid)
        assert first is not None
        other = add_source(session, uid, SourceStatus.DONE, None, None)
        track = TrackRecord(
            source_id=other,
            start_time=0.0,
            end_time=1.0,
            kind=TrackKind.SONG,
            method=TrackMethod.SEGMENT,
            confidence=0.5,
        )
        session.add(track)
        session.flush()
        session.add(
            TrackSuggestionRecord(
                id="other", track_id=track.id, rank=1, song_id=SECRET, title=SECRET, artist=SECRET
            )
        )
        session.commit()
        assert first == read_analysis_snapshot(session, sid) == read_analysis_snapshot(session, sid)


def test_read_is_select_only_and_never_names_private_columns() -> None:
    with memory_db() as (engine, session, uid):
        sid = seed_s1(session, uid)
        sql = capture_sql(engine)
        sql.clear()
        snap = read_analysis_snapshot(session, sid)
        assert not session.new and not session.dirty and not session.deleted
        assert snap is not None and SECRET not in snap.model_dump_json()
        assert len(sql) == 5 and all(s.startswith("SELECT") for s in sql)
        statements = " ".join(sql).replace("tracks.title IS NOT NULL", "")
        for token in (
            "sources.title",
            "source_url",
            "thumbnail_url",
            "channel_name",
            "user_id",
            "audio_path",
            "tracks.artist",
            "tracks.note",
            "tracks.title",
            "track_song_suggestions.title",
            "track_song_suggestions.artist",
            "song_id",
            "email",
            "google_sub",
            "FROM users",
        ):
            assert token not in statements


@pytest.mark.parametrize(
    "status",
    [
        SourceStatus.RECORDING,
        SourceStatus.QUEUED,
        SourceStatus.DOWNLOADING,
        SourceStatus.EXTRACTING_AUDIO,
        SourceStatus.SEGMENTING,
        None,
    ],
)
def test_non_terminal_or_missing_source_is_none_after_one_select(status: SourceStatus | None) -> None:
    with memory_db() as (engine, session, uid):
        sid = 9999 if status is None else add_source(session, uid, status, None, None)
        sql = capture_sql(engine)
        sql.clear()
        assert read_analysis_snapshot(session, sid) is None
        assert len(sql) == 1 and sql[0].startswith("SELECT")


def test_empty_and_upload_snapshots() -> None:
    with memory_db() as (_, session, uid):
        for sid, outcome, platform in (
            (seed_s2(session, uid), Outcome.FAILED, "upload"),
            (add_source(session, uid, SourceStatus.DONE, None, None), Outcome.DONE, None),
        ):
            snap = read_analysis_snapshot(session, sid)
            assert snap is not None
            assert (snap.outcome, snap.platform, snap.duration_seconds) == (outcome, platform, None)
            assert snap.chunks == snap.segments == snap.tracks == ()
            assert snap.segment_stage == "empty" and snap.loudness is None
            assert snap == read_analysis_snapshot(session, sid)


@pytest.mark.parametrize(
    ("indices", "stage"), [((0,), "pre_merge"), ((0, None), "mixed"), ((None,), "post_merge"), ((), "empty")]
)
def test_segment_stage_follows_096(indices: tuple[int | None, ...], stage: str) -> None:
    with memory_db() as (_, session, uid):
        sid = add_source(session, uid, SourceStatus.DONE, None, None)
        for index in indices:
            session.add(
                SegmentRecord(
                    source_id=sid,
                    chunk_index=index,
                    start_time=0.0,
                    end_time=1.0,
                    label=SegmentLabel.TALK,
                    model="panns@1",
                )
            )
        session.commit()
        snap = read_analysis_snapshot(session, sid)
        assert snap is not None and snap.segment_stage == stage and len(snap.segments) == len(indices)


@pytest.mark.parametrize("values", [[True, 3], [1.5], ["x"], {"a": 1}, None, [50, 101]])
def test_corrupt_rows_raise_without_echoing_input(values: object) -> None:
    with memory_db() as (_, session, uid):
        sid = add_source(session, uid, SourceStatus.DONE, None, None)
        if values is None:
            session.add(
                TrackRecord(
                    source_id=sid,
                    start_time=0.0,
                    kind=TrackKind.SONG,
                    method=TrackMethod.SEGMENT,
                    confidence=1.5,
                )
            )
        else:
            session.add(SourceLoudnessRecord(source_id=sid, values=values))
        if values == [50, 101]:
            session.add(
                SegmentRecord(
                    source_id=sid, start_time=0.0, end_time=1.0, label=SegmentLabel.TALK, model="PANNs@1.0"
                )
            )
            session.commit()
            snap = read_analysis_snapshot(session, sid)
            assert snap is not None and snap.segments[0].model == "PANNs@1.0" and snap.loudness == (50, 101)
            return
        session.commit()
        with pytest.raises(ValidationError) as exc:
            read_analysis_snapshot(session, sid)
        assert "input_value" not in str(exc.value) and "1.5" not in str(exc.value)


def _imports(path: Path) -> set[str]:
    modules: set[str] = set()
    package = ".".join(path.parent.parts[path.parts.index("setlister") :])
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            modules.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            module = resolve_name("." * node.level + (node.module or ""), package)
            modules.add(module)
            if module == "setlister.pipeline":
                modules.update(f"{module}.{alias.name}" for alias in node.names)
    return modules


def test_module_imports_and_dependency_direction() -> None:
    path = Path(adapter.__file__)
    assert _imports(path) == {
        "datetime",
        "typing",
        "pydantic",
        "sqlalchemy",
        "sqlalchemy.orm",
        "setlister.db.models",
        "setlister.pipeline.segment_audit",
        "setlister.pipeline.segment_facts",
        "setlister.segmentation.coverage",
        "setlister.segmentation.spans",
        "setlister.tracking.artifacts",
        "setlister.tracking.outbox",
        "setlister.tracking.payload",
    }
    for package in ("ingest", "api", "db", "tracking", "segmentation", "recognition"):
        for source in (path.parents[1] / package).rglob("*.py"):
            assert "setlister.pipeline.analysis_snapshot" not in _imports(source), source
