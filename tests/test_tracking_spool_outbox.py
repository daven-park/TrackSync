import hashlib
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from sqlalchemy import Engine
from sqlalchemy.exc import SQLAlchemyError
from tracking_spool_fixtures import (
    backfill_artifacts,
    fail_on,
    live_full_artifacts,
    make_v1_outbox,
    opening_and_terminal,
    outbox_at,
    seed_v1_rows,
    table_dump,
    upload_failed_artifacts,
)

from setlister.tracking import outbox as ob
from setlister.tracking import spool
from setlister.tracking.artifacts import ArtifactFacts, build_artifact_bundle
from setlister.tracking.keys import analysis_key
from setlister.tracking.outbox import ensure_outbox_schema, make_outbox_engine
from setlister.tracking.recorder import OutboxRecorder
from setlister.tracking.rest import FailureKind, MlflowRun

pytestmark = pytest.mark.integration


def test_outbox_schema_v2_adds_the_artifact_spool_table(tmp_path: Path) -> None:
    engine = make_outbox_engine(tmp_path / "outbox.db")
    try:
        ensure_outbox_schema(engine)
        ensure_outbox_schema(engine)
        with engine.connect() as conn:
            assert conn.exec_driver_sql("PRAGMA user_version").scalar_one() == 2
            tables = conn.exec_driver_sql("SELECT name FROM sqlite_master WHERE type='table'")
            assert set(tables.scalars()) == {
                "tracking_outbox_runs",
                "tracking_outbox_events",
                "tracking_outbox_artifacts",
            }
            columns = conn.exec_driver_sql("PRAGMA table_info(tracking_outbox_artifacts)")
            assert [(r[1], r[2], r[3], r[5]) for r in columns] == [
                ("analysis_key", "VARCHAR(32)", 1, 1),
                ("artifact_schema_version", "VARCHAR(8)", 1, 0),
                ("body", "TEXT", 1, 0),
                ("sha256", "VARCHAR(64)", 1, 0),
                ("size_bytes", "INTEGER", 1, 0),
                ("created_ms", "BIGINT", 1, 0),
            ]
            fk = conn.exec_driver_sql("PRAGMA foreign_key_list(tracking_outbox_artifacts)").one()
            assert fk[2:5] == ("tracking_outbox_runs", "analysis_key", "analysis_key")
    finally:
        engine.dispose()


def test_outbox_schema_migrates_v1_rows_unchanged(tmp_path: Path) -> None:
    engine = make_v1_outbox(tmp_path / "outbox.db")
    try:
        seed_v1_rows(engine)
        runs = table_dump(engine, "tracking_outbox_runs")
        events = table_dump(engine, "tracking_outbox_events")
        for _ in range(2):
            ensure_outbox_schema(engine)
            with engine.connect() as conn:
                assert conn.exec_driver_sql("PRAGMA user_version").scalar_one() == 2
            assert table_dump(engine, "tracking_outbox_runs") == runs
            assert table_dump(engine, "tracking_outbox_events") == events
            assert table_dump(engine, "tracking_outbox_artifacts") == []
    finally:
        engine.dispose()


def _dump(engine: Engine) -> list[list[tuple[str | int | None, ...]]]:
    return [table_dump(engine, table.name) for table in ob.OUTBOX_METADATA.sorted_tables]


@pytest.mark.parametrize("registered", [False, True])
def test_add_terminal_stores_the_spool_atomically(tmp_path: Path, registered: bool) -> None:
    engine, box = outbox_at(tmp_path / "outbox.db")
    try:
        opening, terminal = opening_and_terminal(live_full_artifacts())
        if registered:
            box.register(opening, now_ms=1)
        doc = ob.ArtifactSpool(artifact_schema_version="1", body='{"x":1}')
        assert box.add_terminal(opening, terminal, now_ms=2, artifact_spool=doc) == ob.EnqueueResult.ADDED
        (event,) = box.events(opening.analysis_key)
        assert event.kind == ob.EventKind.TERMINAL and event.terminal == terminal
        assert box.artifact_spool(opening.analysis_key) == ob.SpooledArtifacts(
            artifact_schema_version="1",
            body=doc.body,
            sha256=hashlib.sha256(doc.body.encode("ascii")).hexdigest(),
            size_bytes=len(doc.body),
            created_ms=2,
        )
        other, end = opening_and_terminal(upload_failed_artifacts())
        assert box.add_terminal(other, end, now_ms=3) == ob.EnqueueResult.ADDED
        assert box.artifact_spool(other.analysis_key) is None
        assert box.artifact_spool("missing") is None
    finally:
        engine.dispose()


