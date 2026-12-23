from __future__ import annotations

import sqlite3
from contextlib import closing
from pathlib import Path

import httpx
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
from tracking_upload_fixtures import EXPERIMENT as EXPERIMENT
from tracking_upload_fixtures import ArtifactMlflow as ArtifactMlflow
from tracking_upload_fixtures import FakeClock as FakeClock

from setlister.ingest import pipeline
from setlister.pipeline.live_tracking import LiveTracking
from setlister.tracking.config import TrackingConfig
from setlister.tracking.lifecycle import TrackingRuntime, open_tracking_runtime

LIVE_TRACKING_IMPORTS = {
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
LIVE_TRACKING_IMPORTERS: set[str] = set()
HOOK_ASSIGNMENTS = {("src/setlister/ingest/pipeline.py", "ANALYSIS_HOOKS: AnalysisHooks | None = None")}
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
