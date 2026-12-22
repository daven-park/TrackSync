"""Validated analysis facts for tracking runs."""

import math
from datetime import UTC, datetime, timedelta
from enum import StrEnum
from itertools import pairwise
from statistics import fmean
from typing import Annotated, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, StrictFloat, StrictInt, model_validator

from setlister.tracking.outbox import Outcome, RecordMetric, RunKind, RunRecord

SEGMENT_LABELS: tuple[str, ...] = ("singing", "humming", "bgm", "talk")
_LABEL_ERROR = "segment labels must be exactly singing, humming, bgm, talk"

ModelId = Annotated[str, Field(pattern=r"^[a-z0-9][a-z0-9_\-]{0,31}@[a-z0-9_\-]{1,16}$")]
Hex64 = Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]
GitSha = Annotated[str, Field(pattern=r"^[0-9a-f]{7,40}$")]
ExceptionName = Annotated[str, Field(pattern=r"^[A-Z][A-Za-z0-9_]{0,63}$")]
Count = Annotated[StrictInt, Field(ge=0)]
Workers = Annotated[StrictInt, Field(ge=1)]
TopK = Annotated[StrictInt, Field(ge=1, le=5)]
NonNegativeFloat = Annotated[StrictFloat, Field(ge=0, allow_inf_nan=False)]
PositiveSeconds = Annotated[StrictFloat, Field(gt=0, allow_inf_nan=False)]
UnitFloat = Annotated[StrictFloat, Field(ge=0, le=1, allow_inf_nan=False)]


