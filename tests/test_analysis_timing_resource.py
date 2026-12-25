from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from unittest.mock import Mock, patch

import pytest
from analysis_timing_fixtures import (
    MONO,
    SECRET,
    UP_WALL,
    YT_WALL,
    InlineExecutor,
    add_queued_source,
    chunk_plan,
    pipeline_db,
    ticking,
    two_chunk_processor,
)

from setlister.db.models import Platform, SourceRecord, SourceStatus
from setlister.ingest import pipeline

pytestmark = pytest.mark.unit


@pytest.fixture(autouse=True)
def isolated_pipeline(monkeypatch, tmp_path):
    monkeypatch.setattr(pipeline, "DATA_ROOT", tmp_path)
    monkeypatch.setattr(pipeline, "CHUNK_EXECUTOR_FACTORY", InlineExecutor)
    with patch.object(pipeline, "extract_and_chunk", return_value=chunk_plan(tmp_path)):
        yield
    assert not pipeline._ACTIVITY._active


def upload(timer=None):
    with pipeline_db() as (_, session, user):
        sid = add_queued_source(session, user, Platform.UPLOAD)
        pipeline.process_upload_job(session, sid, SECRET, processor=two_chunk_processor, timer=timer)
        assert session.get(SourceRecord, sid).status == SourceStatus.DONE
        return sid


def usage(cpu, rss):
    return pipeline.ChildUsage(cpu_seconds=cpu, max_rss_kib=rss)


def measured(reader, supported=True, wall=UP_WALL):
    return pipeline.AnalysisTimer(
        children_usage=reader,
        resource_supported=supported,
        wall_ms=ticking(*wall),
        monotonic_ns=ticking(*MONO),
    )


def resources(timer):
    result = timer.timing()
    return result.children_cpu_seconds, result.children_max_rss_mib


@pytest.mark.parametrize(
    "start,end,shared,supported,valid",
    [
        ((10, 400000), (52, 524288), False, True, True),
        ((10, 524288), (52, 524288), False, True, False),
        ((10, 400000), (9, 524288), False, True, False),
        ((10, 400000), (52, 524288), True, True, False),
        (None, (52, 524288), False, True, False),
        ((10, 400000), (52, 524288), False, False, False),
        (None, None, False, True, False),
    ],
)
def test_resource_delta_follows_the_contract_table(start, end, shared, supported, valid, caplog):
    reader = None
    if end:
        reader = Mock(side_effect=[usage(*start) if start else RuntimeError(SECRET), usage(*end)])
    timer = measured(reader, supported)
    token = pipeline._ACTIVITY.enter(None) if shared else None
    try:
        sid = upload(timer)
    finally:
        if token is not None:
            pipeline._ACTIVITY.leave(token)
    assert timer.timing().resource_supported == supported
    if reader:
        assert reader.call_count == (2 if supported else 0)
    assert caplog.messages == (
        [f"Analysis timing skipped resource for source {sid}"] if end and not start else []
    )
    if valid:
        assert resources(timer) == pytest.approx((42.0, 512.0), abs=1e-9, rel=0)
    else:
        assert resources(timer) == (None, None)


def test_unsupported_platform_never_reads():
    reader = Mock(side_effect=AssertionError)
    timer = measured(reader, False)
    upload(timer)
    reader.assert_not_called()
    assert resources(timer) == (None, None)


def test_overlapping_analyses_drop_the_delta():
    barrier = Barrier(2, timeout=5)

    def run():
        reader = Mock(side_effect=[usage(10, 400000), usage(52, 524288)])
        tick = ticking(*UP_WALL)

        def clock():
            value = tick()
            if value == UP_WALL[1]:
                barrier.wait()
            return value

        timer = pipeline.AnalysisTimer(
            wall_ms=clock, monotonic_ns=ticking(*MONO), children_usage=reader, resource_supported=True
        )
        upload(timer)
        assert timer.timing().segmenting_started_ms == UP_WALL[1]
        assert reader.call_count == 2
        assert resources(timer) == (None, None)

    with ThreadPoolExecutor(max_workers=2) as pool:
        futures = [pool.submit(run) for _ in range(2)]
        for future in futures:
            future.result()


def test_ledger_is_empty_after_every_run():
    upload()
    assert not pipeline._ACTIVITY._active
    timer = measured(Mock(side_effect=[usage(10, 400000), usage(52, 524288)]))
    with patch.object(pipeline, "_read_pre_merge", side_effect=RuntimeError(SECRET)):
        upload(timer)
    assert resources(timer) == pytest.approx((42.0, 512.0), abs=1e-9, rel=0)
    assert not pipeline._ACTIVITY._active
    with pipeline_db() as (_, session, user):
        sid = add_queued_source(session, user, Platform.YOUTUBE)
        timer = measured(Mock(side_effect=[usage(10, 400000), RuntimeError(SECRET)]), wall=YT_WALL)
        with (
            patch.object(pipeline, "download_youtube_audio", side_effect=RuntimeError(SECRET)),
            pytest.raises(RuntimeError),
        ):
            pipeline.process_youtube_job(session, sid, SECRET, timer=timer)
        assert resources(timer) == (None, None)
        assert not pipeline._ACTIVITY._active
        source = session.get(SourceRecord, sid)
        pipeline.finalize_source(session, source)
        assert not pipeline._ACTIVITY._active
