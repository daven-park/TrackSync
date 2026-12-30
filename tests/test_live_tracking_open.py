import ast
import json
from pathlib import Path
from unittest.mock import patch

import live_tracking_fixtures as f
import pytest
from sqlalchemy.exc import NoResultFound
from sqlalchemy.orm import sessionmaker

from setlister.db.models import Platform, SourceRecord, SourceStatus
from setlister.ingest import pipeline
from setlister.pipeline.analysis_snapshot import epoch_ms
from setlister.pipeline.live_tracking import LiveTracking, _at, install_live_tracking
from setlister.tracking.keys import analysis_key
from setlister.tracking.outbox import OutboxError, RunKind, TrackingOutbox
from setlister.tracking.payload import RunContext, build_opening_tags
from setlister.tracking.recorder import _milliseconds

pytestmark = pytest.mark.unit


@pytest.fixture(autouse=True)
def isolated_pipeline(monkeypatch, tmp_path):
    monkeypatch.setattr(pipeline, "DATA_ROOT", tmp_path / "sources")
    monkeypatch.setattr(pipeline, "CHUNK_EXECUTOR_FACTORY", f.InlineExecutor)
    monkeypatch.setattr(pipeline, "ANALYSIS_HOOKS", None)
    with (
        patch.object(pipeline, "extract_and_chunk", return_value=f.chunk_plan(tmp_path)),
        patch.object(pipeline, "download_youtube_audio", return_value=tmp_path / f.SECRET),
    ):
        yield
    assert not pipeline._ACTIVITY._active


@pytest.fixture
def runtime(tmp_path):
    fake = f.ArtifactMlflow()
    tracking = f.open_runtime(tmp_path, fake)
    try:
        yield tracking
    finally:
        tracking.close()
    assert not fake.requests


@pytest.fixture
def path(tmp_path):
    return tmp_path / "tracking" / "outbox.db"


def live(engine, runtime):
    return LiveTracking(
        f.CONFIG, runtime=lambda: runtime, session_factory=sessionmaker(engine), clock_ms=f.FakeClock().ms
    )


@pytest.mark.parametrize(
    ("bundle", "expected"),
    [
        (None, None),
        ("", None),
        ("/opt/tracksync/recognition/unknown", None),
        (
            "/opt/tracksync/recognition/clews-127",
            "682fbb7476f9e79a09d611fff21f5880d230df56a3c7bed5cd219c59c7ff4ab2",
        ),
        (
            "/opt/tracksync/recognition/clews-069",
            "6d0174a11e89b4f24172f78caefda60e08884618653816404c695d55d8f8fbfc",
        ),
    ],
)
def test_install_fills_the_catalog_sha256_from_the_bundle(bundle: str | None, expected: str | None) -> None:
    environ = {
        "SETLISTER_TRACKING_URI": f.CONFIG.uri,
        "SETLISTER_TRACKING_SALT": "s" * 32,
    }
    if bundle is not None:
        environ["SETLISTER_RECOGNITION_BUNDLE"] = bundle
    assert install_live_tracking(environ, runtime=lambda: None)
    hooks = pipeline.ANALYSIS_HOOKS
    assert hooks is not None
    tracking = getattr(hooks.finished, "__self__", None)
    assert isinstance(tracking, LiveTracking)
    assert tracking._config.catalog_sha256 == expected


def run_job(runtime, path, platform=Platform.UPLOAD, processor=f.two_chunk_processor):
    with f.pipeline_db() as (engine, session, user):
        sid = f.add_queued_source(session, user, platform)
        created = session.get(SourceRecord, sid).created_at
        hooks = f.live_hooks_without_finished(live(engine, runtime), f.RecordedHooks())
        if platform == Platform.YOUTUBE:
            timer = pipeline.AnalysisTimer(
                wall_ms=f.ticking(*f.YT_HOOK_WALL), monotonic_ns=f.ticking(*f.MONO), hooks=hooks
            )
            pipeline.process_youtube_job(session, sid, f.SECRET, processor=processor, timer=timer)
        else:
            f.measured_upload(hooks, session, sid, processor=processor)
        rows = f.outbox_rows(path)
        key = analysis_key(f.CONFIG.salt, sid, created)
        (run,) = rows["runs"]
        assert (run["analysis_key"], run["run_kind"], run["run_name"]) == (key, "live", f"analysis-{key[:8]}")
        started = f.T0 + (60000 if platform == Platform.YOUTUBE else 30000)
        assert run["start_time_ms"] == started
        tags = json.loads(run["opening_tags"])
        assert len(tags) == 7
        assert tags == build_opening_tags(
            RunContext(
                run_kind=RunKind.LIVE,
                platform=platform.value,
                git_sha="0123abc",
                created_ms=epoch_ms(created),
                registered_ms=started,
            )
        )
        (progress,) = [event for event in rows["events"] if event["kind"] == "progress"]
        assert progress["analysis_key"] == key
        return json.loads(progress["body"])


def test_started_registers_the_opening_with_the_first_stage_time(runtime, path):
    assert run_job(runtime, path) == {"chunks_done": 2}


