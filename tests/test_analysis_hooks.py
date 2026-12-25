from unittest.mock import ANY, Mock

import pytest
from analysis_hooks_fixtures import SECRET, InlineExecutor, RecordedHooks, pipeline_db, two_chunk_processor
from sqlalchemy.orm import sessionmaker

from setlister.ingest import pipeline as pipeline_module

pytestmark = pytest.mark.unit


@pytest.fixture(autouse=True)
def isolated_pipeline(monkeypatch, tmp_path):
    monkeypatch.setattr(pipeline_module, "DATA_ROOT", tmp_path)
    monkeypatch.setattr(pipeline_module, "CHUNK_EXECUTOR_FACTORY", InlineExecutor)
    monkeypatch.setattr(pipeline_module, "ANALYSIS_HOOKS", None)
    with pipeline_db() as (engine, _, _):
        monkeypatch.setattr(pipeline_module, "SessionLocal", sessionmaker(bind=engine))
        yield
    assert not pipeline_module._ACTIVITY._active


@pytest.mark.parametrize("kind", ["youtube", "upload"])
def test_no_hooks_keeps_entry_calls_unchanged(monkeypatch, kind):
    process = Mock()
    monkeypatch.setattr(pipeline_module, f"process_{kind}_job", process)
    monkeypatch.setattr(pipeline_module, "AnalysisTimer", Mock(side_effect=AssertionError))
    run = getattr(pipeline_module, f"run_{kind}_job")
    run(1, SECRET, processor=two_chunk_processor)
    process.assert_called_once()
    assert process.call_args.args == (ANY, 1, SECRET)
    assert process.call_args.kwargs == {"processor": two_chunk_processor}


@pytest.mark.parametrize("kind", ["youtube", "upload"])
def test_installed_hooks_give_each_fresh_job_its_own_timer(monkeypatch, kind):
    recorded = RecordedHooks()
    hooks = recorded.hooks()
    monkeypatch.setattr(pipeline_module, "ANALYSIS_HOOKS", hooks)
    process = Mock()
    monkeypatch.setattr(pipeline_module, f"process_{kind}_job", process)
    run = getattr(pipeline_module, f"run_{kind}_job")
    for sid in (1, 2):
        run(sid, SECRET, processor=two_chunk_processor)
    first, second = process.call_args_list
    for sid, call in enumerate((first, second), 1):
        assert call.args == (ANY, sid, SECRET)
        timer = call.kwargs["timer"]
        assert isinstance(timer, pipeline_module.AnalysisTimer)
        assert timer._hooks is hooks
        assert call.kwargs == {"processor": two_chunk_processor, "timer": timer}
    assert first.kwargs["timer"] is not second.kwargs["timer"]
    assert recorded.events == []


def test_fresh_timer_reads_the_hooks_once(monkeypatch):
    assert pipeline_module.fresh_analysis_timer() is None
    hooks = RecordedHooks().hooks()
    monkeypatch.setattr(pipeline_module, "ANALYSIS_HOOKS", hooks)
    timer = pipeline_module.fresh_analysis_timer()
    monkeypatch.setattr(pipeline_module, "ANALYSIS_HOOKS", None)
    assert isinstance(timer, pipeline_module.AnalysisTimer)
    assert timer._hooks is hooks
    plain = pipeline_module.AnalysisTimer()
    assert plain._hooks is None
    assert plain.timing() == pipeline_module.AnalysisTiming()
