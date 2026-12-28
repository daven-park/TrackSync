import ast
from importlib.util import resolve_name
from pathlib import Path
from unittest.mock import patch

import pytest
from analysis_snapshot_fixtures import live_facts, memory_db, seed_s1, seed_s2, upload_live_facts
from analysis_timing_fixtures import (
    MONO,
    SECRET,
    T0,
    UP_WALL,
    YT_WALL,
    InlineExecutor,
    add_queued_source,
    chunk_plan,
    ticking,
    two_chunk_processor,
)
from pydantic import ValidationError

from setlister.db.models import Platform, SegmentLabel
from setlister.ingest import pipeline as pipeline_module
from setlister.ingest.pipeline import AnalysisTimer, AnalysisTiming, process_upload_job
from setlister.pipeline import live_facts as adapter
from setlister.pipeline.analysis_snapshot import (
    AnalysisSnapshot,
    UnmergedSegmentsError,
    read_analysis_snapshot,
)
from setlister.pipeline.live_facts import PANNS_CLASSIFIER, IncompleteTimingError, live_analysis_facts
from setlister.recognition.candidates import RecognitionMode, RecognitionStats, SkipReason
from setlister.recognition.runtime import RuntimeReport, RuntimeStatus
from setlister.segmentation.spans import SegmentSpan
from setlister.tracking.outbox import Outcome
from setlister.tracking.payload import AnalysisFacts, RunPayload, build_run_payload

pytestmark = pytest.mark.unit

MISSING = {
    "classifier.checkpoint_sha256",
    "device",
    "chunks.retries",
    "resource",
    "recognition.mode",
    "recognition.model",
    "recognition.top_k",
    "catalog",
    "recognition.runtime",
    "recognition.candidates",
    "recognition.counts",
    "recognition.window",
    "recognition.load_seconds",
    "recognition.memory_mib_after_load",
}
PANNS_SETTINGS = {"threshold.singing", "threshold.speech", "smooth_seconds"}
MERGE_SETTINGS = {"merge_gap_seconds", "min_candidate_seconds"}


@pytest.fixture(autouse=True)
def isolated_pipeline(monkeypatch, tmp_path):
    monkeypatch.setattr(pipeline_module, "DATA_ROOT", tmp_path)
    monkeypatch.setattr(pipeline_module, "CHUNK_EXECUTOR_FACTORY", InlineExecutor)
    yield
    assert not pipeline_module._ACTIVITY._active


@pytest.fixture
def s1() -> AnalysisSnapshot:
    with memory_db() as (_, session, uid):
        snapshot = read_analysis_snapshot(session, seed_s1(session, uid))
        assert snapshot is not None
        return snapshot


@pytest.fixture
def ts1() -> AnalysisTiming:
    assert PANNS_CLASSIFIER == "setlister.segmentation.panns.panns_classifier"
    return AnalysisTiming(
        download_started_ms=YT_WALL[0],
        extract_started_ms=YT_WALL[1],
        segmenting_started_ms=YT_WALL[2],
        finalize_started_ms=YT_WALL[3],
        terminal_ms=YT_WALL[4],
        chunk_wall_seconds=(12.5, 30.0),
        chunk_seconds=600.0,
        chunk_overlap_seconds=15.0,
        chunk_workers=2,
        classifier=PANNS_CLASSIFIER,
        classifier_is_stub=False,
        resource_supported=True,
        pre_merge=tuple(
            SegmentSpan(start=a, end=b, label=SegmentLabel.SINGING, confidence=c, model="panns@1")
            for a, b, c in [(0, 5, 0.3), (8, 20, 0.8), (21, 30, 0.8)]
        ),
    )


def youtube(snapshot: AnalysisSnapshot, timing: AnalysisTiming) -> AnalysisFacts:
    return live_analysis_facts(
        snapshot, timing, git_sha="0123abc", registered_ms=T0 + 60000, as_of_ms=T0 + 270000
    )


