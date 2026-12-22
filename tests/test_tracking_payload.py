import ast
import re
from pathlib import Path

import pytest
from pydantic import BaseModel, ValidationError
from tracking_payload_fixtures import backfill_facts, live_full_facts, upload_failed_facts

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


def test_time_metrics_follow_stage_boundaries() -> None:
    live = live_full_facts()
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
