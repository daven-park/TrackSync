"""Validated analysis facts for tracking runs."""

from typing import Annotated, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, StrictFloat, StrictInt, model_validator

from setlister.tracking.outbox import Outcome, RunKind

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
    duration_seconds: StrictFloat | None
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
