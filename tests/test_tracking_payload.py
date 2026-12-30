import ast
import json
import re
from pathlib import Path

import pytest
from pydantic import BaseModel, ValidationError
from tracking_payload_fixtures import backfill_facts, live_full_facts, upload_failed_facts

from setlister.db.models import SegmentLabel
from setlister.recognition import candidates
from setlister.tracking import payload
from setlister.tracking.outbox import FORBIDDEN_KEY_TOKENS

pytestmark = pytest.mark.unit


@pytest.mark.parametrize(
    "field",
    [
        "title",
        "source_url",
        "channel_name",
        "thumbnail_url",
        "email",
        "note",
        "artist",
        "user_id",
        "source_id",
    ],
)
@pytest.mark.parametrize("target", ["analysis", "context", "tracks", "recognition"])
def test_facts_reject_private_fields(target: str, field: str) -> None:
    facts = live_full_facts()
    model = facts if target == "analysis" else getattr(facts, target)
    with pytest.raises(ValidationError) as exc:
        model.model_validate({**model.model_dump(), field: "private"})
    assert exc.value.errors()[0]["type"] == "extra_forbidden"


@pytest.mark.parametrize(
    ("path", "invalid"),
    [
        *(
            ("classifier.models", (value,))
            for value in ("a@b.co", "https://x@y", "Panns@1", "panns@ 1", "a" * 33 + "@1", "a@" + "x" * 17)
        ),
        ("recognition.model", "a@b.co"),
        ("classifier.checkpoint_sha256", "A" * 64),
        ("classifier.checkpoint_sha256", "a" * 63),
        ("recognition.catalog_sha256", "x" * 251),
        ("context.git_sha", "0123ABC"),
        ("context.git_sha", "012345"),
        ("recognition.runtime.failure", "bad name"),
        ("recognition.runtime.failure", "https://x"),
        ("chunks.total", True),
        ("duration_seconds", True),
        *(
            ("segments.post_merge.coverage.duration_seconds", value)
            for value in (float("nan"), float("inf"), -1.0)
        ),
        *(("classifier.smooth_seconds", value) for value in (True, float("nan"), float("inf"), -1.0)),
        ("classifier.threshold_singing", 1.01),
        ("classifier.chunk_seconds", 0.0),
        ("classifier.chunk_workers", 0),
        ("recognition.top_k", 6),
    ],
)
def test_facts_reject_free_text_outside_formats(path: str, invalid: str | float | tuple[str, ...]) -> None:
    data = live_full_facts().model_dump()
    node = data
    *parents, key = path.split(".")
    for parent in parents:
        node = node[parent]
    node[key] = invalid
    with pytest.raises(ValidationError) as exc:
        payload.AnalysisFacts.model_validate(data)
    assert exc.value.errors()[0]["loc"][: len(parents) + 1] == (*parents, key)


@pytest.mark.parametrize(
    ("case", "message"),
    [
        ("duplicate", "classifier models must be at most 4 distinct ids"),
        ("five", "classifier models must be at most 4 distinct ids"),
        ("counts", "chunk counts exceed the total"),
        ("labels", "segment labels must be exactly singing, humming, bgm, talk"),
        ("spans", "segment labels must be exactly singing, humming, bgm, talk"),
        ("skipped", "recognition skipped must have no_window, empty, failed"),
        ("off", "recognition off must not carry suggest results"),
        ("suggest", "recognition suggest must carry its results"),
        *(
            (case, "backfill facts must not carry live measurements")
            for case in ("stage", "wall", "restart", "resource", "pre", "recognition", "classifier")
        ),
        ("upload", "upload analyses have no download stage"),
    ],
)
def test_facts_reject_structural_violations(case: str, message: str) -> None:
    live = live_full_facts()
    rec = live.recognition
    assert rec is not None
    post = live.segments.post_merge
    back = backfill_facts()
    invalid: dict[str, BaseModel] = {
        "duplicate": live.classifier.model_copy(update={"models": ("a@1", "a@1")}),
        "five": live.classifier.model_copy(update={"models": tuple(f"a@{i}" for i in range(5))}),
        "counts": live.chunks.model_copy(update={"failed": 1}),
        "labels": post.coverage.model_copy(update={"labels": {}}),
        "spans": post.model_copy(update={"span_statistics": {}}),
        "skipped": rec.model_copy(update={"skipped": {"empty": 1}}),
        "off": rec.model_copy(update={"mode": "off"}),
        "suggest": rec.model_copy(update={"ranked": None}),
        "stage": back.model_copy(update={"stages": payload.StageTimes(extract_started_ms=0)}),
        "wall": back.model_copy(update={"chunks": back.chunks.model_copy(update={"wall_seconds": ()})}),
        "restart": back.model_copy(
            update={"chunks": back.chunks.model_copy(update={"recovery_restarts": 0})}
        ),
        "resource": back.model_copy(update={"resource": live.resource}),
        "pre": back.model_copy(update={"segments": back.segments.model_copy(update={"pre_merge": post})}),
        "recognition": back.model_copy(update={"recognition": rec}),
        "classifier": back.model_copy(update={"classifier": live.classifier}),
        "upload": upload_failed_facts().model_copy(
            update={"stages": payload.StageTimes(download_started_ms=0)}
        ),
    }
    model = invalid[case]
    with pytest.raises(ValidationError, match=message):
        type(model).model_validate(model.model_dump())


