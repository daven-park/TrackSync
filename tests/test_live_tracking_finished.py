import json
from contextlib import nullcontext
from dataclasses import replace
from unittest.mock import Mock, patch

import live_tracking_fixtures as f
import pytest
from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import sessionmaker

from setlister.db.models import ChunkRecord, Platform, SegmentRecord, SourceRecord, SourceStatus, TrackRecord
from setlister.ingest import pipeline
from setlister.pipeline.analysis_snapshot import read_analysis_snapshot
from setlister.pipeline.live_facts import IncompleteTimingError, live_analysis_facts
from setlister.pipeline.live_tracking import AnalysisNotTerminalError, LiveTracking
from setlister.tracking.artifacts import ArtifactPrivacyError
from setlister.tracking.lifecycle import TrackingRuntime
from setlister.tracking.outbox import OutboxError, TrackingOutbox
from setlister.tracking.payload import iso_ms
from setlister.tracking.spool import load_artifact_bundle

pytestmark = pytest.mark.unit


@pytest.fixture(autouse=True)
def isolated_pipeline(monkeypatch, tmp_path):
    with f.isolated_pipeline(monkeypatch, tmp_path):
        yield


@pytest.fixture
def runtime(tmp_path):
    with f.runtime_at(tmp_path) as runtime:
        yield runtime


@pytest.fixture
def path(tmp_path):
    return tmp_path / "tracking" / "outbox.db"


def assert_terminal(path, key, plan):
    rows = f.outbox_rows(path)
    (event,) = [e for e in rows["events"] if e["kind"] == "terminal"]
    assert event["analysis_key"] == key
    assert json.loads(event["body"]) == plan.terminal.model_dump(mode="json")
    with f.reopened(path) as box:
        assert box.snapshot(key).opening == plan.opening
        loaded = load_artifact_bundle(box, key)
        assert loaded.status == "ready"
        assert loaded.bundle.files == plan.bundle.files


@pytest.mark.parametrize("case", ["done", "partial"])
def test_finished_queues_the_terminal_with_its_spool(runtime, path, case):
    key, plan = f.finished_plan(runtime, case)
    runtime.close()
    assert_terminal(path, key, plan)
    assert plan.opening.start_time_ms == f.T0 + 30000
    assert plan.terminal.outcome == case


def test_finished_passes_the_config_catalog_sha256(runtime: TrackingRuntime) -> None:
    expected = "682fbb7476f9e79a09d611fff21f5880d230df56a3c7bed5cd219c59c7ff4ab2"
    config = replace(f.CONFIG, catalog_sha256=expected)
    with (
        f.pipeline_db() as (engine, session, user),
        patch("setlister.pipeline.live_tracking.live_analysis_facts", wraps=live_analysis_facts) as facts,
    ):
        sid = f.add_queued_source(session, user, Platform.UPLOAD)
        tracking = LiveTracking(
            config,
            runtime=lambda: runtime,
            session_factory=sessionmaker(engine),
            clock_ms=f.FakeClock().ms,
        )
        f.measured_upload(tracking.hooks(), session, sid)
        facts.assert_called_once()
        assert facts.call_args.kwargs["catalog_sha256"] == expected


@pytest.mark.parametrize("case", ["extract", "download"])
def test_failed_analyses_are_recorded_too(runtime, path, case):
    key, plan = f.finished_plan(runtime, case)
    assert_terminal(path, key, plan)
    assert plan.terminal.outcome == "failed"
    assert plan.opening.start_time_ms == f.T0 + (60000 if case == "download" else 30000)


def test_unstarted_analysis_registers_at_its_terminal_time(runtime, path):
    key, plan = f.finished_plan(runtime, wall=(RuntimeError(), *f.UP_HOOK_WALL[1:]))
    assert_terminal(path, key, plan)
    assert plan.opening.start_time_ms == plan.terminal.end_time_ms == f.T0 + 90000
    assert plan.opening.tags["tracksync.registered_at"] == iso_ms(f.T0 + 90000)


def test_as_of_is_read_after_the_snapshot(runtime):
    order = []

    def snapshot(session, sid):
        result = read_analysis_snapshot(session, sid)
        order.append("read")
        return result

    def clock():
        order.append("clock")
        return f.FakeClock().ms()

    with (
        f.pipeline_db() as (engine, session, user),
        patch("setlister.pipeline.live_tracking.read_analysis_snapshot", snapshot),
    ):
        sid = f.add_queued_source(session, user, Platform.UPLOAD)
        lt = f.live(engine, runtime, clock)
        f.measured_upload(lt.hooks(), session, sid)
        assert order == ["read", "clock"]
        with pytest.raises(IncompleteTimingError, match="timing has no terminal commit"):
            lt.finished(sid, pipeline.AnalysisTiming())
        with pytest.raises(AnalysisNotTerminalError, match="analysis is not terminal"):
            lt.finished(sid + 1, pipeline.AnalysisTiming())