_VERSION_ERROR = "artifact spool version has an invalid format"
_BODY_ERROR = "artifact spool body must be printable ascii"


@pytest.mark.parametrize(
    ("version", "body", "error"),
    [
        ("0", "x", _VERSION_ERROR),
        ("v1", "x", _VERSION_ERROR),
        ("", "x", _VERSION_ERROR),
        ("123456789", "x", _VERSION_ERROR),
        ("0", "", _VERSION_ERROR),
        ("1", "", _BODY_ERROR),
        ("1", "é", _BODY_ERROR),
        ("1", "a\nb", _BODY_ERROR),
        ("1", "a\tb", _BODY_ERROR),
        ("1", "a\x7f", _BODY_ERROR),
        ("1", "oversize-invalid", _BODY_ERROR),
        ("1", "oversize", "artifact spool body exceeds the size limit"),
        ("1", "limit", None),
        ("12345678", "limit", None),
    ],
)
def test_add_terminal_rejects_malformed_spool_documents(
    tmp_path: Path, version: str, body: str, error: str | None
) -> None:
    engine, box = outbox_at(tmp_path / "outbox.db")
    try:
        opening, terminal = opening_and_terminal(live_full_artifacts())
        if body in ("limit", "oversize", "oversize-invalid"):
            body = (
                "a" * ob.ARTIFACT_SPOOL_MAX_BYTES
                + {"limit": "", "oversize": "a", "oversize-invalid": "\n"}[body]
            )
        doc = ob.ArtifactSpool(artifact_schema_version=version, body=body)
        if error is None:
            assert box.add_terminal(opening, terminal, now_ms=1, artifact_spool=doc) == ob.EnqueueResult.ADDED
            return
        before = _dump(engine)
        bad_opening = opening.model_copy(update={"run_name": "invalid"})
        bad_record = terminal.record.model_copy(update={"tags": {"!": "x"}})
        bad_terminal = terminal.model_copy(update={"record": bad_record})
        with pytest.raises(ob.OutboxPayloadError, match="run name must match the analysis key"):
            box.add_terminal(bad_opening, bad_terminal, now_ms=1, artifact_spool=doc)
        with pytest.raises(ob.OutboxPayloadError, match="tag key has an invalid format"):
            box.add_terminal(opening, bad_terminal, now_ms=1, artifact_spool=doc)
        with pytest.raises(ob.OutboxPayloadError) as exc:
            box.add_terminal(opening, terminal, now_ms=1, artifact_spool=doc)
        assert str(exc.value) == error
        assert _dump(engine) == before
    finally:
        engine.dispose()


@pytest.mark.parametrize("registered", [False, True])
def test_add_terminal_rolls_back_when_the_spool_insert_fails(tmp_path: Path, registered: bool) -> None:
    engine, box = outbox_at(tmp_path / "outbox.db")
    try:
        opening, terminal = opening_and_terminal(live_full_artifacts())
        if registered:
            box.register(opening, now_ms=1)
        fail_on(engine, "tracking_outbox_artifacts", "INSERT")
        before = _dump(engine)
        doc = ob.ArtifactSpool(artifact_schema_version="1", body="facts")
        with pytest.raises(SQLAlchemyError, match="injected"):
            box.add_terminal(opening, terminal, now_ms=2, artifact_spool=doc)
        assert _dump(engine) == before
        assert box.add_terminal(opening, terminal, now_ms=3) == ob.EnqueueResult.ADDED
    finally:
        engine.dispose()


def test_repeated_terminals_preserve_the_original_spool(tmp_path: Path) -> None:
    engine, box = outbox_at(tmp_path / "outbox.db")
    try:
        opening, terminal = opening_and_terminal(live_full_artifacts())
        first, second, third = [
            ob.ArtifactSpool(artifact_schema_version="1", body=s) for s in ("S1", "S2", "S3")
        ]
        assert box.add_terminal(opening, terminal, now_ms=1, artifact_spool=first) == ob.EnqueueResult.ADDED
        original = box.artifact_spool(opening.analysis_key)
        assert original is not None and original.body == first.body
        events = table_dump(engine, "tracking_outbox_events")
        changed = terminal.model_copy(update={"end_time_ms": terminal.end_time_ms + 1})
        for end, doc, expected in (
            (terminal, second, ob.EnqueueResult.DUPLICATE),
            (terminal, None, ob.EnqueueResult.DUPLICATE),
            (changed, third, ob.EnqueueResult.CONFLICT),
        ):
            assert box.add_terminal(opening, end, now_ms=2, artifact_spool=doc) == expected
            assert table_dump(engine, "tracking_outbox_events") == events
            assert box.artifact_spool(opening.analysis_key) == original
        other, end = opening_and_terminal(upload_failed_artifacts())
        assert box.add_terminal(other, end, now_ms=3) == ob.EnqueueResult.ADDED
        assert box.add_terminal(other, end, now_ms=4, artifact_spool=first) == ob.EnqueueResult.DUPLICATE
        assert box.artifact_spool(other.analysis_key) is None
    finally:
        engine.dispose()