def test_fixture_facts_are_valid() -> None:
    for factory in (live_full_facts, upload_failed_facts, backfill_facts):
        first, second = factory(), factory()
        assert first == second and first is not second
        assert first.segments.post_merge is not second.segments.post_merge
        assert payload.AnalysisFacts.model_validate(first.model_dump()) == first
    for duration in (None, -1.0, float("nan")):
        facts = live_full_facts().model_copy(update={"duration_seconds": duration})
        payload.AnalysisFacts.model_validate(facts.model_dump())
    payload.ClassifierFacts(models=("a@1", "b@1", "c@1", "d@1"), is_stub=False)
    payload.RecognitionFacts(mode="off", candidates=0)
    payload.LoudnessFacts(expected=1, actual=0, delta=-1)


def test_payload_module_imports_only_allowed_modules() -> None:
    tree = ast.parse(Path(payload.__file__).read_text(encoding="utf-8"))
    allowed = "setlister.tracking.outbox"
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom):
            assert node.level == 0
            if node.module and node.module.split(".")[0] == "setlister":
                assert node.module == allowed
                assert {name.name for name in node.names} <= {
                    "Outcome",
                    "RunKind",
                    "RunRecord",
                    "RecordMetric",
                }
        elif isinstance(node, ast.Import):
            for name in node.names:
                if name.name.split(".")[0] == "setlister":
                    assert name.name == allowed


_LIVE_PARAMS = {
    "classifier.model": "panns@1",
    "classifier.checkpoint_sha256": "ab" * 32,
    "threshold.singing": "0.05",
    "threshold.speech": "0.1",
    "smooth_seconds": "1.0",
    "merge_gap_seconds": "10.0",
    "min_candidate_seconds": "30.0",
    "chunk_seconds": "600.0",
    "chunk_overlap_seconds": "15.0",
    "chunk_workers": "2",
    "device": "cpu",
    "recognition.mode": "suggest",
    "recognition.model": "clews_raw@045",
    "recognition.top_k": "3",
    "catalog": "cd" * 32,
}


def test_record_units_match_the_contract() -> None:
    names = [
        *_LIVE_PARAMS,
        "recognition.runtime",
        "media.duration_seconds",
        "time.queue_seconds",
        "time.download_seconds",
        "time.extract_seconds",
        "time.segmenting_seconds",
        "time.finalize_seconds",
        "time.wall_seconds",
        "time.speed_x",
        "chunks.counts",
        "chunks.wall",
        "recovery.restarts",
        "chunks.retries",
        "tracks",
        "score.singing.counts",
        "score.singing.stats",
        "loudness.values",
        "resource",
        "seg.raw",
        "seg.range",
        "seg.count",
        "seg.len.singing",
        "seg.len.humming",
        "seg.len.bgm",
        "seg.len.talk",
        "seg.loudness_delta",
        "seg.failed_chunk",
        "seg.processed_unclassified",
        "seg.pre_merge",
        "recognition.candidates",
        "recognition.counts",
        "recognition.window",
        "recognition.load_seconds",
        "recognition.memory_mib_after_load",
    ]
    units = payload.RECORD_UNITS
    assert len(units) == 49
    assert [unit.name for unit in units] == names
    assert [unit.kind.value for unit in units] == ["param"] * 15 + ["tag"] + ["metric"] * 33
    keys = [key for unit in units for key in unit.keys]
    assert len(keys) == len(set(keys))
    assert set(_LIVE_PARAMS) == payload.PARAM_KEYS
    assert {key for unit in units[16:] for key in unit.keys} == payload.METRIC_KEYS
    assert units[15].keys == ("recognition.runtime_status", "recognition.failure")
    assert {*units[15].keys, *(f"missing.{name}" for name in names)} <= payload.TERMINAL_TAG_KEYS
    groups = (payload.PARAM_KEYS, payload.OPENING_TAG_KEYS, payload.TERMINAL_TAG_KEYS, payload.METRIC_KEYS)
    assert tuple(map(len, groups)) == (15, 7, 58, 127)
    for group in groups:
        for key in group:
            assert re.fullmatch(r"[a-z0-9][a-z0-9_.\-/]{0,249}", key)
            assert FORBIDDEN_KEY_TOKENS.isdisjoint(re.split(r"[._\-/]", key))
            assert "user_id" not in key and "source_id" not in key


def test_opening_tags_match_the_contract() -> None:
    context = live_full_facts().context
    tags = payload.build_opening_tags(context)
    assert tags == {
        "tracksync.schema_version": "1",
        "tracksync.run_kind": "live",
        "tracksync.env": "dev",
        "tracksync.analysis_created_at": "2026-01-01T00:00:00.000+00:00",
        "tracksync.registered_at": "2026-01-01T00:01:00.000+00:00",
        "tracksync.git_sha": "0123abc",
        "tracksync.platform": "youtube",
    }
    assert tags.keys() == payload.OPENING_TAG_KEYS
    assert tags.keys().isdisjoint({"tracksync.analysis_key", "tracksync.outcome", "tracksync.finalized"})
    upload = payload.build_opening_tags(upload_failed_facts().context)
    assert upload["tracksync.git_sha"] == "unknown"
    assert upload["tracksync.platform"] == "upload"
    unknown = context.model_copy(update={"platform": None})
    assert payload.build_opening_tags(unknown)["tracksync.platform"] == "unknown"


