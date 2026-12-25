from __future__ import annotations

import threading
from collections.abc import Callable
from unittest.mock import Mock

from analysis_snapshot_fixtures import capture_sql as capture_sql
from analysis_timing_fixtures import MONO as MONO
from analysis_timing_fixtures import SECRET as SECRET
from analysis_timing_fixtures import T0 as T0
from analysis_timing_fixtures import UP_WALL as UP_WALL
from analysis_timing_fixtures import YT_WALL as YT_WALL
from analysis_timing_fixtures import InlineExecutor as InlineExecutor
from analysis_timing_fixtures import add_queued_source as add_queued_source
from analysis_timing_fixtures import chunk_plan as chunk_plan
from analysis_timing_fixtures import failing_second_processor as failing_second_processor
from analysis_timing_fixtures import pipeline_db as pipeline_db
from analysis_timing_fixtures import ticking as ticking
from analysis_timing_fixtures import two_chunk_processor as two_chunk_processor
from sqlalchemy import select

from setlister.db.models import ChunkRecord, Platform, SegmentRecord, SourceRecord, SourceStatus, TrackRecord
from setlister.ingest import monitor, pipeline

UP_HOOK_WALL = (T0 + 30000, T0 + 60000, T0 + 70000, T0 + 80000, T0 + 90000)
YT_HOOK_WALL = (T0 + 60000, T0 + 120000, T0 + 150000, T0 + 200000, T0 + 240000, T0 + 270000)


class RecordedHooks:
    def __init__(self, on_event: Callable[[str], None] | None = None) -> None:
        self.events: list[tuple[str, int, int | None, int | None]] = []
        self.timings: list[pipeline.AnalysisTiming] = []
        self._lock = threading.Lock()
        self._on_event = on_event

    def _record(
        self, event: tuple[str, int, int | None, int | None], timing: pipeline.AnalysisTiming | None = None
    ) -> None:
        with self._lock:
            self.events.append(event)
            if timing is not None:
                self.timings.append(timing)
        if self._on_event is not None:
            self._on_event(event[0])

    def hooks(self) -> pipeline.AnalysisHooks:
        return pipeline.AnalysisHooks(
            started=lambda sid, ms: self._record(("started", sid, ms, None)),
            progress=lambda sid, done, ms: self._record(("progress", sid, done, ms)),
            finished=lambda sid, timing: self._record(("finished", sid, None, None), timing),
        )


def rows_after_upload(timer):
    with pipeline_db() as (engine, session, user):
        sid = add_queued_source(session, user, Platform.UPLOAD)
        sql = capture_sql(engine)
        pipeline.process_upload_job(session, sid, SECRET, processor=two_chunk_processor, timer=timer)
        statements = tuple(sql)
        assert session.get(SourceRecord, sid).status == SourceStatus.DONE
        rows = []
        for model in (SourceRecord, ChunkRecord, SegmentRecord, TrackRecord):
            columns = [c for c in model.__table__.columns if c.name not in {"created_at", "updated_at"}]
            rows.append(
                session.execute(select(*columns).order_by(*model.__table__.primary_key.columns)).all()
            )
        return statements, rows


def upload_events(sid, done=2):
    return [
        ("started", sid, UP_HOOK_WALL[0], None),
        ("progress", sid, done, UP_HOOK_WALL[2]),
        ("finished", sid, None, None),
    ]


def run_recording(sid: int) -> None:
    process = Mock()
    process.poll.return_value = 0
    monitor.run_monitor(
        sid,
        SECRET,
        processor=two_chunk_processor,
        popen=Mock(return_value=process),
        clock=lambda: 0.0,
        sleep=Mock(side_effect=AssertionError),
    )