def upload(snapshot: AnalysisSnapshot, timing: AnalysisTiming) -> AnalysisFacts:
    return live_analysis_facts(snapshot, timing, git_sha=None, registered_ms=T0 + 30000, as_of_ms=T0 + 90000)


def metrics(payload: RunPayload) -> dict[str, float]:
    return {m.key: m.value for m in payload.record.metrics}


def check_metrics(payload: RunPayload, expected: dict[str, float]) -> None:
    values = metrics(payload)
    for key, value in expected.items():
        assert values[key] == pytest.approx(value, abs=1e-9, rel=0), key


def test_ts1_fills_every_live_slot(s1, ts1):
    payload = build_run_payload(youtube(s1, ts1))
    assert payload.missing == dict.fromkeys(MISSING, "not_measured")
    assert payload.record.params == {
        "classifier.model": "panns@1",
        "threshold.singing": "0.05",
        "threshold.speech": "0.1",
        "smooth_seconds": "1.0",
        "merge_gap_seconds": "10.0",
        "min_candidate_seconds": "30.0",
        "chunk_seconds": "600.0",
        "chunk_overlap_seconds": "15.0",
        "chunk_workers": "2",
    }
    original = metrics(build_run_payload(live_facts(s1)))
    assert len(original) == 66
    assert original.items() <= metrics(payload).items()
    check_metrics(
        payload,
        {
            "time.queue_seconds": 60,
            "time.download_seconds": 60,
            "time.extract_seconds": 30,
            "time.segmenting_seconds": 90,
            "time.finalize_seconds": 30,
            "time.wall_seconds": 210,
            "time.speed_x": 25.4 / 210,
            "chunks.wall_seconds_p50": 21.25,
            "chunks.wall_seconds_p95": 29.125,
            "chunks.wall_seconds_max": 30,
            "recovery.restarts": 0,
            "pre_seg_covered_s": 21.4,
            "pre_seg_singing_count": 3,
        },
    )


def test_ts1_with_resource(s1, ts1):
    usage = {"children_cpu_seconds": 42.0, "children_max_rss_mib": 512.0}
    payload = build_run_payload(youtube(s1, ts1.model_copy(update=usage)))
    assert payload.missing == dict.fromkeys(MISSING - {"resource"}, "not_measured")
    for key, value in usage.items():
        assert metrics(payload)["resource." + key] == value
        assert youtube(s1, ts1.model_copy(update={key: value})).resource is None


def test_ts2_upload_failure():
    with memory_db() as (_, session, uid):
        snapshot = read_analysis_snapshot(session, seed_s2(session, uid))
        assert snapshot is not None
    timing = AnalysisTiming(extract_started_ms=T0 + 30000, terminal_ms=T0 + 90000, classifier_is_stub=False)
    payload = build_run_payload(upload(snapshot, timing))
    expected = dict(build_run_payload(upload_live_facts(snapshot)).missing)
    for key in ("time.queue_seconds", "time.extract_seconds", "time.wall_seconds", "recovery.restarts"):
        del expected[key]
    expected.update(
        {
            "time.download_seconds": "not_applicable",
            "time.segmenting_seconds": "not_reached",
            "time.finalize_seconds": "not_reached",
            "time.speed_x": "duration_missing",
            "chunks.wall": "not_measured",
            "chunks.retries": "not_measured",
            "resource": "unavailable_on_platform",
        }
    )
    assert len(payload.missing) == 40
    assert payload.missing == expected
    check_metrics(
        payload,
        {
            "time.queue_seconds": 30,
            "time.extract_seconds": 60,
            "time.wall_seconds": 60,
            "recovery.restarts": 0,
        },
    )


def test_empty_timing_differs_from_110_only_in_restarts(s1):
    timing = AnalysisTiming(terminal_ms=T0 + 270000, classifier_is_stub=False, resource_supported=True)
    expected = live_facts(s1).model_dump()
    assert expected["chunks"]["recovery_restarts"] is None
    expected["chunks"]["recovery_restarts"] = 0
    assert youtube(s1, timing).model_dump() == expected