def test_params_follow_run_kind_and_recognition_mode() -> None:
    live = live_full_facts()
    rec = live.recognition
    assert rec is not None
    multiple = live.classifier.model_copy(update={"models": ("panns@1", "heuristic@0")})
    assert payload.build_run_payload(live.model_copy(update={"classifier": multiple})).record.params == {
        **_LIVE_PARAMS,
        "classifier.model": "heuristic@0+panns@1",
    }
    off = payload.RecognitionFacts(mode="off", candidates=2)
    suggest_keys = ("recognition.model", "recognition.top_k", "catalog")
    cases = [
        (live, {}, _LIVE_PARAMS),
        (
            upload_failed_facts(),
            {
                "classifier.model": "no_values",
                **dict.fromkeys(("recognition.mode", *suggest_keys), "not_measured"),
            },
            _LIVE_PARAMS,
        ),
        (
            backfill_facts(),
            dict.fromkeys(set(_LIVE_PARAMS) - {"classifier.model"}, "not_recorded_at_analysis_time"),
            _LIVE_PARAMS,
        ),
        (
            live.model_copy(update={"recognition": off}),
            dict.fromkeys(suggest_keys, "not_applicable"),
            {**_LIVE_PARAMS, "recognition.mode": "off"},
        ),
        (
            live.model_copy(update={"recognition": rec.model_copy(update={"catalog_sha256": None})}),
            {"catalog": "not_measured"},
            _LIVE_PARAMS,
        ),
    ]
    for facts, missing, expected in cases:
        result = payload.build_run_payload(facts)
        assert result.record.params == {k: v for k, v in expected.items() if k not in missing}
        for key in _LIVE_PARAMS:
            if key in missing:
                assert result.record.tags[f"missing.{key}"] == result.missing[key] == missing[key]
            else:
                assert f"missing.{key}" not in result.record.tags
                assert key not in result.missing


def test_fixed_terminal_tags() -> None:
    done = "2026-01-01T00:04:30.000+00:00"
    failed = "2026-01-01T00:01:30.000+00:00"
    for facts, source, terminal, as_of in (
        (live_full_facts(), "commit", done, done),
        (upload_failed_facts(), "commit", failed, failed),
        (backfill_facts(), "sources.updated_at", done, "2026-01-31T00:00:00.000+00:00"),
    ):
        result = payload.build_run_payload(facts)
        assert result.outcome == facts.outcome
        assert result.end_time_ms == facts.terminal_ms
        assert result.opening_tags == payload.build_opening_tags(facts.context)
        tags = result.record.tags
        fixed = {
            "tracksync.analysis_terminal_at": terminal,
            "tracksync.terminal_at_source": source,
            "tracks.as_of": as_of,
            "segment_coverage.schema": "1",
            "eval.status": "not_evaluable",
            "eval.reason": "no_verified_labels",
            "tracksync.missing_count": str(sum(k.startswith("missing.") for k in tags)),
        }
        assert fixed.items() <= tags.items()
        assert fixed.keys() <= payload.TERMINAL_TAG_KEYS


_TIME = {
    "time.queue_seconds": 60.0,
    "time.download_seconds": 100.0,
    "time.extract_seconds": 40.0,
    "time.segmenting_seconds": 60.0,
    "time.finalize_seconds": 10.0,
    "time.wall_seconds": 210.0,
    "time.speed_x": 25.4 / 210,
}


def _assert_metrics(
    facts: payload.AnalysisFacts,
    prefixes: tuple[str, ...],
    expected: dict[str, float],
    gaps: dict[str, str],
) -> None:
    result = payload.build_run_payload(facts)
    selected = [m for m in result.record.metrics if m.key.startswith(prefixes)]
    assert [m.key for m in selected] == sorted(expected)
    assert all(m.step == 0 and isinstance(m.value, float) for m in selected)
    assert {m.key: m.value for m in selected} == pytest.approx(expected, abs=1e-9)
    assert {k: v for k, v in result.missing.items() if k.startswith(prefixes)} == gaps
    assert {
        k: v for k, v in result.record.tags.items() if k.startswith(tuple("missing." + p for p in prefixes))
    } == {"missing." + k: v for k, v in gaps.items()}


def _assert_missing_times(facts: payload.AnalysisFacts, reason: str) -> None:
    gaps = dict.fromkeys(_TIME, reason)
    if facts.context.platform == "upload":
        gaps["time.download_seconds"] = "not_applicable"
    gaps["time.speed_x"] = "duration_missing"
    _assert_metrics(facts, ("time.",), {}, gaps)