def test_migrated_v1_terminals_have_no_spool(tmp_path: Path) -> None:
    engine = make_v1_outbox(tmp_path / "outbox.db")
    try:
        keys = seed_v1_rows(engine)
        ensure_outbox_schema(engine)
        box = ob.TrackingOutbox(engine)
        for key in keys:
            assert box.artifact_spool(key) is None
        doc = ob.ArtifactSpool(artifact_schema_version="1", body="facts")
        result = box.add_terminal(*opening_and_terminal(live_full_artifacts()), now_ms=20, artifact_spool=doc)
        assert result == ob.EnqueueResult.DUPLICATE
        assert box.artifact_spool(keys[0]) is None
    finally:
        engine.dispose()


def _assert_no_finalized_spools(engine: Engine) -> None:
    with engine.connect() as conn:
        assert (
            conn.exec_driver_sql(
                "SELECT analysis_key FROM tracking_outbox_runs WHERE state = 'finalized' "
                "INTERSECT SELECT analysis_key FROM tracking_outbox_artifacts"
            ).first()
            is None
        )


def _claim(box: ob.TrackingOutbox, now_ms: int) -> ob.Claim:
    claim = box.claim_next(ob.new_owner_token(), now_ms=now_ms)
    assert claim is not None
    return claim


def test_spool_survives_retries_stops_and_requeue(tmp_path: Path) -> None:
    engine, box = outbox_at(tmp_path / "outbox.db")
    try:
        opening, terminal = opening_and_terminal(live_full_artifacts())
        key = opening.analysis_key
        doc = ob.ArtifactSpool(artifact_schema_version="1", body='{"x":1}')
        box.add_terminal(opening, terminal, now_ms=1, artifact_spool=doc)
        original = box.artifact_spool(key)
        assert original is not None
        now = 2
        claim = _claim(box, now)
        assert box.artifact_spool(key) == original
        claim = box.renew(claim, now_ms=now + 1)
        assert box.artifact_spool(key) == original
        for attempt in (1, 2):
            now += 2
            assert box.record_failure(claim, FailureKind.TRANSIENT, "boom", now_ms=now) == ob.RowState.PENDING
            assert box.artifact_spool(key) == original
            now += ob.backoff_seconds(attempt) * 1000 + 1
            claim = _claim(box, now)
            assert box.artifact_spool(key) == original
        box.release(claim, now_ms=now + 1)
        assert box.artifact_spool(key) == original
        claim = _claim(box, now + 2)
        assert box.artifact_spool(key) == original
        box.stop(claim, ob.StopReason.PERMANENT, "x", now_ms=now + 3)
        assert box.artifact_spool(key) == original
        assert box.requeue(key, now_ms=now + 4)
        assert box.artifact_spool(key) == original
        _assert_no_finalized_spools(engine)
    finally:
        engine.dispose()


def _resolve_run(box: ob.TrackingOutbox) -> ob.Claim:
    run = MlflowRun(run_id="r1", start_time=1, artifact_uri="mlflow-artifacts:/1/r1/artifacts")
    return box.set_run_id(_claim(box, 2), run, duplicate_count=0, now_ms=3)


def test_finalize_deletes_the_spool(tmp_path: Path) -> None:
    engine, box = outbox_at(tmp_path / "outbox.db")
    try:
        opening, terminal = opening_and_terminal(live_full_artifacts())
        key = opening.analysis_key
        doc = ob.ArtifactSpool(artifact_schema_version="1", body='{"x":1}')
        box.add_terminal(opening, terminal, now_ms=1, artifact_spool=doc)
        claim = _resolve_run(box)
        assert box.artifact_spool(key) is not None
        (event,) = box.pending_events(claim)
        box.finalize(claim, event.seq, now_ms=4)
        row = box.snapshot(key)
        assert row is not None and row.state == ob.RowState.FINALIZED
        assert box.events(key)[0].state == ob.EventState.SENT
        assert box.artifact_spool(key) is None
        assert box.add_terminal(opening, terminal, now_ms=5, artifact_spool=doc) == ob.EnqueueResult.DUPLICATE
        assert box.artifact_spool(key) is None
        _assert_no_finalized_spools(engine)
    finally:
        engine.dispose()