@pytest.mark.parametrize(
    ("changes", "absent"),
    [
        ({"classifier": "x.y"}, PANNS_SETTINGS),
        ({"classifier_is_stub": True}, PANNS_SETTINGS),
        ({"segmenting_started_ms": None, "finalize_started_ms": None}, PANNS_SETTINGS | MERGE_SETTINGS),
        ({"segmenting_started_ms": None}, PANNS_SETTINGS),
        ({"finalize_started_ms": None}, MERGE_SETTINGS),
    ],
)
def test_settings_need_the_stage_that_applied_them(s1, ts1, changes, absent):
    base = build_run_payload(youtube(s1, ts1))
    payload = build_run_payload(youtube(s1, ts1.model_copy(update=changes)))
    assert payload.record.params == {k: v for k, v in base.record.params.items() if k not in absent}
    assert all(payload.missing[k] == "not_measured" for k in absent)
    if "classifier" in changes:
        assert payload.missing == dict.fromkeys(MISSING | absent, "not_measured")
        assert payload.record.metrics == base.record.metrics
    elif "classifier_is_stub" in changes:
        assert "seg_singing_count" not in metrics(payload)
    elif set(changes) == {"segmenting_started_ms"}:
        times = {k for k in metrics(base) if k.startswith("time.")}
        assert len(times) == 7
        assert all(payload.missing[k] == "inconsistent" for k in times)
    else:
        assert payload.missing["time.finalize_seconds"] == "not_reached"
        if "segmenting_started_ms" in changes:
            assert payload.missing["time.segmenting_seconds"] == "not_reached"


def test_wall_count_mismatch_clears_only_chunk_wall(s1, ts1):
    facts = youtube(s1, ts1.model_copy(update={"chunk_wall_seconds": (1.0,)}))
    expected = youtube(s1, ts1).model_dump()
    expected["chunks"]["wall_seconds"] = None
    assert facts.model_dump() == expected
    assert build_run_payload(facts).missing == dict.fromkeys(MISSING | {"chunks.wall"}, "not_measured")


def test_incomplete_or_unmerged_inputs_are_refused(s1, ts1):
    for field, message in [
        ("terminal_ms", "timing has no terminal commit"),
        ("classifier_is_stub", "timing has no classifier"),
    ]:
        with pytest.raises(IncompleteTimingError) as exc:
            youtube(s1, ts1.model_copy(update={field: None}))
        assert str(exc.value) == message
    for stage in ("pre_merge", "mixed"):
        with pytest.raises(UnmergedSegmentsError):
            youtube(s1.model_copy(update={"segment_stage": stage}), ts1)
    with pytest.raises(ValidationError):
        youtube(s1, ts1.model_copy(update={"chunk_seconds": 0.0}))


def test_real_upload_run_to_payload(tmp_path):
    timer = AnalysisTimer(wall_ms=ticking(*UP_WALL), monotonic_ns=ticking(*MONO))
    with (
        memory_db() as (_, session, uid),
        patch.object(pipeline_module, "extract_and_chunk", return_value=chunk_plan(tmp_path)),
    ):
        sid = add_queued_source(session, uid, Platform.UPLOAD)
        process_upload_job(session, sid, SECRET, processor=two_chunk_processor, timer=timer)
        snapshot = read_analysis_snapshot(session, sid)
        assert snapshot is not None and snapshot.outcome == Outcome.DONE
    timing = timer.timing()
    assert timing.pre_merge is not None and len(timing.pre_merge) == 3
    assert [(s.start, s.end) for s in snapshot.segments] == [(0, 20)]
    payload = build_run_payload(upload(snapshot, timing))
    check_metrics(
        payload,
        {
            "time.extract_seconds": 30,
            "time.segmenting_seconds": 20,
            "time.finalize_seconds": 10,
            "chunks.wall_seconds_max": 30,
            "pre_seg_singing_count": 3,
            "seg_singing_count": 1,
            "recovery.restarts": 0,
        },
    )
    assert SECRET not in payload.model_dump_json()