@pytest.mark.parametrize(
    ("processor", "count"), [(f.two_chunk_processor, 2), (f.failing_second_processor, 1)]
)
def test_progress_records_the_done_chunks_once(runtime, path, processor, count):
    assert run_job(runtime, path, processor=processor) == {"chunks_done": count}


def test_youtube_opening_uses_the_download_time(runtime, path):
    assert run_job(runtime, path, Platform.YOUTUBE) == {"chunks_done": 2}


def upload_sql(runtime=None, *, baseline=False, missing=False):
    with f.pipeline_db() as (engine, session, user):
        sid = f.add_queued_source(session, user, Platform.UPLOAD)
        audio = pipeline.DATA_ROOT / str(sid)
        audio.mkdir(parents=True)
        (audio / f.SECRET).touch()
        lt = live(engine, runtime)
        hooks = f.live_hooks_without_finished(lt, f.RecordedHooks())
        if missing:
            with pytest.raises(NoResultFound):
                lt.started(sid + 1, f.T0)
            hooks = pipeline.AnalysisHooks(
                started=lambda source, ms: lt.started(source + 1, ms),
                progress=lt.progress,
                finished=hooks.finished,
            )
        sql = f.capture_sql(engine)
        if baseline:
            timer = pipeline.AnalysisTimer(
                wall_ms=f.ticking(*f.UP_HOOK_WALL), monotonic_ns=f.ticking(*f.MONO)
            )
            pipeline.process_upload_job(session, sid, f.SECRET, processor=f.two_chunk_processor, timer=timer)
        else:
            f.measured_upload(hooks, session, sid)
        assert not audio.exists()
        assert session.get(SourceRecord, sid).status == SourceStatus.DONE
        return sql


@pytest.mark.parametrize("closed", [False, True])
def test_absent_or_closed_runtime_touches_nothing(tmp_path, path, closed, caplog):
    runtime = None
    if closed:
        runtime = f.open_runtime(tmp_path, f.ArtifactMlflow())
        runtime.close()
        before = f.outbox_bytes(path)
    assert upload_sql(runtime) == upload_sql(baseline=True)
    assert not caplog.messages
    if closed:
        assert f.outbox_bytes(path) == before
    else:
        assert not path.exists()


@pytest.mark.parametrize("missing", [True, False])
def test_read_and_write_failures_leave_the_analysis_unchanged(runtime, missing, caplog):
    baseline = upload_sql(baseline=True)
    if missing:
        sql = upload_sql(runtime, missing=True)
        assert caplog.messages == ["Analysis hook skipped started for source 1"]
    else:
        with (
            patch.object(TrackingOutbox, "register", side_effect=OutboxError),
            patch.object(TrackingOutbox, "add_progress", side_effect=OutboxError),
        ):
            sql = upload_sql(runtime)
        assert caplog.messages == [
            "tracking recorder analysis_started skipped: OutboxError",
            "tracking recorder analysis_progress skipped: OutboxError",
        ]
    assert len(sql) == len(baseline) + 2
    assert [
        stmt
        for stmt in sql
        if not stmt.startswith(("SELECT sources.created_at,", "SELECT sources.created_at \n"))
    ] == baseline


@pytest.mark.parametrize("ms", [0, f.T0, 2**41])
def test_millisecond_round_trip_is_exact(ms):
    assert _milliseconds(_at(ms)) == ms


def test_opening_carries_no_private_values(runtime, path, tmp_path, caplog):
    run_job(runtime, path)
    for private in (f.SECRET, str(tmp_path)):
        assert private.encode() not in f.outbox_bytes(path)
        assert private not in caplog.text


def test_module_is_unregistered_and_imports_stay_in_bounds():
    imports = set()
    importers = set()
    assignments = set()
    for root in (Path("src"), Path("scripts")):
        for file in root.rglob("*.py"):
            source = file.read_text(encoding="utf-8")
            name = file.as_posix()
            for node in ast.walk(ast.parse(source)):
                if isinstance(node, (ast.Import, ast.ImportFrom)):
                    prefix = (node.module or "") + "." if isinstance(node, ast.ImportFrom) else ""
                    names = {prefix + alias.name for alias in node.names}
                    if name == "src/setlister/pipeline/live_tracking.py":
                        imports.update(names)
                    if any("live_tracking" in item.split(".") for item in names):
                        importers.add(name)
                        assert not name.startswith(
                            tuple(
                                f"src/setlister/{pkg}/"
                                for pkg in ("api", "ingest", "db", "tracking", "segmentation", "recognition")
                            )
                        )
                if (
                    isinstance(node, (ast.Name, ast.Attribute))
                    and isinstance(node.ctx, ast.Store)
                    and (node.id if isinstance(node, ast.Name) else node.attr) == "ANALYSIS_HOOKS"
                ):
                    assignments.add((name, source.splitlines()[node.lineno - 1].strip()))
    assert imports == f.LIVE_TRACKING_IMPORTS
    assert importers == f.LIVE_TRACKING_IMPORTERS
    assert assignments == f.HOOK_ASSIGNMENTS