def test_finalize_keeps_the_spool_when_it_cannot_commit(tmp_path: Path) -> None:
    engine, box = outbox_at(tmp_path / "outbox.db")
    try:
        opening, terminal = opening_and_terminal(live_full_artifacts())
        key = opening.analysis_key
        doc = ob.ArtifactSpool(artifact_schema_version="1", body='{"x":1}')
        box.add_terminal(opening, terminal, now_ms=1, artifact_spool=doc)
        original = box.artifact_spool(key)
        assert original is not None
        claim = _resolve_run(box)
        (event,) = box.pending_events(claim)
        assert event.state == ob.EventState.PENDING
        expired = claim.lease_until_ms + 1
        with pytest.raises(ob.LeaseLostError):
            box.finalize(claim, event.seq, now_ms=expired)
        assert box.events(key) == [event]
        assert box.artifact_spool(key) == original

        claim = _claim(box, expired + 1)
        fail_on(engine, "tracking_outbox_artifacts", "DELETE")
        with pytest.raises(SQLAlchemyError, match="injected"):
            box.finalize(claim, event.seq, now_ms=expired + 2)
        row = box.snapshot(key)
        assert row is not None and row.state == ob.RowState.PENDING
        assert box.events(key) == [event]
        assert box.artifact_spool(key) == original
        _assert_no_finalized_spools(engine)
    finally:
        engine.dispose()


@pytest.mark.parametrize("facts", [live_full_artifacts(), upload_failed_artifacts(), backfill_artifacts()])
@pytest.mark.parametrize("reverse", [False, True])
def test_bundle_regenerates_after_restart_and_retries(
    tmp_path: Path, facts: ArtifactFacts, reverse: bool
) -> None:
    path = tmp_path / "outbox.db"
    engine, box = outbox_at(path)
    try:
        opening, terminal = opening_and_terminal(facts)
        source = facts
        if reverse:
            source = facts.model_copy(update={"segments": facts.segments[::-1], "tracks": facts.tracks[::-1]})
        doc = spool.encode_artifact_facts(source, opening=opening, terminal=terminal)
        box.add_terminal(opening, terminal, now_ms=1, artifact_spool=doc)
    finally:
        engine.dispose()

    engine, box = outbox_at(path)
    try:
        now = 2
        for attempt in (1, 2):
            claim = _claim(box, now)
            assert (
                box.record_failure(claim, FailureKind.TRANSIENT, "boom", now_ms=now + 1)
                == ob.RowState.PENDING
            )
            now += ob.backoff_seconds(attempt) * 1000 + 2
        result = spool.load_artifact_bundle(box, facts.analysis_key)
        assert result.status == spool.SpoolStatus.READY
        assert result.bundle == build_artifact_bundle(facts)
    finally:
        engine.dispose()


@pytest.mark.parametrize("case", ["absent", "finalized", "version", "checksum", "body", "json", "key"])
def test_load_reports_absent_unsupported_and_corrupt(tmp_path: Path, case: str) -> None:
    engine, box = outbox_at(tmp_path / "outbox.db")
    try:
        facts = live_full_artifacts()
        opening, terminal = opening_and_terminal(facts)
        doc = spool.encode_artifact_facts(facts, opening=opening, terminal=terminal)
        if case == "version":
            doc = ob.ArtifactSpool(artifact_schema_version="2", body=doc.body)
        elif case == "json":
            doc = ob.ArtifactSpool(artifact_schema_version="1", body="not json")
        elif case == "key":
            opening, terminal = opening_and_terminal(upload_failed_artifacts())
        key = opening.analysis_key
        box.add_terminal(opening, terminal, now_ms=1, artifact_spool=None if case == "absent" else doc)
        if case == "finalized":
            claim = _resolve_run(box)
            (event,) = box.pending_events(claim)
            box.finalize(claim, event.seq, now_ms=4)
        elif case in ("checksum", "body"):
            with engine.begin() as conn:
                if case == "checksum":
                    conn.exec_driver_sql("UPDATE tracking_outbox_artifacts SET sha256 = ?", ("0" * 64,))
                else:
                    conn.exec_driver_sql("UPDATE tracking_outbox_artifacts SET body = ?", (doc.body + " ",))
        before = box.artifact_spool(key)
        result = spool.load_artifact_bundle(box, key)
        assert result.bundle is None
        if case in ("absent", "finalized"):
            assert result.status == spool.SpoolStatus.ABSENT
        elif case == "version":
            assert result.status == spool.SpoolStatus.UNSUPPORTED_VERSION
            assert before is not None
            assert box.artifact_spool(key) == before
        else:
            assert result.status == spool.SpoolStatus.CORRUPT
    finally:
        engine.dispose()