def _imports(path: Path) -> set[str]:
    modules: set[str] = set()
    package = ".".join(path.parent.parts[path.parts.index("setlister") :])
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            modules.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            module = resolve_name("." * node.level + (node.module or ""), package)
            modules.add(module)
            if module == "setlister.pipeline":
                modules.update(f"{module}.{alias.name}" for alias in node.names)
    return modules


def test_module_imports_and_dependency_direction() -> None:
    path = Path(adapter.__file__)
    assert _imports(path) == {
        "setlister.ingest.pipeline",
        "setlister.pipeline.analysis_snapshot",
        "setlister.pipeline.segment_facts",
        "setlister.pipeline.recognition_facts",
        "setlister.recognition.candidates",
        "setlister.segmentation.spans",
        "setlister.segmentation.panns",
        "setlister.tracking.outbox",
        "setlister.tracking.payload",
    }
    for package in ("ingest", "api", "db", "tracking", "segmentation", "recognition"):
        for source in (path.parents[1] / package).rglob("*.py"):
            assert "setlister.pipeline.live_facts" not in _imports(source), source
    for module in _imports(Path(pipeline_module.__file__)):
        assert not module.startswith(("setlister.pipeline", "setlister.tracking", "resource"))


@pytest.mark.parametrize("catalog_sha256", [None, "f" * 64])
def test_live_facts_carry_recognition(s1, ts1, catalog_sha256: str | None) -> None:
    stats = RecognitionStats(
        mode=RecognitionMode.SUGGEST,
        model="clews_raw@045",
        top_k=3,
        candidates=2,
        ranked=2,
        skipped=dict.fromkeys(SkipReason, 0),
        suggestions_saved=6,
        window_seconds=[0.1, 0.2],
    )
    ready = RuntimeReport(
        status=RuntimeStatus.READY,
        model="clews_raw@045",
        load_seconds=1.0,
        memory_bytes_after_load=None,
        failure=None,
    )
    timing = AnalysisTiming.model_validate(
        ts1.model_dump() | {"recognition_stats": stats, "recognition_runtime": ready}
    )
    facts = live_analysis_facts(
        s1,
        timing,
        git_sha="0123abc",
        registered_ms=T0 + 60000,
        as_of_ms=T0 + 270000,
        catalog_sha256=catalog_sha256,
    )
    assert facts.recognition is not None
    assert facts.recognition.mode == "suggest" and facts.recognition.model == "clews_raw@045"
    assert facts.recognition.catalog_sha256 == catalog_sha256
    default = youtube(s1, timing).recognition
    assert default is not None and default.catalog_sha256 is None
    assert facts.recognition.runtime is not None and facts.recognition.runtime.status == "ready"
    off = RecognitionStats(
        mode=RecognitionMode.OFF,
        model=None,
        top_k=3,
        candidates=2,
        ranked=0,
        skipped={},
        suggestions_saved=0,
        window_seconds=None,
    )
    failed = ready.model_copy(
        update={"status": RuntimeStatus.LOAD_FAILED, "model": None, "failure": "RuntimeError"}
    )
    timing = AnalysisTiming.model_validate(
        ts1.model_dump() | {"recognition_stats": off, "recognition_runtime": failed}
    )
    recognition = live_analysis_facts(
        s1,
        timing,
        git_sha="0123abc",
        registered_ms=T0 + 60000,
        as_of_ms=T0 + 270000,
        catalog_sha256=catalog_sha256,
    ).recognition
    assert recognition is not None and recognition.mode == "off"
    assert recognition.catalog_sha256 is None
    assert recognition.runtime is not None and recognition.runtime.status == "load_failed"
    assert youtube(s1, ts1).recognition is None
