import ast
from functools import partial
from pathlib import Path
from unittest.mock import Mock

import httpx
import live_tracking_fixtures as f
import pytest
import uvicorn
from fastapi.testclient import TestClient

from setlister.api import main
from setlister.db.database import SessionLocal
from setlister.db.models import Platform
from setlister.ingest import pipeline
from setlister.pipeline.live_tracking import LiveTracking, install_live_tracking
from setlister.tracking.lifecycle import open_tracking_runtime

pytestmark = pytest.mark.integration

ENV = {"SETLISTER_TRACKING_URI": f.CONFIG.uri, "SETLISTER_TRACKING_SALT": "s" * 32}


@pytest.fixture(autouse=True)
def isolated(monkeypatch, tmp_path):
    with f.isolated_pipeline(monkeypatch, tmp_path):
        yield


def test_install_needs_a_valid_tracking_configuration():
    for env in ({}, dict(ENV, SETLISTER_TRACKING_SALT="short")):
        assert install_live_tracking(env, runtime=lambda: None) is False
        assert pipeline.ANALYSIS_HOOKS is None
    assert install_live_tracking(ENV, runtime=lambda: None) is True
    hooks = pipeline.ANALYSIS_HOOKS
    assert isinstance(hooks, pipeline.AnalysisHooks)
    owner = hooks.started.__self__
    assert isinstance(owner, LiveTracking)
    assert hooks == owner.hooks()


def test_install_refuses_a_second_installation():
    assert install_live_tracking(ENV, runtime=lambda: None)
    hooks = pipeline.ANALYSIS_HOOKS
    with pytest.raises(RuntimeError, match="^analysis hooks are already installed$"):
        install_live_tracking({}, runtime=lambda: None)
    assert pipeline.ANALYSIS_HOOKS is hooks


@pytest.fixture
def app_db(monkeypatch):
    with f.pipeline_db() as (engine, session, user):
        monkeypatch.setitem(SessionLocal.kw, "bind", engine)
        monkeypatch.setattr(main, "engine", engine)
        monkeypatch.setattr(main, "recover_on_startup", lambda: None)
        monkeypatch.setattr(main, "recover_monitors_on_startup", lambda: None)
        yield session, user


@pytest.mark.parametrize("installed", [False, True])
def test_lifespan_uploads_artifacts_only_with_the_hooks(monkeypatch, app_db, installed):
    capture = Mock(return_value=None)
    monkeypatch.setattr(main, "open_tracking_runtime", capture)
    if installed:
        assert install_live_tracking(ENV, runtime=lambda: None)
    with TestClient(main.app):
        capture.assert_called_once()
        assert capture.call_args.kwargs["artifact_uploads"] is installed


def test_activated_app_uploads_a_fresh_analysis_end_to_end(monkeypatch, tmp_path, app_db):
    session, user = app_db
    path = tmp_path / "outbox.db"
    env = dict(ENV, SETLISTER_TRACKING_OUTBOX_PATH=str(path))
    for key, value in env.items():
        monkeypatch.setenv(key, value)
    fake = f.ArtifactMlflow()
    clock = f.FakeClock()
    monkeypatch.setattr(
        main,
        "open_tracking_runtime",
        partial(
            open_tracking_runtime,
            transport=httpx.MockTransport(fake.handler),
            clock_ms=clock.ms,
            interval_seconds=0.01,
        ),
    )
    monkeypatch.setattr(
        pipeline,
        "AnalysisTimer",
        partial(pipeline.AnalysisTimer, wall_ms=f.ticking(*f.UP_HOOK_WALL), monotonic_ns=f.ticking(*f.MONO)),
    )
    monkeypatch.setitem(LiveTracking.__init__.__kwdefaults__, "clock_ms", clock.ms)
    assert install_live_tracking(env, runtime=lambda: main.app.state.tracking)
    with TestClient(main.app):
        sid = f.add_queued_source(session, user, Platform.UPLOAD)
        pipeline.run_upload_job(sid, f.SECRET, processor=f.two_chunk_processor)
        assert fake.completed.wait(5)
    (row,) = f.outbox_rows(path)["runs"]
    assert row["state"] == "finalized"
    puts = [label for label in fake.labels if label.startswith("PUT ")]
    assert len(fake.store) == len(puts) == 11
    assert puts[-1] == "PUT manifest.json"


@pytest.fixture
def launcher(monkeypatch):
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[1] / "scripts"))
    import live_tracking

    monkeypatch.delenv("SETLISTER_TRACKING_URI", raising=False)
    return live_tracking


def test_launcher_refuses_to_start_untracked(launcher, monkeypatch, capsys):
    run = Mock()
    monkeypatch.setattr(uvicorn, "run", run)
    with pytest.raises(SystemExit) as exc:
        launcher.main([])
    assert exc.value.code == 2
    assert "live tracking needs a valid SETLISTER_TRACKING_URI configuration" in capsys.readouterr().err
    run.assert_not_called()
    assert pipeline.ANALYSIS_HOOKS is None


def test_launcher_installs_before_serving(launcher, monkeypatch):
    for key, value in ENV.items():
        monkeypatch.setenv(key, value)

    def serve(app, **kwargs):
        assert isinstance(pipeline.ANALYSIS_HOOKS, pipeline.AnalysisHooks)

    run = Mock(side_effect=serve)
    monkeypatch.setattr(uvicorn, "run", run)
    launcher.main([])
    run.assert_called_once_with(main.app, host="127.0.0.1", port=8000, workers=1)


def test_registration_and_upload_switch_live_in_one_place():
    tree = ast.parse(Path(main.__file__).read_text(encoding="utf-8"))
    assert [
        ast.unparse(k.value)
        for call in ast.walk(tree)
        if isinstance(call, ast.Call) and ast.unparse(call.func) == "open_tracking_runtime"
        for k in call.keywords
        if k.arg == "artifact_uploads"
    ] == ["pipeline.ANALYSIS_HOOKS is not None"]