def test_time_metrics_follow_stage_boundaries() -> None:
    live = live_full_facts()
    for facts in (upload_failed_facts(), live):
        _assert_missing_times(
            facts.model_copy(update={"duration_seconds": None, "stages": payload.StageTimes()}),
            "not_measured",
        )
    prefixes = ("time.", "media.")
    media = {"media.duration_seconds": 25.4}
    _assert_metrics(live, prefixes, {**media, **_TIME}, {})
    _assert_metrics(
        upload_failed_facts(),
        prefixes,
        {"time.queue_seconds": 30.0, "time.extract_seconds": 60.0, "time.wall_seconds": 60.0},
        {
            "time.download_seconds": "not_applicable",
            "time.segmenting_seconds": "not_reached",
            "time.finalize_seconds": "not_reached",
            "time.speed_x": "duration_missing",
            "media.duration_seconds": "duration_missing",
        },
    )
    _assert_metrics(backfill_facts(), prefixes, media, dict.fromkeys(_TIME, "not_recorded_at_analysis_time"))
    past = backfill_facts()
    upload = past.context.model_copy(update={"platform": "upload"})
    _assert_metrics(
        past.model_copy(update={"context": upload}),
        prefixes,
        media,
        {**dict.fromkeys(_TIME, "not_recorded_at_analysis_time"), "time.download_seconds": "not_applicable"},
    )
    _assert_metrics(
        live.model_copy(update={"stages": payload.StageTimes()}),
        prefixes,
        media,
        dict.fromkeys(_TIME, "not_measured"),
    )
    start = live.context.created_ms + 60000
    zero = live.model_copy(
        update={"stages": payload.StageTimes(download_started_ms=start), "terminal_ms": start}
    )
    _assert_metrics(
        zero,
        prefixes,
        {**media, "time.queue_seconds": 60.0, "time.download_seconds": 0.0, "time.wall_seconds": 0.0},
        {
            "time.extract_seconds": "not_reached",
            "time.segmenting_seconds": "not_reached",
            "time.finalize_seconds": "not_reached",
            "time.speed_x": "empty_denominator",
        },
    )
    for duration in (0.0, -1.0, float("nan"), float("inf")):
        _assert_metrics(
            live.model_copy(update={"duration_seconds": duration}),
            prefixes,
            {k: v for k, v in _TIME.items() if k != "time.speed_x"},
            {"media.duration_seconds": "duration_missing", "time.speed_x": "duration_missing"},
        )


@pytest.mark.parametrize(
    ("field", "offset"),
    [
        ("segmenting_started_ms", None),
        ("extract_started_ms", 59999),
        ("download_started_ms", -1),
        ("finalize_started_ms", 270001),
    ],
)
def test_time_metrics_reject_out_of_order_stages(field: str, offset: int | None) -> None:
    live = live_full_facts()
    stages = live.stages.model_copy(
        update={field: None if offset is None else live.context.created_ms + offset}
    )
    _assert_metrics(
        live.model_copy(update={"stages": stages}),
        ("time.", "media."),
        {"media.duration_seconds": 25.4},
        dict.fromkeys(_TIME, "inconsistent"),
    )
    _assert_missing_times(
        live.model_copy(update={"stages": stages, "duration_seconds": None}), "inconsistent"
    )
    upload = upload_failed_facts()
    early = payload.StageTimes(extract_started_ms=upload.context.created_ms - 1)
    _assert_missing_times(upload.model_copy(update={"stages": early}), "inconsistent")


def test_count_and_score_metrics() -> None:
    live = live_full_facts()
    common = {
        "chunks.total": 2.0,
        "chunks.other": 0.0,
        "tracks.candidates": 2.0,
        "tracks.auto_titled": 0.0,
        "tracks.with_suggestions": 1.0,
        "suggestions.total": 3.0,
        "score.singing.count": 2.0,
        "score.singing.min": 0.42,
    }
    prefixes = ("chunks.", "tracks.", "suggestions.", "score.", "recovery.")
    _assert_metrics(
        live,
        prefixes,
        {
            **common,
            "chunks.done": 2.0,
            "chunks.failed": 0.0,
            "chunks.wall_seconds_p50": 16.0,
            "chunks.wall_seconds_p95": 19.6,
            "chunks.wall_seconds_max": 20.0,
            "recovery.restarts": 0.0,
            "score.singing.null_count": 0.0,
            "score.singing.p50": 0.66,
            "score.singing.mean": 0.66,
            "score.singing.max": 0.9,
        },
        {"chunks.retries": "not_measured"},
    )
    _assert_metrics(
        backfill_facts(),
        prefixes,
        {
            **common,
            "chunks.done": 1.0,
            "chunks.failed": 1.0,
            "score.singing.null_count": 1.0,
            "score.singing.p50": 0.42,
            "score.singing.mean": 0.42,
            "score.singing.max": 0.42,
        },
        dict.fromkeys(
            ("chunks.wall", "chunks.retries", "recovery.restarts"), "not_recorded_at_analysis_time"
        ),
    )
    _assert_metrics(
        upload_failed_facts(),
        ("chunks.wall", "score."),
        {"score.singing.count": 0.0, "score.singing.null_count": 0.0},
        {"chunks.wall": "no_values", "score.singing.stats": "no_values"},
    )
    tracks = live.tracks.model_copy(update={"candidate_scores": (0.1, None, 0.2)})
    _assert_metrics(
        live.model_copy(update={"tracks": tracks}),
        ("score.",),
        {"score.singing.count": 3.0, "score.singing.null_count": 1.0},
        {"score.singing.stats": "inconsistent"},
    )
    chunks = live.chunks.model_copy(update={"wall_seconds": None, "recovery_restarts": None})
    _assert_metrics(
        live.model_copy(update={"chunks": chunks}),
        ("chunks.wall", "recovery."),
        {},
        {"chunks.wall": "not_measured", "recovery.restarts": "not_measured"},
    )


def test_resource_loudness_and_retry_missing_reasons() -> None:
    live = live_full_facts()
    prefixes = ("resource", "loudness.", "chunks.retries")
    loudness = {"loudness.values": 26.0}
    retry = {"chunks.retries": "not_measured"}
    _assert_metrics(
        live,
        prefixes,
        {**loudness, "resource.children_cpu_seconds": 3.5, "resource.children_max_rss_mib": 512.0},
        retry,
    )
    _assert_metrics(
        live.model_copy(update={"resource_supported": False}),
        prefixes,
        loudness,
        {**retry, "resource": "unavailable_on_platform"},
    )
    _assert_metrics(
        live.model_copy(update={"resource": None}), prefixes, loudness, {**retry, "resource": "not_measured"}
    )
    _assert_metrics(
        upload_failed_facts(),
        prefixes,
        {},
        {**retry, "resource": "unavailable_on_platform", "loudness.values": "no_values"},
    )
    _assert_metrics(
        backfill_facts(),
        prefixes,
        loudness,
        dict.fromkeys(("chunks.retries", "resource"), "not_recorded_at_analysis_time"),
    )


