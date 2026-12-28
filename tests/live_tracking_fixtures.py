from __future__ import annotations

import sqlite3
from contextlib import closing, contextmanager
from pathlib import Path
from unittest.mock import patch

import httpx
import pytest
from analysis_hooks_fixtures import (
    MONO as MONO,
)
from analysis_hooks_fixtures import (
    SECRET as SECRET,
)
from analysis_hooks_fixtures import (
    T0 as T0,
)
from analysis_hooks_fixtures import (
    UP_HOOK_WALL as UP_HOOK_WALL,
)
from analysis_hooks_fixtures import UP_WALL as UP_WALL
from analysis_hooks_fixtures import (
    YT_HOOK_WALL as YT_HOOK_WALL,
)
from analysis_hooks_fixtures import (
    InlineExecutor as InlineExecutor,
)
from analysis_hooks_fixtures import (
    RecordedHooks as RecordedHooks,
)
from analysis_hooks_fixtures import (
    add_queued_source as add_queued_source,
)
from analysis_hooks_fixtures import (
    capture_sql as capture_sql,
)
from analysis_hooks_fixtures import (
    chunk_plan as chunk_plan,
)
from analysis_hooks_fixtures import (
    failing_second_processor as failing_second_processor,
)
from analysis_hooks_fixtures import (
    pipeline_db as pipeline_db,
)
from analysis_hooks_fixtures import (
    ticking as ticking,
)
from analysis_hooks_fixtures import (
    two_chunk_processor as two_chunk_processor,
)
from sqlalchemy.orm import sessionmaker
from tracking_upload_fixtures import EXPERIMENT as EXPERIMENT
from tracking_upload_fixtures import ArtifactMlflow as ArtifactMlflow
from tracking_upload_fixtures import FakeClock as FakeClock

from setlister.db.models import Platform, SourceRecord, SourceStatus
from setlister.ingest import pipeline
from setlister.pipeline.analysis_snapshot import read_analysis_snapshot
from setlister.pipeline.backfill_plan import assemble_run
from setlister.pipeline.live_facts import live_analysis_facts
from setlister.pipeline.live_tracking import LiveTracking
from setlister.tracking.config import TrackingConfig
from setlister.tracking.keys import analysis_key
from setlister.tracking.lifecycle import TrackingRuntime, open_tracking_runtime
from setlister.tracking.outbox import TrackingOutbox, make_outbox_engine

LIVE_TRACKING_IMPORTS = {
    "dataclasses.replace",
    "setlister.recognition.bundle.bundle_catalog_sha256",
    "setlister.recognition.service.BUNDLE_ENV",
    "collections.abc.Mapping",
    "setlister.ingest.pipeline",
    "setlister.tracking.config.TrackingConfigError",
    "setlister.tracking.config.load_tracking_config",
    "setlister.ingest.pipeline.AnalysisHooks",
    "setlister.ingest.pipeline.AnalysisTiming",
    "setlister.pipeline.analysis_snapshot.read_analysis_snapshot",
    "setlister.pipeline.live_facts.IncompleteTimingError",
    "setlister.pipeline.live_facts.live_analysis_facts",
    "setlister.pipeline.backfill_plan.assemble_run",
    "setlister.tracking.keys.analysis_key",
    "__future__.annotations",
    "collections.abc.Callable",
    "datetime.UTC",
    "datetime.datetime",
    "datetime.timedelta",
    "sqlalchemy.select",
    "sqlalchemy.orm.Session",
    "setlister.db.database.SessionLocal",
    "setlister.db.models.SourceRecord",
    "setlister.pipeline.analysis_snapshot.epoch_ms",
    "setlister.tracking.config.TrackingConfig",
    "setlister.tracking.lifecycle.TrackingRuntime",
    "setlister.tracking.lifecycle.wall_clock_ms",
    "setlister.tracking.outbox.RunKind",
    "setlister.tracking.payload.RunContext",
    "setlister.tracking.payload.build_opening_tags",
    "setlister.tracking.recorder.OutboxRecorder",
}
LIVE_TRACKING_IMPORTERS = {"scripts/live_tracking.py"}
HOOK_ASSIGNMENTS = {
    (
        "src/setlister/pipeline/live_tracking.py",
        "ingest_pipeline.ANALYSIS_HOOKS = LiveTracking(config, runtime=runtime).hooks()",
    ),
    ("src/setlister/ingest/pipeline.py", "ANALYSIS_HOOKS: AnalysisHooks | None = None"),
}
CONFIG = TrackingConfig("http://mlflow:5000", EXPERIMENT, b"s" * 32, 5.0, "0123abc")


