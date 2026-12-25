from concurrent.futures import Future, ThreadPoolExecutor
from pathlib import Path
from threading import Barrier, Event
from unittest.mock import call, patch

import pytest
from analysis_timing_fixtures import (
    MONO,
    SECRET,
    T0,
    UP_WALL,
    InlineExecutor,
    add_queued_source,
    chunk_plan,
    failing_second_processor,
    pipeline_db,
    ticking,
    two_chunk_processor,
)

from setlister.db.models import Platform, SourceRecord, SourceStatus
from setlister.ingest import ffmpeg
from setlister.ingest import pipeline as pipeline_module
from setlister.ingest.pipeline import AnalysisTimer, process_upload_job

pytestmark = pytest.mark.unit


@pytest.fixture(autouse=True)
def isolated_pipeline(monkeypatch, tmp_path):
    monkeypatch.setattr(pipeline_module, "DATA_ROOT", tmp_path)
    monkeypatch.setattr(pipeline_module, "CHUNK_EXECUTOR_FACTORY", InlineExecutor)
    with patch.object(pipeline_module, "extract_and_chunk", return_value=chunk_plan(tmp_path)) as extract:
        yield extract


def upload(timer, processor=two_chunk_processor, path=SECRET):
    with pipeline_db() as (_, session, user):
        sid = add_queued_source(session, user, Platform.UPLOAD)
        process_upload_job(session, sid, path, processor=processor, timer=timer)
        return session.get(SourceRecord, sid).status


def measured_timer():
    return AnalysisTimer(wall_ms=ticking(*UP_WALL), monotonic_ns=ticking(*MONO))


def test_chunk_wall_is_submit_to_result_in_submission_order():
    timer = measured_timer()
    assert upload(timer) == SourceStatus.DONE
    assert timer.timing().chunk_wall_seconds == pytest.approx((12.5, 30.0), abs=1e-9, rel=0)

    timer = measured_timer()
    release = Event()
    completed = Event()
    with timer._executor_factory(ThreadPoolExecutor)() as executor:
        assert timer.timing().chunk_wall_seconds == ()
        first = executor.submit(release.wait, 5)
        try:
            second = executor.submit(int, "2")
            second.add_done_callback(lambda _: completed.set())
            assert completed.wait(5)
            assert second.result() == 2
            assert timer.timing().chunk_wall_seconds is None
        finally:
            release.set()
        assert first.result()
    assert timer.timing().chunk_wall_seconds == pytest.approx((50.0, 7.5), abs=1e-9, rel=0)


def test_failed_chunk_still_has_a_wall_time():
    timer = measured_timer()
    assert upload(timer, failing_second_processor) == SourceStatus.PARTIAL
    assert timer.timing().chunk_wall_seconds == pytest.approx((12.5, 30.0), abs=1e-9, rel=0)


@pytest.mark.parametrize("index", [2, 3])
def test_missing_chunk_result_clears_all_walls(index, caplog):
    values = list(MONO)
    values[index] = RuntimeError(SECRET)
    timer = AnalysisTimer(wall_ms=ticking(*UP_WALL), monotonic_ns=ticking(*values))
    assert upload(timer) == SourceStatus.DONE
    assert timer.timing().chunk_wall_seconds is None
    assert caplog.messages == ["Analysis timing skipped chunk_wall for source 1"]
    assert SECRET not in caplog.text


def test_chunk_settings_are_the_values_passed(isolated_pipeline, tmp_path):
    extract = isolated_pipeline
    audio_path = Path(SECRET)
    chunks_dir = tmp_path / "1" / "chunks"
    assert upload(None) == SourceStatus.DONE
    assert extract.call_args == call(audio_path, chunks_dir)
    assert extract.call_args.kwargs == {}

    timer = measured_timer()
    assert upload(timer) == SourceStatus.DONE
    assert extract.call_args == call(audio_path, chunks_dir, chunk_seconds=600, overlap_seconds=15)
    settings = (pipeline_module.CHUNK_SECONDS, pipeline_module.CHUNK_OVERLAP_SECONDS)
    assert settings == ffmpeg.extract_and_chunk.__defaults__ == (600, 15)
    assert timer.timing().chunk_seconds == 600.0
    assert timer.timing().chunk_overlap_seconds == 15.0

    timer = AnalysisTimer(wall_ms=ticking(T0 + 30000, T0 + 31000))
    extract.side_effect = RuntimeError
    with pytest.raises(RuntimeError):
        upload(timer)
    assert timer.timing().chunk_seconds is None
    assert timer.timing().chunk_overlap_seconds is None
    assert timer.timing().chunk_wall_seconds is None


def test_workers_only_for_the_production_factory(monkeypatch):
    timer = measured_timer()
    assert upload(timer) == SourceStatus.DONE
    assert timer.timing().chunk_workers is None
    monkeypatch.setattr(pipeline_module, "_PRODUCTION_CHUNK_EXECUTOR_FACTORY", InlineExecutor)
    timer = measured_timer()
    assert upload(timer) == SourceStatus.DONE
    assert timer.timing().chunk_workers == 2


def test_measurement_errors_preserve_factory_and_results(caplog, monkeypatch):
    timer = measured_timer()
    with patch.object(Future, "add_done_callback", side_effect=RuntimeError(SECRET)):
        with timer._executor_factory(InlineExecutor)() as executor:
            assert executor.submit(int, "3").result() == 3
        assert timer.timing().chunk_wall_seconds is None
    timer._chunk_settings(10**400, 15)
    assert timer.timing().chunk_seconds is None
    monkeypatch.delattr(pipeline_module, "_PRODUCTION_CHUNK_EXECUTOR_FACTORY")
    assert timer._executor_factory(InlineExecutor) is InlineExecutor
    assert caplog.messages == [
        "Analysis timing skipped chunk_wall for source None",
        "Analysis timing skipped chunk_settings for source None",
        "Analysis timing skipped executor for source None",
    ]


def test_concurrent_analyses_do_not_mix(monkeypatch, isolated_pipeline, tmp_path):
    barrier = Barrier(2, timeout=5)
    monkeypatch.setattr(pipeline_module, "CHUNK_EXECUTOR_FACTORY", ThreadPoolExecutor)
    paths = [tmp_path / str(i) / SECRET for i in (1, 2)]
    plans = {path: chunk_plan(path.parent)[:i] for i, path in enumerate(paths, 1)}
    isolated_pipeline.side_effect = lambda path, *args, **kwargs: plans[path]

    def run(count):
        wall = tuple(value + count for value in UP_WALL)
        tick = ticking(*wall)

        def clock():
            value = tick()
            if value == wall[1]:
                barrier.wait()
            return value

        timer = AnalysisTimer(wall_ms=clock, monotonic_ns=ticking(*MONO))
        assert upload(timer, path=paths[count - 1]) == SourceStatus.DONE
        timing = timer.timing()
        assert len(timing.chunk_wall_seconds) == count
        assert (
            timing.extract_started_ms,
            timing.segmenting_started_ms,
            timing.finalize_started_ms,
            timing.terminal_ms,
        ) == wall

    with ThreadPoolExecutor(max_workers=2) as pool:
        list(pool.map(run, (1, 2)))