def analysis_rows(session):
    rows = []
    for model in (SourceRecord, ChunkRecord, SegmentRecord, TrackRecord):
        columns = [c for c in model.__table__.columns if c.name not in {"created_at", "updated_at"}]
        rows.append(session.execute(select(*columns).order_by(*model.__table__.primary_key.columns)).all())
    return rows


@pytest.mark.parametrize("failure", ["facts", "select", "missing", "write", "terminal"])
def test_fact_failures_skip_the_record_without_touching_the_analysis(runtime, path, caplog, failure):
    with f.pipeline_db() as (_, baseline, user):
        sid = f.add_queued_source(baseline, user, Platform.UPLOAD)
        f.measured_upload(None, baseline, sid, wall=f.UP_WALL)
        expected = analysis_rows(baseline)
    with f.pipeline_db() as (engine, session, user):
        sid = f.add_queued_source(session, user, Platform.UPLOAD)
        audio = pipeline.DATA_ROOT / str(sid)
        audio.mkdir(parents=True)
        (audio / f.SECRET).touch()
        factory = sessionmaker(engine)
        wall = f.UP_HOOK_WALL
        message = f"Analysis hook skipped finished for source {sid}"
        if failure == "select":
            broken = factory()
            broken.execute = Mock(side_effect=OperationalError("select", {}, RuntimeError(f.SECRET)))
            factory = Mock(side_effect=[factory(), factory(), broken])
        if failure == "terminal":
            wall = (*wall[:-1], -1)
        if failure == "write":
            message = "tracking recorder analysis_finished skipped: OutboxError"
        lt = LiveTracking(
            f.CONFIG, runtime=lambda: runtime, session_factory=factory, clock_ms=f.FakeClock().ms
        )
        with (
            patch("setlister.pipeline.live_tracking.read_analysis_snapshot", return_value=None)
            if failure == "missing"
            else nullcontext(),
            patch(
                "setlister.pipeline.live_tracking.live_analysis_facts",
                side_effect=IncompleteTimingError(f.SECRET),
            )
            if failure == "facts"
            else nullcontext(),
            patch.object(TrackingOutbox, "add_terminal", side_effect=OutboxError(f.SECRET))
            if failure == "write"
            else nullcontext(),
        ):
            f.measured_upload(lt.hooks(), session, sid, wall)
        assert session.get(SourceRecord, sid).status == SourceStatus.DONE
        assert analysis_rows(session) == expected
        assert not audio.exists()
        assert caplog.messages == [message]
        rows = f.outbox_rows(path)
        assert len(rows["runs"]) == 1
        assert [e["kind"] for e in rows["events"]] == ["progress"]


@pytest.mark.parametrize(
    ("target", "error", "status"),
    [
        ("snapshot_artifact_facts", ArtifactPrivacyError(), "privacy_refused"),
        ("build_artifact_bundle", ValidationError.from_exception_data("bundle", []), "invalid_input"),
    ],
)
def test_refused_artifacts_keep_the_terminal_without_a_spool(runtime, path, caplog, target, error, status):
    with patch("setlister.pipeline.backfill_plan." + target, side_effect=error):
        key, plan = f.finished_plan(runtime)
    assert plan.artifact_status == status
    assert not caplog.messages
    assert [e["kind"] for e in f.outbox_rows(path)["events"]] == ["progress", "terminal"]
    with f.reopened(path) as box:
        assert box.artifact_spool(key) is None


@pytest.mark.parametrize("closed", [False, True])
def test_absent_or_closed_runtime_reads_nothing(runtime, path, closed, caplog):
    if closed:
        runtime.close()
    before = f.outbox_bytes(path)
    factory = Mock()
    clock = Mock()
    lt = LiveTracking(
        f.CONFIG, runtime=lambda: runtime if closed else None, session_factory=factory, clock_ms=clock
    )
    lt.finished(1, pipeline.AnalysisTiming())
    factory.assert_not_called()
    clock.assert_not_called()
    assert not caplog.messages
    assert f.outbox_bytes(path) == before