_SEG_PREFIXES = ("seg_", "pre_seg_", "seg.")
_POST = {"seg.raw", "seg.range", "seg.count", *(f"seg.len.{label}" for label in payload.SEGMENT_LABELS)}
_EXTRA = {"seg.loudness_delta", "seg.failed_chunk", "seg.processed_unclassified", "seg.pre_merge"}


def _seg_values(facts: payload.AnalysisFacts) -> dict[str, float]:
    return {
        m.key: m.value
        for m in payload.build_run_payload(facts).record.metrics
        if m.key.startswith(_SEG_PREFIXES)
    }


def test_seg_metrics_copy_the_092_f1_facts() -> None:
    live = live_full_facts()
    values = _seg_values(live)
    assert len(values) == 85
    pre = {k: v for k, v in values.items() if k.startswith("pre_")}
    assert len(pre) == 35
    for key, value in pre.items():
        assert value == pytest.approx(values[key.removeprefix("pre_")], abs=1e-9)
    expected = {
        "seg_raw_s": 39.0,
        "seg_covered_s": 23.9,
        "seg_unclassified_s": 1.5,
        "seg_multi_label_s": 6.5,
        "seg_dup_same_s": 1.0,
        "seg_dup_cross_s": 8.5,
        "seg_dup_excess_s": 9.5,
        "seg_out_of_range_s": 5.6,
        "seg_duration_s": 25.4,
        "seg_clipped_s": 33.4,
        "seg_singing_short_count": 2.0,
        "seg_loudness_delta": 0.0,
        "seg_failed_chunk_s": 0.0,
        "seg_processed_unclassified_s": 1.5,
        "pre_seg_covered_s": 23.9,
        "pre_seg_bgm_count": 2.0,
    }
    for label, raw, clipped, union, exclusive, count, p5, p50, p95 in (
        ("singing", 27.0, 22.4, 22.4, 22.4, 2.0, 5.85, 13.5, 21.15),
        ("humming", 1.0, 0.0, 0.0, 0.0, 1.0, 1.0, 1.0, 1.0),
        ("bgm", 3.0, 3.0, 3.0, 1.0, 2.0, 1.05, 1.5, 1.95),
        ("talk", 8.0, 8.0, 7.0, 0.5, 3.0, 1.1, 2.0, 4.7),
    ):
        expected.update(
            {
                f"seg_{label}_raw_s": raw,
                f"seg_{label}_clipped_s": clipped,
                f"seg_{label}_union_s": union,
                f"seg_{label}_exclusive_s": exclusive,
                f"seg_{label}_exclusive_ratio": exclusive / 25.4,
                f"seg_{label}_count": count,
                f"seg_{label}_p5_len_s": p5,
                f"seg_{label}_p50_len_s": p50,
                f"seg_{label}_p95_len_s": p95,
            }
        )
    _assert_metrics(live, _SEG_PREFIXES, pre | expected, {})
    past = {k: v for k, v in values.items() if k not in pre and k != "seg_processed_unclassified_s"}
    _assert_metrics(
        backfill_facts(),
        _SEG_PREFIXES,
        past | {"seg_failed_chunk_s": 5.0},
        dict.fromkeys(("seg.pre_merge", "seg.processed_unclassified"), "not_recorded_at_analysis_time"),
    )


def test_seg_duration_missing_collapses_range_metrics() -> None:
    failed = upload_failed_facts()
    zeros = {
        key: 0.0
        for unit in payload.RECORD_UNITS
        if unit.name in ("seg.raw", "seg.count")
        for key in unit.keys
    }
    gaps = dict.fromkeys(_EXTRA | {"seg.range"}, "duration_missing")
    _assert_metrics(
        failed,
        _SEG_PREFIXES,
        zeros,
        gaps | {f"seg.len.{label}": "no_values" for label in payload.SEGMENT_LABELS},
    )
    live = live_full_facts()
    post = live.segments.post_merge
    empty = failed.segments.post_merge.coverage
    labels = {k: v.model_copy(update={"raw": post.coverage.labels[k].raw}) for k, v in empty.labels.items()}
    coverage = empty.model_copy(update={"labels": labels, "raw_seconds": 39.0})
    segments = live.segments.model_copy(update={"post_merge": post.model_copy(update={"coverage": coverage})})
    keep = {key for unit in payload.RECORD_UNITS if unit.name in _POST - {"seg.range"} for key in unit.keys}
    for duration in (float("nan"), 0.0):
        _assert_metrics(
            live.model_copy(update={"segments": segments, "duration_seconds": duration}),
            _SEG_PREFIXES,
            {k: v for k, v in _seg_values(live).items() if k in keep},
            gaps,
        )


def test_seg_classifier_stub_marks_every_seg_unit() -> None:
    live = live_full_facts()
    stub = live.model_copy(update={"classifier": live.classifier.model_copy(update={"is_stub": True})})
    _assert_metrics(stub, _SEG_PREFIXES, {}, dict.fromkeys(_POST | _EXTRA, "classifier_stub"))
    assert payload.build_run_payload(stub).record.metrics == [
        m for m in payload.build_run_payload(live).record.metrics if not m.key.startswith(_SEG_PREFIXES)
    ]