def open_runtime(tmp_path: Path, fake: ArtifactMlflow) -> TrackingRuntime:
    (tmp_path / "tracking").mkdir(exist_ok=True)
    runtime = open_tracking_runtime(
        {
            "SETLISTER_TRACKING_URI": CONFIG.uri,
            "SETLISTER_TRACKING_SALT": "s" * 32,
            "SETLISTER_GIT_SHA": "0123abc",
            "SETLISTER_TRACKING_OUTBOX_PATH": str(tmp_path / "tracking" / "outbox.db"),
        },
        data_root=tmp_path / "sources",
        transport=httpx.MockTransport(fake),
        clock_ms=FakeClock().ms,
        join_seconds=0.2,
    )
    assert runtime is not None
    return runtime


def live_hooks_without_finished(lt: LiveTracking, recorded: RecordedHooks) -> pipeline.AnalysisHooks:
    return pipeline.AnalysisHooks(
        started=lt.started, progress=lt.progress, finished=recorded.hooks().finished
    )


def outbox_rows(path: Path) -> dict[str, list[sqlite3.Row]]:
    with closing(sqlite3.connect(f"{path.as_uri()}?mode=ro", uri=True)) as db:
        db.row_factory = sqlite3.Row
        return {
            "runs": db.execute("SELECT * FROM tracking_outbox_runs").fetchall(),
            "events": db.execute("SELECT * FROM tracking_outbox_events ORDER BY seq").fetchall(),
        }


def outbox_bytes(path: Path) -> bytes:
    wal = path.with_name(path.name + "-wal")
    return path.read_bytes() + (wal.read_bytes() if wal.exists() else b"")


def measured_upload(lt_hooks, session, sid, wall=UP_HOOK_WALL, processor=two_chunk_processor):
    timer = pipeline.AnalysisTimer(wall_ms=ticking(*wall), monotonic_ns=ticking(*MONO), hooks=lt_hooks)
    pipeline.process_upload_job(session, sid, SECRET, processor=processor, timer=timer)
    return timer


@contextmanager
def isolated_pipeline(monkeypatch, tmp_path):
    monkeypatch.setattr(pipeline, "DATA_ROOT", tmp_path / "sources")
    monkeypatch.setattr(pipeline, "CHUNK_EXECUTOR_FACTORY", InlineExecutor)
    monkeypatch.setattr(pipeline, "ANALYSIS_HOOKS", None)
    with (
        patch.object(pipeline, "extract_and_chunk", return_value=chunk_plan(tmp_path)),
        patch.object(pipeline, "download_youtube_audio", return_value=tmp_path / SECRET),
    ):
        yield
    assert not pipeline._ACTIVITY._active


@contextmanager
def runtime_at(tmp_path):
    fake = ArtifactMlflow()
    runtime = open_runtime(tmp_path, fake)
    try:
        yield runtime
    finally:
        runtime.close()
    assert not fake.requests


@contextmanager
def reopened(path):
    engine = make_outbox_engine(path)
    try:
        yield TrackingOutbox(engine)
    finally:
        engine.dispose()


def live(engine, runtime, clock=None):
    return LiveTracking(
        CONFIG,
        runtime=lambda: runtime,
        session_factory=sessionmaker(engine),
        clock_ms=clock or FakeClock().ms,
    )


def finished_plan(runtime, case="done", wall=UP_HOOK_WALL, barrier=None):
    youtube = case == "download"
    failed = youtube or case == "extract"
    with pipeline_db() as (engine, session, user):
        if barrier is not None and case == "partial":
            add_queued_source(session, user, Platform.UPLOAD)
        sid = add_queued_source(session, user, Platform.YOUTUBE if youtube else Platform.UPLOAD)
        hooks = live(engine, runtime).hooks()
        if barrier is not None:
            barrier.wait()
        if failed:
            wall = (T0 + 60000, T0 + 65000) if youtube else (T0 + 30000, T0 + 31000)
            timer = pipeline.AnalysisTimer(wall_ms=ticking(*wall), monotonic_ns=ticking(*MONO), hooks=hooks)
            process = pipeline.process_youtube_job if youtube else pipeline.process_upload_job
            target = "download_youtube_audio" if youtube else "extract_and_chunk"
            error = RuntimeError(SECRET)
            with patch.object(pipeline, target, side_effect=error), pytest.raises(RuntimeError) as caught:
                process(session, sid, SECRET, processor=two_chunk_processor, timer=timer)
            assert caught.value is error
            assert session.get(SourceRecord, sid).status == SourceStatus.FAILED
        else:
            processor = failing_second_processor if case == "partial" else two_chunk_processor
            timer = measured_upload(hooks, session, sid, wall, processor)
            assert session.get(SourceRecord, sid).status.value == case
        timing = timer.timing()
        with sessionmaker(engine)() as fresh:
            snapshot = read_analysis_snapshot(fresh, sid)
        assert snapshot is not None
        start = wall[-1] if isinstance(wall[0], Exception) else wall[0]
        facts = live_analysis_facts(
            snapshot, timing, git_sha=CONFIG.git_sha, registered_ms=start, as_of_ms=FakeClock().ms()
        )
        key = analysis_key(CONFIG.salt, sid, snapshot.created_at)
        return key, assemble_run(snapshot, facts, analysis_key=key, start_time_ms=start)
