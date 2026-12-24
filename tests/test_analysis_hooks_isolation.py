import ast
import json
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch

import pytest
from analysis_hooks_fixtures import (
    MONO,
    SECRET,
    UP_HOOK_WALL,
    InlineExecutor,
    RecordedHooks,
    add_queued_source,
    chunk_plan,
    pipeline_db,
    ticking,
    two_chunk_processor,
    upload_events,
)
from sqlalchemy import event

from setlister.db.models import Platform, SegmentLabel
from setlister.ingest import pipeline
from setlister.segmentation.spans import SegmentSpan

pytestmark = pytest.mark.unit


@pytest.fixture(autouse=True)
def isolated_pipeline(monkeypatch, tmp_path):
    monkeypatch.setattr(pipeline, "DATA_ROOT", tmp_path)
    monkeypatch.setattr(pipeline, "CHUNK_EXECUTOR_FACTORY", InlineExecutor)
    monkeypatch.setattr(pipeline, "ANALYSIS_HOOKS", None)
    monkeypatch.setattr(pipeline, "extract_and_chunk", lambda *args, **kwargs: chunk_plan(tmp_path))
    with patch("setlister.ingest.orchestrator.as_completed", iter):
        yield
    assert not pipeline._ACTIVITY._active


def measured(recorded):
    return pipeline.AnalysisTimer(
        wall_ms=ticking(*UP_HOOK_WALL), monotonic_ns=ticking(*MONO), hooks=recorded.hooks()
    )


def locks_available(timer=None):
    completed = threading.Event()

    def probe():
        if timer is not None:
            timer.timing()
        token = pipeline._ACTIVITY.enter(None)
        pipeline._ACTIVITY.leave(token)
        completed.set()

    thread = threading.Thread(target=probe)
    thread.start()
    thread.join(5)
    return not thread.is_alive() and completed.is_set()


def upload(timer, *, listener=None, count=2):
    with pipeline_db() as (engine, session, user):
        if count == 2:
            add_queued_source(session, user, Platform.UPLOAD)
        sid = add_queued_source(session, user, Platform.UPLOAD)
        if listener:
            event.listen(engine, "before_cursor_execute", listener)
        pipeline.process_upload_job(session, sid, SECRET, processor=two_chunk_processor, timer=timer)
        return sid


def test_pre_merge_read_does_not_hold_the_timer_lock():
    observed = []

    def before_execute(conn, cursor, statement, parameters, context, executemany):
        if not observed and "FROM segments" in statement and "ORDER BY" in statement:
            observed.append(locks_available())

    timer = measured(RecordedHooks())
    upload(timer, listener=before_execute)
    assert observed == [True]
    assert timer.timing().pre_merge == tuple(
        SegmentSpan(start=start, end=end, label=SegmentLabel.SINGING, confidence=confidence, model="panns@1")
        for start, end, confidence in [(0, 5, 0.3), (8, 15, 0.8), (13, 20, 0.8)]
    )


def test_callbacks_run_without_pipeline_locks():
    observed = []
    recorded = RecordedHooks(lambda name: observed.append((name, locks_available(timer))))
    timer = measured(recorded)
    upload(timer)
    assert observed == [("started", True), ("progress", True), ("finished", True)]


def test_concurrent_analyses_get_only_their_own_callbacks(monkeypatch):
    barrier = threading.Barrier(2, timeout=5)

    def extract(audio, directory, **kwargs):
        barrier.wait()
        return chunk_plan(directory)[: int(directory.parent.name)]

    monkeypatch.setattr(pipeline, "extract_and_chunk", extract)
    recordings = [RecordedHooks(), RecordedHooks()]
    with ThreadPoolExecutor(max_workers=2) as pool:
        futures = [
            pool.submit(upload, measured(recorded), count=count)
            for count, recorded in enumerate(recordings, 1)
        ]
        for count, (future, recorded) in enumerate(zip(futures, recordings, strict=True), 1):
            assert future.result() == count
            assert recorded.events == upload_events(count, count)
            (timing,) = recorded.timings
            assert len(timing.chunk_wall_seconds) == count


def test_callbacks_carry_no_private_values():
    recorded = RecordedHooks()
    sid = upload(measured(recorded))
    assert recorded.events == upload_events(sid)
    for _, source_id, first, second in recorded.events:
        assert type(source_id) is int
        assert all(type(value) is int for value in (first, second) if value is not None)
    (timing,) = recorded.timings
    assert isinstance(timing, pipeline.AnalysisTiming)
    assert SECRET not in json.dumps([recorded.events, timing.model_dump(mode="json")])


def test_hooks_are_registered_only_by_live_tracking_and_imports_stay_inside_ingest():
    root = Path(__file__).resolve().parents[1]
    ingest = root / "src/setlister/ingest"
    definitions = []
    calls = []
    forbidden = {"setlister.pipeline", "setlister.tracking", "setlister.api", "resource", "inspect"}
    for folder in (root / "src", root / "scripts"):
        for path in folder.rglob("*.py"):
            tree = ast.parse(path.read_text(encoding="utf-8-sig"))
            for node in ast.walk(tree):
                if isinstance(node, (ast.Name, ast.Attribute)) and isinstance(node.ctx, ast.Store):
                    name = node.id if isinstance(node, ast.Name) else node.attr
                    if name == "ANALYSIS_HOOKS":
                        definitions.append((path, node.lineno))
                if (
                    isinstance(node, ast.Call)
                    and any(k.arg == "timer" for k in node.keywords)
                    and ast.unparse(node.func).split(".")[-1] == "finalize_source"
                ):
                    calls.append((path, node))
                if isinstance(node, (ast.Import, ast.ImportFrom)) and path in (
                    ingest / "pipeline.py",
                    ingest / "monitor.py",
                ):
                    prefix = f"{node.module}." if isinstance(node, ast.ImportFrom) else ""
                    for alias in node.names:
                        module = prefix + alias.name
                        assert not any(module == item or module.startswith(item + ".") for item in forbidden)

    (definition, line), (installer, install_line) = sorted(definitions)
    assert installer == root / "src/setlister/pipeline/live_tracking.py"
    tree = ast.parse(installer.read_text(encoding="utf-8"))
    (function,) = [
        n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "install_live_tracking"
    ]
    assert any(isinstance(stmt, ast.Assign) and stmt.lineno == install_line for stmt in function.body)
    assert definition == ingest / "pipeline.py"
    assert (
        definition.read_text(encoding="utf-8").splitlines()[line - 1]
        == "ANALYSIS_HOOKS: AnalysisHooks | None = None"
    )
    ((path, call),) = calls
    assert path == ingest / "pipeline.py"
    tree = ast.parse(path.read_text(encoding="utf-8"))
    function = next(
        n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "_extract_chunks_and_finish"
    )
    assert function.lineno < call.lineno <= function.end_lineno