@pytest.mark.parametrize(
    "case",
    [
        "covered",
        "raw",
        "clipped",
        "duration",
        "order",
        "zero",
        "short",
        "pre",
        "delta",
        "expected",
        "tolerance",
        "absent",
        "no_delta",
        "partial",
        "label",
        "multi",
        "negative_delta",
    ],
)
def test_seg_inconsistent_measurement_marks_only_its_units(case: str) -> None:
    live = live_full_facts()
    seg = live.segments
    post = seg.post_merge
    cov = post.coverage
    gaps = dict.fromkeys(_POST, "inconsistent")
    values = _seg_values(live)
    if case in ("delta", "expected", "no_delta", "partial", "negative_delta"):
        loudness = {
            "delta": (26, 26, 1),
            "expected": (25, 26, 1),
            "no_delta": (26, None, None),
            "partial": (26, None, 0),
            "negative_delta": (26, 25, -1),
        }
        expected, actual, delta = loudness[case]
        seg = seg.model_copy(
            update={"loudness": payload.LoudnessFacts(expected=expected, actual=actual, delta=delta)}
        )
        gaps = {"seg.loudness_delta": "no_values" if case == "no_delta" else "inconsistent"}
        if case == "negative_delta":
            gaps = {}
            values["seg_loudness_delta"] = -1.0
    elif case == "absent":
        seg = seg.model_copy(
            update={"pre_merge": None, "failed_chunk_seconds": None, "processed_unclassified_seconds": None}
        )
        gaps = dict.fromkeys(_EXTRA - {"seg.loudness_delta"}, "not_measured")
    elif case in ("order", "zero", "short"):
        stats = post.span_statistics
        changes: dict[str, dict[str, float]] = {
            "order": {"p50_seconds": 22.0},
            "zero": {"count": 0, "short_count": 0},
            "short": {"short_count": 3},
        }
        singing = stats["singing"].model_copy(update=changes[case])
        seg = seg.model_copy(
            update={"post_merge": post.model_copy(update={"span_statistics": stats | {"singing": singing}})}
        )
    else:
        updates: dict[str, dict[str, float | None | dict[str, payload.LabelSecondsFacts]]] = {
            "covered": {"covered_seconds": 23.0},
            "raw": {"raw_seconds": 38.0},
            "clipped": {"clipped_seconds": None},
            "duration": {"duration_seconds": 25.0},
            "pre": {"covered_seconds": 23.0},
            "multi": {"multi_label_seconds": 9.0},
            "label": {
                "labels": cov.labels | {"talk": cov.labels["talk"].model_copy(update={"clipped": 6.0})}
            },
            "tolerance": {"raw_seconds": 39.0 + 1e-7},
        }
        changed = post.model_copy(update={"coverage": cov.model_copy(update=updates[case])})
        seg = seg.model_copy(update={"pre_merge" if case == "pre" else "post_merge": changed})
        if case == "pre":
            gaps = {"seg.pre_merge": "inconsistent"}
        if case == "tolerance":
            gaps = {}
            values["seg_raw_s"] = 39.0 + 1e-7
    removed = {key for unit in payload.RECORD_UNITS if unit.name in gaps for key in unit.keys}
    _assert_metrics(
        live.model_copy(update={"segments": seg}),
        _SEG_PREFIXES,
        {k: v for k, v in values.items() if k not in removed},
        gaps,
    )


def test_segment_labels_match_the_db_enum() -> None:
    assert set(payload.SEGMENT_LABELS) == {label.value for label in SegmentLabel}
    assert payload.SEGMENT_LABELS == ("singing", "humming", "bgm", "talk")
    assert {f"seg_{label.value}_count" for label in SegmentLabel} <= _seg_values(live_full_facts()).keys()


_COUNTS = {
    "recognition.ranked": 1.0,
    "recognition.skipped.no_window": 0.0,
    "recognition.skipped.empty": 1.0,
    "recognition.skipped.failed": 0.0,
    "recognition.suggestions_saved": 3.0,
}
_WINDOW = {
    "recognition.window_seconds.p50": 2.0,
    "recognition.window_seconds.p95": 2.9,
    "recognition.window_seconds.max": 3.0,
    "recognition.window_seconds.sum": 4.0,
}
_LOAD = {"recognition.load_seconds": 4.0, "recognition.memory_mib_after_load": 1024.0}


@pytest.mark.parametrize(
    ("count", "window_metrics"),
    [
        (2, {"p50": 1.5, "p95": 1.95, "max": 2.0, "sum": 3.0}),
        (4, {"p50": 2.5, "p95": 3.85, "max": 4.0, "sum": 10.0}),
        (12, {"p50": 6.5, "p95": 11.45, "max": 12.0, "sum": 78.0}),
        (1, {}),
        (13, {}),
    ],
)
def test_recognition_window_accepts_one_to_six_windows_per_attempt(
    count: int, window_metrics: dict[str, float]
) -> None:
    live = live_full_facts()
    assert live.recognition is not None
    recognition = live.recognition.model_copy(
        update={"window_seconds": tuple(float(value) for value in range(count, 0, -1))}
    )
    _assert_metrics(
        live.model_copy(update={"recognition": recognition}),
        ("recognition.",),
        {
            "recognition.candidates": 2.0,
            **_COUNTS,
            **_LOAD,
            **{f"recognition.window_seconds.{key}": value for key, value in window_metrics.items()},
        },
        {} if window_metrics else {"recognition.window": "inconsistent"},
    )