class _Facts(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class RunContext(_Facts):
    run_kind: RunKind
    platform: Literal["youtube", "upload"] | None
    git_sha: GitSha | None
    created_ms: Count  # sources.created_at
    registered_ms: Count  # 실시간: analysis_started 시각, 소급: CLI 실행 시각


class StageTimes(_Facts):  # 4절 측정 경계. 모두 None이 기본
    download_started_ms: Count | None = None
    extract_started_ms: Count | None = None
    segmenting_started_ms: Count | None = None
    finalize_started_ms: Count | None = None


class ClassifierFacts(_Facts):
    models: tuple[ModelId, ...]  # segments.model 고유값. 0~4개, 중복 없음(순서 무관)
    is_stub: bool
    checkpoint_sha256: Hex64 | None = None
    threshold_singing: UnitFloat | None = None
    threshold_speech: UnitFloat | None = None
    smooth_seconds: NonNegativeFloat | None = None
    merge_gap_seconds: NonNegativeFloat | None = None
    min_candidate_seconds: NonNegativeFloat | None = None
    chunk_seconds: PositiveSeconds | None = None  # > 0
    chunk_overlap_seconds: NonNegativeFloat | None = None
    chunk_workers: Workers | None = None  # >= 1
    device: Literal["cpu", "cuda"] | None = None

    @model_validator(mode="after")
    def check_models(self) -> Self:
        if len(self.models) > 4 or len(set(self.models)) != len(self.models):
            raise ValueError("classifier models must be at most 4 distinct ids")
        return self


class ChunkFacts(_Facts):
    total: Count
    done: Count
    failed: Count  # done + failed <= total
    wall_seconds: tuple[NonNegativeFloat, ...] | None = None  # 청크별 제출→결과 시간
    recovery_restarts: Count | None = None

    @model_validator(mode="after")
    def check_counts(self) -> Self:
        if self.done + self.failed > self.total:
            raise ValueError("chunk counts exceed the total")
        return self


class TrackFacts(_Facts):
    candidates: Count  # method=segment, kind=song 행 수
    auto_titled: Count  # method=embedding 행 수
    with_suggestions: Count
    suggestions_total: Count
    candidate_scores: tuple[UnitFloat | None, ...]  # 후보 트랙 confidence


class ResourceFacts(_Facts):
    children_cpu_seconds: NonNegativeFloat
    children_max_rss_mib: NonNegativeFloat


# --- 092 이름 그대로 (D 정의 재사용, 계산하지 않음) ---
class LabelSecondsFacts(_Facts):  # 092 LabelSeconds
    raw: NonNegativeFloat
    clipped: NonNegativeFloat | None
    union: NonNegativeFloat | None
    exclusive: NonNegativeFloat | None


class CoverageFacts(_Facts):  # 092 SegmentCoverage, 필드 이름·의미 동일
    duration_seconds: NonNegativeFloat | None
    raw_seconds: NonNegativeFloat
    clipped_seconds: NonNegativeFloat | None
    out_of_range_seconds: NonNegativeFloat | None
    covered_seconds: NonNegativeFloat | None
    unclassified_seconds: NonNegativeFloat | None
    multi_label_seconds: NonNegativeFloat | None
    same_label_duplicate_seconds: NonNegativeFloat | None
    cross_label_duplicate_seconds: NonNegativeFloat | None
    duplicate_excess_seconds: NonNegativeFloat | None
    labels: dict[str, LabelSecondsFacts]  # 키는 정확히 SEGMENT_LABELS 4개

    @model_validator(mode="after")
    def check_labels(self) -> Self:
        if self.labels.keys() != set(SEGMENT_LABELS):
            raise ValueError(_LABEL_ERROR)
        return self


class SpanStatsFacts(_Facts):  # 092 LabelSpanStats
    count: Count
    p5_seconds: NonNegativeFloat | None
    p50_seconds: NonNegativeFloat | None
    p95_seconds: NonNegativeFloat | None
    short_count: Count


class LoudnessFacts(_Facts):  # 092 LoudnessAlignment
    expected: Count | None
    actual: Count | None
    delta: StrictInt | None  # 음수 허용(유일한 예외)


class SegmentMeasurement(_Facts):
    coverage: CoverageFacts
    span_statistics: dict[str, SpanStatsFacts]  # 키는 정확히 SEGMENT_LABELS 4개

    @model_validator(mode="after")
    def check_labels(self) -> Self:
        if self.span_statistics.keys() != set(SEGMENT_LABELS):
            raise ValueError(_LABEL_ERROR)
        return self


class SegmentFacts(_Facts):
    post_merge: SegmentMeasurement
    pre_merge: SegmentMeasurement | None = None
    loudness: LoudnessFacts
    failed_chunk_seconds: NonNegativeFloat | None = None  # 096 failed_only_seconds 정의
    processed_unclassified_seconds: NonNegativeFloat | None = None  # 089 9절 정의


# --- E 093·095 대응 ---
RUNTIME_STATUSES = (
    "off",
    "rights_unconfirmed",
    "bundle_missing",
    "pending",
    "bundle_invalid",
    "load_failed",
    "ready",
    "timed_out",
)


class RuntimeFacts(_Facts):  # 095 RuntimeReport
    status: Literal[
        "off",
        "rights_unconfirmed",
        "bundle_missing",
        "pending",
        "bundle_invalid",
        "load_failed",
        "ready",
        "timed_out",
    ]
    load_seconds: NonNegativeFloat | None = None
    memory_bytes_after_load: Count | None = None
    failure: ExceptionName | None = None


class RecognitionFacts(_Facts):  # 093 RecognitionStats + 정책
    mode: Literal["off", "suggest"]
    candidates: Count
    model: ModelId | None = None
    top_k: TopK | None = None  # 1~5
    catalog_sha256: Hex64 | None = None
    ranked: Count | None = None
    skipped: dict[Literal["no_window", "empty", "failed"], Count] | None = None  # 있으면 세 키 모두
    suggestions_saved: Count | None = None
    window_seconds: tuple[NonNegativeFloat, ...] | None = None
    runtime: RuntimeFacts | None = None

    @model_validator(mode="after")
    def check_results(self) -> Self:
        if self.skipped is not None and self.skipped.keys() != {"no_window", "empty", "failed"}:
            raise ValueError("recognition skipped must have no_window, empty, failed")
        results = (
            self.model,
            self.top_k,
            self.ranked,
            self.skipped,
            self.suggestions_saved,
            self.window_seconds,
        )
        if self.mode == "off":
            if any(value is not None for value in (*results, self.catalog_sha256)):
                raise ValueError("recognition off must not carry suggest results")
        elif None in results:
            raise ValueError("recognition suggest must carry its results")
        return self


class AnalysisFacts(_Facts):
    context: RunContext
    outcome: Outcome
    terminal_ms: Count  # 실시간: 종료 상태 커밋 시각, 소급: sources.updated_at
    as_of_ms: Count  # tracks.*·suggestions.*를 읽은 시각
    duration_seconds: StrictFloat | None  # sources.duration_seconds 원값(비유한·음수도 받는다 → 결측 판정)
    stages: StageTimes
    classifier: ClassifierFacts
    chunks: ChunkFacts
    tracks: TrackFacts
    loudness_values: Count | None  # 저장된 1초 음량 개수, 행 없음 None
    resource: ResourceFacts | None
    resource_supported: bool  # Linux RUSAGE_CHILDREN 가능 여부
    segments: SegmentFacts
    recognition: RecognitionFacts | None

    @model_validator(mode="after")
    def check_measurements(self) -> Self:
        if self.context.run_kind == RunKind.BACKFILL and (
            self.stages != StageTimes()
            or self.chunks.wall_seconds is not None
            or self.chunks.recovery_restarts is not None
            or self.resource is not None
            or self.segments.pre_merge is not None
            or self.recognition is not None
            or self.classifier.model_dump(exclude={"models", "is_stub"}, exclude_none=True)
        ):
            raise ValueError("backfill facts must not carry live measurements")
        if self.context.platform == "upload" and self.stages.download_started_ms is not None:
            raise ValueError("upload analyses have no download stage")
        return self


SCHEMA_VERSION = "1"
SEGMENT_COVERAGE_SCHEMA = "1"
TRACKING_ENV = "dev"
MISSING_TAG_PREFIX = "missing."


class MissingReason(StrEnum):
    NOT_RECORDED_AT_ANALYSIS_TIME = "not_recorded_at_analysis_time"  # 소급: 그때 측정·저장하지 않음
    NOT_MEASURED = "not_measured"  # 실시간: 계측하지 않음(사실이 None)
    NOT_APPLICABLE = "not_applicable"  # 이 분석에 해당 없음(업로드의 다운로드, 인식 OFF의 집계)
    NOT_REACHED = "not_reached"  # 실패로 그 단계에 이르지 못함
    UNAVAILABLE_ON_PLATFORM = "unavailable_on_platform"  # Linux 밖 자원 사용량
    DURATION_MISSING = "duration_missing"  # 영상 길이 D가 None·0 이하·비유한(092 1절)
    EMPTY_DENOMINATOR = "empty_denominator"  # 분모 0(배속의 wall 0)
    NO_VALUES = "no_values"  # 통계를 낼 값이 0개
    CLASSIFIER_STUB = "classifier_stub"  # 분류기가 stub(089 9절)
    INCONSISTENT = "inconsistent"  # 교차 검사 위반(092 항등식, 093 불변식, 시각 순서)


class UnitKind(StrEnum):
    PARAM = "param"
    TAG = "tag"
    METRIC = "metric"


class RecordUnit(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")
    name: str
    kind: UnitKind
    keys: tuple[str, ...]


_PARAM_NAMES = (
    "classifier.model",
    "classifier.checkpoint_sha256",
    "threshold.singing",
    "threshold.speech",
    "smooth_seconds",
    "merge_gap_seconds",
    "min_candidate_seconds",
    "chunk_seconds",
    "chunk_overlap_seconds",
    "chunk_workers",
    "device",
    "recognition.mode",
    "recognition.model",
    "recognition.top_k",
    "catalog",
)
_SEG_RAW = ("seg_raw_s", *(f"seg_{label}_raw_s" for label in SEGMENT_LABELS))
_SEG_RANGE = (
    "seg_duration_s",
    "seg_clipped_s",
    "seg_out_of_range_s",
    "seg_covered_s",
    "seg_unclassified_s",
    "seg_multi_label_s",
    "seg_dup_same_s",
    "seg_dup_cross_s",
    "seg_dup_excess_s",
    *(
        f"seg_{label}_{suffix}"
        for label in SEGMENT_LABELS
        for suffix in ("clipped_s", "union_s", "exclusive_s", "exclusive_ratio")
    ),
)
_SEG_COUNT = (*(f"seg_{label}_count" for label in SEGMENT_LABELS), "seg_singing_short_count")


def _metric(name: str, *keys: str) -> RecordUnit:
    return RecordUnit(name=name, kind=UnitKind.METRIC, keys=keys or (name,))


RECORD_UNITS: tuple[RecordUnit, ...] = (
    *(RecordUnit(name=name, kind=UnitKind.PARAM, keys=(name,)) for name in _PARAM_NAMES),
    RecordUnit(
        name="recognition.runtime",
        kind=UnitKind.TAG,
        keys=("recognition.runtime_status", "recognition.failure"),
    ),
    _metric("media.duration_seconds"),
    _metric("time.queue_seconds"),
    _metric("time.download_seconds"),
    _metric("time.extract_seconds"),
    _metric("time.segmenting_seconds"),
    _metric("time.finalize_seconds"),
    _metric("time.wall_seconds"),
    _metric("time.speed_x"),
    _metric("chunks.counts", "chunks.total", "chunks.done", "chunks.failed", "chunks.other"),
    _metric("chunks.wall", "chunks.wall_seconds_p50", "chunks.wall_seconds_p95", "chunks.wall_seconds_max"),
    _metric("recovery.restarts"),
    _metric("chunks.retries"),
    _metric(
        "tracks", "tracks.candidates", "tracks.auto_titled", "tracks.with_suggestions", "suggestions.total"
    ),
    _metric("score.singing.counts", "score.singing.count", "score.singing.null_count"),
    _metric(
        "score.singing.stats",
        "score.singing.min",
        "score.singing.p50",
        "score.singing.mean",
        "score.singing.max",
    ),
    _metric("loudness.values"),
    _metric("resource", "resource.children_cpu_seconds", "resource.children_max_rss_mib"),
    _metric("seg.raw", *_SEG_RAW),
    _metric("seg.range", *_SEG_RANGE),
    _metric("seg.count", *_SEG_COUNT),
    *(
        _metric(f"seg.len.{label}", *(f"seg_{label}_{p}_len_s" for p in ("p5", "p50", "p95")))
        for label in SEGMENT_LABELS
    ),
    _metric("seg.loudness_delta", "seg_loudness_delta"),
    _metric("seg.failed_chunk", "seg_failed_chunk_s"),
    _metric("seg.processed_unclassified", "seg_processed_unclassified_s"),
    _metric("seg.pre_merge", *("pre_" + key for key in _SEG_RAW + _SEG_RANGE + _SEG_COUNT)),
    _metric("recognition.candidates"),
    _metric(
        "recognition.counts",
        "recognition.ranked",
        "recognition.skipped.no_window",
        "recognition.skipped.empty",
        "recognition.skipped.failed",
        "recognition.suggestions_saved",
    ),
    _metric(
        "recognition.window", *(f"recognition.window_seconds.{stat}" for stat in ("p50", "p95", "max", "sum"))
    ),
    _metric("recognition.load_seconds"),
    _metric("recognition.memory_mib_after_load"),
)


def _unit_keys(kind: UnitKind) -> frozenset[str]:
    return frozenset(key for unit in RECORD_UNITS if unit.kind == kind for key in unit.keys)


PARAM_KEYS = _unit_keys(UnitKind.PARAM)
METRIC_KEYS = _unit_keys(UnitKind.METRIC)
OPENING_TAG_KEYS = frozenset(
    {
        "tracksync.schema_version",
        "tracksync.run_kind",
        "tracksync.env",
        "tracksync.analysis_created_at",
        "tracksync.registered_at",
        "tracksync.git_sha",
        "tracksync.platform",
    }
)
TERMINAL_TAG_KEYS = frozenset(
    {
        "tracksync.analysis_terminal_at",
        "tracksync.terminal_at_source",
        "tracks.as_of",
        "segment_coverage.schema",
        "eval.status",
        "eval.reason",
        "tracksync.missing_count",
        *_unit_keys(UnitKind.TAG),
        *(MISSING_TAG_PREFIX + unit.name for unit in RECORD_UNITS),
    }
)


class RunPayload(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")
    opening_tags: dict[str, str]
    outcome: Outcome
    end_time_ms: int
    record: RunRecord
    missing: dict[str, MissingReason]


def iso_ms(ms: int) -> str:
    return (datetime(1970, 1, 1, tzinfo=UTC) + timedelta(milliseconds=ms)).isoformat(timespec="milliseconds")


def build_opening_tags(context: RunContext) -> dict[str, str]:
    return {
        "tracksync.analysis_created_at": iso_ms(context.created_ms),
        "tracksync.env": TRACKING_ENV,
        "tracksync.git_sha": context.git_sha or "unknown",
        "tracksync.platform": context.platform or "unknown",
        "tracksync.registered_at": iso_ms(context.registered_ms),
        "tracksync.run_kind": context.run_kind.value,
        "tracksync.schema_version": SCHEMA_VERSION,
    }


def _missing_reason(facts: AnalysisFacts, name: str, value: str | int | float | None) -> MissingReason | None:
    if (
        name in {"recognition.model", "recognition.top_k", "catalog"}
        and facts.recognition is not None
        and facts.recognition.mode == "off"
    ):
        return MissingReason.NOT_APPLICABLE
    if facts.context.run_kind == RunKind.BACKFILL and name != "classifier.model":
        return MissingReason.NOT_RECORDED_AT_ANALYSIS_TIME
    if value is None:
        return MissingReason.NOT_MEASURED
    if name == "classifier.model" and not facts.classifier.models:
        return MissingReason.NO_VALUES
    return None


_STAGE_KEYS = (
    "time.download_seconds",
    "time.extract_seconds",
    "time.segmenting_seconds",
    "time.finalize_seconds",
)
_TIME_KEYS = ("time.queue_seconds", *_STAGE_KEYS, "time.wall_seconds", "time.speed_x")


def _time_metrics(facts: AnalysisFacts, missing: dict[str, MissingReason]) -> dict[str, float]:
    metrics: dict[str, float] = {}
    duration = facts.duration_seconds
    if duration is None or not math.isfinite(duration) or duration <= 0:
        missing["media.duration_seconds"] = MissingReason.DURATION_MISSING
        duration = None
    else:
        metrics["media.duration_seconds"] = duration

    stages = facts.stages
    keys: tuple[str, ...] = _STAGE_KEYS
    times: tuple[int | None, ...] = (
        stages.download_started_ms,
        stages.extract_started_ms,
        stages.segmenting_started_ms,
        stages.finalize_started_ms,
    )
    upload = facts.context.platform == "upload"
    if upload:
        keys = keys[1:]
        times = times[1:]
    starts = [t for t in times if t is not None]
    created, end = facts.context.created_ms, facts.terminal_ms
    if facts.context.run_kind == RunKind.BACKFILL:
        missing.update(dict.fromkeys(_TIME_KEYS, MissingReason.NOT_RECORDED_AT_ANALYSIS_TIME))
        if upload:
            missing["time.download_seconds"] = MissingReason.NOT_APPLICABLE
    elif not starts:
        missing.update(dict.fromkeys(_TIME_KEYS, MissingReason.NOT_MEASURED))
    elif None in times[: len(starts)] or any(a > b for a, b in pairwise([created, *starts, end])):
        missing.update(dict.fromkeys(_TIME_KEYS, MissingReason.INCONSISTENT))
    else:
        if upload:
            missing["time.download_seconds"] = MissingReason.NOT_APPLICABLE
        metrics["time.queue_seconds"] = (starts[0] - created) / 1000
        for key, (a, b) in zip(keys, pairwise([*starts, end]), strict=False):
            metrics[key] = (b - a) / 1000
        missing.update(dict.fromkeys(keys[len(starts) :], MissingReason.NOT_REACHED))
        wall = (end - starts[0]) / 1000
        metrics["time.wall_seconds"] = wall
        if duration is None:
            missing["time.speed_x"] = MissingReason.DURATION_MISSING
        elif wall == 0:
            missing["time.speed_x"] = MissingReason.EMPTY_DENOMINATOR
        else:
            metrics["time.speed_x"] = duration / wall
    return metrics


def _percentile(ordered: list[float], p: int) -> float:
    position = p / 100 * (len(ordered) - 1)
    left = math.floor(position)
    return ordered[left] + (ordered[math.ceil(position)] - ordered[left]) * (position - left)


def _analysis_metrics(facts: AnalysisFacts, missing: dict[str, MissingReason]) -> dict[str, float]:
    metrics = _time_metrics(facts, missing)
    chunks, tracks = facts.chunks, facts.tracks
    scores = tracks.candidate_scores
    metrics.update(
        {
            "chunks.total": float(chunks.total),
            "chunks.done": float(chunks.done),
            "chunks.failed": float(chunks.failed),
            "chunks.other": float(chunks.total - chunks.done - chunks.failed),
            "tracks.candidates": float(tracks.candidates),
            "tracks.auto_titled": float(tracks.auto_titled),
            "tracks.with_suggestions": float(tracks.with_suggestions),
            "suggestions.total": float(tracks.suggestions_total),
            "score.singing.count": float(len(scores)),
            "score.singing.null_count": float(scores.count(None)),
        }
    )
    valid = sorted(s for s in scores if s is not None)
    if len(scores) != tracks.candidates:
        missing["score.singing.stats"] = MissingReason.INCONSISTENT
    elif not valid:
        missing["score.singing.stats"] = MissingReason.NO_VALUES
    else:
        metrics["score.singing.min"] = valid[0]
        metrics["score.singing.p50"] = _percentile(valid, 50)
        metrics["score.singing.mean"] = fmean(valid)
        metrics["score.singing.max"] = valid[-1]
    if facts.loudness_values is None:
        missing["loudness.values"] = MissingReason.NO_VALUES
    else:
        metrics["loudness.values"] = float(facts.loudness_values)

    if facts.context.run_kind == RunKind.BACKFILL:
        missing.update(
            dict.fromkeys(
                ("chunks.retries", "chunks.wall", "recovery.restarts", "resource"),
                MissingReason.NOT_RECORDED_AT_ANALYSIS_TIME,
            )
        )
        return metrics
    missing["chunks.retries"] = MissingReason.NOT_MEASURED
    if chunks.wall_seconds is None:
        missing["chunks.wall"] = MissingReason.NOT_MEASURED
    elif not chunks.wall_seconds:
        missing["chunks.wall"] = MissingReason.NO_VALUES
    else:
        walls = sorted(chunks.wall_seconds)
        metrics["chunks.wall_seconds_p50"] = _percentile(walls, 50)
        metrics["chunks.wall_seconds_p95"] = _percentile(walls, 95)
        metrics["chunks.wall_seconds_max"] = walls[-1]
    if chunks.recovery_restarts is None:
        missing["recovery.restarts"] = MissingReason.NOT_MEASURED
    else:
        metrics["recovery.restarts"] = float(chunks.recovery_restarts)
    if not facts.resource_supported:
        missing["resource"] = MissingReason.UNAVAILABLE_ON_PLATFORM
    elif facts.resource is None:
        missing["resource"] = MissingReason.NOT_MEASURED
    else:
        metrics["resource.children_cpu_seconds"] = facts.resource.children_cpu_seconds
        metrics["resource.children_max_rss_mib"] = facts.resource.children_max_rss_mib
    return metrics


def build_run_payload(facts: AnalysisFacts) -> RunPayload:
    classifier = facts.classifier
    rec = facts.recognition
    values: dict[str, str | int | float | None] = {
        "classifier.model": "+".join(sorted(classifier.models)),
        "classifier.checkpoint_sha256": classifier.checkpoint_sha256,
        "threshold.singing": classifier.threshold_singing,
        "threshold.speech": classifier.threshold_speech,
        "smooth_seconds": classifier.smooth_seconds,
        "merge_gap_seconds": classifier.merge_gap_seconds,
        "min_candidate_seconds": classifier.min_candidate_seconds,
        "chunk_seconds": classifier.chunk_seconds,
        "chunk_overlap_seconds": classifier.chunk_overlap_seconds,
        "chunk_workers": classifier.chunk_workers,
        "device": classifier.device,
        "recognition.mode": rec.mode if rec else None,
        "recognition.model": rec.model if rec else None,
        "recognition.top_k": rec.top_k if rec else None,
        "catalog": rec.catalog_sha256 if rec else None,
    }
    params: dict[str, str] = {}
    missing: dict[str, MissingReason] = {}
    for name, value in sorted(values.items()):
        reason = _missing_reason(facts, name, value)
        if reason is not None:
            missing[name] = reason
        else:
            params[name] = repr(float(value)) if isinstance(value, float) else str(value)
    metrics = _analysis_metrics(facts, missing)
    tags = {
        "tracksync.analysis_terminal_at": iso_ms(facts.terminal_ms),
        "tracksync.terminal_at_source": "commit"
        if facts.context.run_kind == RunKind.LIVE
        else "sources.updated_at",
        "tracks.as_of": iso_ms(facts.as_of_ms),
        "segment_coverage.schema": SEGMENT_COVERAGE_SCHEMA,
        "eval.status": "not_evaluable",
        "eval.reason": "no_verified_labels",
        "tracksync.missing_count": str(len(missing)),
        **{MISSING_TAG_PREFIX + name: reason.value for name, reason in missing.items()},
    }
    return RunPayload(
        opening_tags=build_opening_tags(facts.context),
        outcome=facts.outcome,
        end_time_ms=facts.terminal_ms,
        record=RunRecord(
            params=params,
            tags=dict(sorted(tags.items())),
            metrics=[RecordMetric(key=key, value=value) for key, value in sorted(metrics.items())],
        ),
        missing=dict(sorted(missing.items())),
    )