_SALT = b"q" * 32
_SOURCE_ID = 987654321
_CREATED_AT = datetime(2031, 7, 9, tzinfo=UTC)


def _finish(
    recorder: OutboxRecorder,
    facts: ArtifactFacts,
    *,
    source_id: int = _SOURCE_ID,
    delay_ms: int = 0,
    **kwargs: ArtifactFacts,
) -> bool:
    opening, terminal = opening_and_terminal(facts)
    epoch = datetime(1970, 1, 1, tzinfo=UTC)
    return recorder.analysis_finished(
        source_id,
        _CREATED_AT,
        started_at=epoch + timedelta(milliseconds=opening.start_time_ms),
        tags=opening.tags,
        outcome=terminal.outcome,
        ended_at=epoch + timedelta(milliseconds=terminal.end_time_ms + delay_ms),
        record=terminal.record,
        run_kind=opening.run_kind,
        **kwargs,
    )


@pytest.mark.parametrize("facts", [live_full_artifacts(), upload_failed_artifacts(), backfill_artifacts()])
def test_recorder_spools_artifacts_under_its_own_key(tmp_path: Path, facts: ArtifactFacts) -> None:
    engine, box = outbox_at(tmp_path / "outbox.db")
    try:
        recorder = OutboxRecorder(box, salt=_SALT)
        key = analysis_key(_SALT, _SOURCE_ID, _CREATED_AT)
        original = facts.analysis_key
        assert key != original
        assert _finish(recorder, facts, artifacts=facts) is True
        stored = box.artifact_spool(key)
        assert stored is not None
        assert spool.decode_artifact_facts(stored, analysis_key=key).analysis_key == key
        assert spool.load_artifact_bundle(box, key).status == spool.SpoolStatus.READY
        assert box.artifact_spool(original) is None
        assert facts.analysis_key == original
        assert _finish(recorder, facts, artifacts=facts) is True
        assert box.artifact_spool(key) == stored
    finally:
        engine.dispose()


@pytest.mark.parametrize("error", ["ArtifactSpoolError", "RuntimeError"])
def test_recorder_skips_only_the_spool_on_mismatch(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, monkeypatch: pytest.MonkeyPatch, error: str
) -> None:
    engine, box = outbox_at(tmp_path / "outbox.db")
    try:
        recorder = OutboxRecorder(box, salt=_SALT)
        facts = live_full_artifacts()
        key = analysis_key(_SALT, _SOURCE_ID, _CREATED_AT)
        delay = 1
        if error == "RuntimeError":
            delay = 0

            def fail(*args: object, **kwargs: object) -> None:
                raise RuntimeError(f"{key} {_SOURCE_ID} segments")

            monkeypatch.setattr("setlister.tracking.recorder.encode_artifact_facts", fail)
        assert _finish(recorder, facts, delay_ms=delay, artifacts=facts) is True
        (event,) = box.events(key)
        assert event.kind == ob.EventKind.TERMINAL
        assert box.artifact_spool(key) is None
        assert caplog.messages == [f"tracking recorder analysis_finished artifacts skipped: {error}"]
        for raw in (key, facts.analysis_key, str(_SOURCE_ID), "segments", "tracks"):
            assert raw not in caplog.text
    finally:
        engine.dispose()


def test_recorder_without_artifacts_matches_099(tmp_path: Path, caplog: pytest.LogCaptureFixture) -> None:
    engine, box = outbox_at(tmp_path / "outbox.db")
    try:
        recorder = OutboxRecorder(box, salt=_SALT)
        facts = live_full_artifacts()
        key = analysis_key(_SALT, _SOURCE_ID, _CREATED_AT)
        assert _finish(recorder, facts) is True
        (event,) = box.events(key)
        assert event.terminal == opening_and_terminal(facts)[1]
        assert box.artifact_spool(key) is None
        assert caplog.messages == []

        fail_on(engine, "tracking_outbox_artifacts", "INSERT")
        other = analysis_key(_SALT, _SOURCE_ID + 1, _CREATED_AT)
        assert _finish(recorder, facts, source_id=_SOURCE_ID + 1, artifacts=facts) is False
        assert caplog.messages == ["tracking recorder analysis_finished skipped: IntegrityError"]
        assert box.events(other) == []
        assert box.artifact_spool(other) is None
    finally:
        engine.dispose()