def test_max_windows_per_track_matches_window_offsets() -> None:
    assert payload.MAX_WINDOWS_PER_TRACK == len(candidates.WINDOW_OFFSETS) == 6


def test_recognition_suggest_metrics() -> None:
    live = live_full_facts()
    rec = live.recognition
    assert rec is not None and rec.runtime is not None
    expected = {"recognition.candidates": 2.0, **_COUNTS, **_WINDOW, **_LOAD}
    _assert_metrics(live, ("recognition.",), expected, {})
    tags = payload.build_run_payload(live).record.tags
    assert tags["recognition.runtime_status"] == "ready"
    assert tags["recognition.failure"] == "none"
    runtime = rec.runtime.model_copy(update={"failure": "IsolatedRankerError"})
    failed = live.model_copy(update={"recognition": rec.model_copy(update={"runtime": runtime})})
    assert payload.build_run_payload(failed).record.tags["recognition.failure"] == "IsolatedRankerError"


def test_recognition_off_and_absent() -> None:
    live = live_full_facts()
    rec = live.recognition
    assert rec is not None
    off = payload.RecognitionFacts(mode="off", candidates=2, runtime=payload.RuntimeFacts(status="off"))
    disabled = live.model_copy(update={"recognition": off})
    inactive = ("recognition.counts", "recognition.window", *_LOAD)
    units = ("recognition.candidates", "recognition.runtime", *inactive)
    _assert_metrics(
        disabled, units, {"recognition.candidates": 2.0}, dict.fromkeys(inactive, "not_applicable")
    )
    assert payload.build_run_payload(disabled).record.tags["recognition.runtime_status"] == "off"
    for facts, reason in (
        (upload_failed_facts(), "not_measured"),
        (backfill_facts(), "not_recorded_at_analysis_time"),
    ):
        _assert_metrics(facts, (*units, *_COUNTS), {}, dict.fromkeys(units, reason))
        assert not any(k.startswith("recognition.") for k in payload.build_run_payload(facts).record.tags)
    empty = rec.model_copy(
        update={
            "ranked": 0,
            "skipped": {"no_window": 2, "empty": 0, "failed": 0},
            "suggestions_saved": 0,
            "window_seconds": (),
        }
    )
    _assert_metrics(
        live.model_copy(update={"recognition": empty}),
        ("recognition.",),
        {
            **dict.fromkeys(_COUNTS, 0.0),
            "recognition.skipped.no_window": 2.0,
            "recognition.candidates": 2.0,
            **_LOAD,
        },
        {"recognition.window": "no_values"},
    )


@pytest.mark.parametrize(
    ("field", "value", "unit"),
    [("candidates", 3, "counts"), ("suggestions_saved", 4, "counts"), ("window_seconds", (), "window")],
)
def test_recognition_inconsistent_counts(field: str, value: int | tuple[float, ...], unit: str) -> None:
    live = live_full_facts()
    assert live.recognition is not None
    rec = live.recognition.model_copy(update={field: value})
    valid = _WINDOW if unit == "counts" else _COUNTS
    _assert_metrics(
        live.model_copy(update={"recognition": rec}),
        ("recognition.",),
        {"recognition.candidates": float(rec.candidates), **valid, **_LOAD},
        {f"recognition.{unit}": "inconsistent"},
    )


@pytest.mark.parametrize("status", payload.RUNTIME_STATUSES)
def test_runtime_status_controls_load_metrics(status: str) -> None:
    live = live_full_facts()
    rec = live.recognition
    assert rec is not None and rec.runtime is not None
    units = ("recognition.runtime", *_LOAD)
    absent = live.model_copy(update={"recognition": rec.model_copy(update={"runtime": None})})
    _assert_metrics(absent, units, {}, dict.fromkeys(units, "not_measured"))
    for seconds, memory in ((4.0, 1073741824), (None, None), (4.0, None), (None, 1073741824)):
        runtime = rec.runtime.model_copy(
            update={"status": status, "load_seconds": seconds, "memory_bytes_after_load": memory}
        )
        facts = live.model_copy(update={"recognition": rec.model_copy(update={"runtime": runtime})})
        assert payload.build_run_payload(facts).record.tags["recognition.runtime_status"] == status
        if status in {"load_failed", "ready", "timed_out"}:
            expected = {k: _LOAD[k] for k, v in zip(_LOAD, (seconds, memory), strict=True) if v is not None}
            _assert_metrics(
                facts, units, expected, dict.fromkeys(_LOAD.keys() - expected.keys(), "not_measured")
            )
        else:
            _assert_metrics(facts, units, {}, dict.fromkeys(_LOAD, "not_applicable"))


def test_no_accuracy_metrics_without_verified_labels() -> None:
    forbidden = (
        "accuracy",
        "precision",
        "recall",
        "top1",
        "topk",
        "user_confirmed",
        "revision",
        "agreement",
        "none_rejection",
    )
    for facts in (live_full_facts(), upload_failed_facts(), backfill_facts()):
        record = payload.build_run_payload(facts).record
        assert record.tags["eval.status"] == "not_evaluable"
        assert record.tags["eval.reason"] == "no_verified_labels"
        keys = set(record.params) | {m.key for m in record.metrics}
        assert not any(token in key for key in keys for token in forbidden)
        assert ("recognition.ranked" in keys) == (facts.recognition is not None)


def test_payload_is_complete_and_deterministic() -> None:
    for factory in (live_full_facts, upload_failed_facts, backfill_facts):
        facts = factory()
        first = payload.build_run_payload(facts)
        second = payload.build_run_payload(facts)
        record = first.record
        payload.check_allowlist(first.opening_tags, record)
        assert first.model_dump_json() == second.model_dump_json()
        assert json.dumps(
            record.model_dump(mode="json"), sort_keys=True, separators=(",", ":")
        ) == json.dumps(second.record.model_dump(mode="json"), sort_keys=True, separators=(",", ":"))
        for mapping in (record.params, record.tags, first.missing):
            assert list(mapping) == sorted(mapping)
        keys = [metric.key for metric in record.metrics]
        assert keys == sorted(set(keys))
        assert all(metric.step == 0 for metric in record.metrics)
        gaps = {k.removeprefix("missing."): v for k, v in record.tags.items() if k.startswith("missing.")}
        assert first.missing == gaps
        assert record.tags["tracksync.missing_count"] == str(len(gaps))
        present = set(keys) | record.params.keys() | record.tags.keys()
        assert len(payload.RECORD_UNITS) == 49
        for unit in payload.RECORD_UNITS:
            assert present.intersection(unit.keys) == (set() if unit.name in gaps else set(unit.keys))
        if factory is live_full_facts:
            assert gaps == {"chunks.retries": "not_measured"}
            assert (len(record.params), len(keys), len(record.tags)) == (15, 126, 10)
        if factory is backfill_facts:
            assert len(gaps) == 33
            assert set(gaps) == (set(_LIVE_PARAMS) - {"classifier.model"}) | {
                "time.queue_seconds",
                "time.download_seconds",
                "time.extract_seconds",
                "time.segmenting_seconds",
                "time.finalize_seconds",
                "time.wall_seconds",
                "time.speed_x",
                "chunks.wall",
                "recovery.restarts",
                "chunks.retries",
                "resource",
                "seg.processed_unclassified",
                "seg.pre_merge",
                "recognition.runtime",
                "recognition.candidates",
                "recognition.counts",
                "recognition.window",
                "recognition.load_seconds",
                "recognition.memory_mib_after_load",
            }


@pytest.mark.parametrize(
    ("case", "message"),
    [
        ("extra_opening", "opening tags do not match the v1 allowlist"),
        ("missing_opening", "opening tags do not match the v1 allowlist"),
        ("param", "param key is not in the v1 allowlist"),
        ("tag", "tag key is not in the v1 allowlist"),
        ("metric", "metric key is not in the v1 allowlist"),
        ("duplicate", "metric key is not in the v1 allowlist"),
        ("partial", "record units must be complete"),
        ("both", "record units must be complete"),
        ("neither", "record units must be complete"),
        ("reason", "missing tags are malformed"),
        ("count", "missing tags are malformed"),
        ("long_tag", "record value exceeds 250 characters"),
        ("long_param", "record value exceeds 250 characters"),
    ],
)
def test_check_allowlist_rejects_records_outside_v1(case: str, message: str) -> None:
    run = payload.build_run_payload(live_full_facts())
    opening = run.opening_tags.copy()
    record = run.record.model_copy(deep=True)
    match case:
        case "extra_opening":
            opening["extra.opening"] = "PRIVATE-102"
        case "missing_opening":
            del opening["tracksync.env"]
        case "param":
            record.params["title.x"] = "PRIVATE-102"
        case "tag":
            record.tags["extra.tag"] = "PRIVATE-102"
        case "metric":
            record.metrics.append(record.metrics[0].model_copy(update={"key": "foo"}))
        case "duplicate":
            record.metrics.append(record.metrics[0])
        case "partial":
            del record.tags["recognition.failure"]
        case "both":
            record.tags["missing.device"] = "not_measured"
        case "neither":
            del record.tags["missing.chunks.retries"]
        case "reason":
            record.tags["missing.chunks.retries"] = "zero"
        case "count":
            record.tags["tracksync.missing_count"] = "2"
        case "long_tag":
            record.tags["eval.reason"] = "x" * 251
        case "long_param":
            record.params["device"] = "x" * 251
    with pytest.raises(payload.PayloadAllowlistError) as exc:
        payload.check_allowlist(opening, record)
    assert str(exc.value) == message


def test_payload_never_echoes_private_sentinels() -> None:
    for factory in (live_full_facts, upload_failed_facts, backfill_facts):
        run = payload.build_run_payload(factory())
        payload.check_allowlist(run.opening_tags, run.record)
        serialized = run.model_dump_json()
        for sentinel in ("PRIVATE-102", "example.invalid", "@example", "http"):
            assert sentinel not in serialized

    for value in ("PRIVATE-102", "x@example.invalid", "https://example.invalid/a"):
        for path in (
            "classifier.models",
            "recognition.model",
            "context.git_sha",
            "classifier.checkpoint_sha256",
            "recognition.catalog_sha256",
            "recognition.runtime.failure",
        ):
            data = live_full_facts().model_dump()
            node = data
            *parents, key = path.split(".")
            for parent in parents:
                node = node[parent]
            node[key] = (value,) if key == "models" else value
            with pytest.raises(ValidationError) as exc:
                payload.AnalysisFacts.model_validate(data)
            assert exc.value.errors()[0]["loc"][: len(parents) + 1] == (*parents, key)
