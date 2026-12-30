# 102 계약

1~9절은 **확정**이며 T1~T7의 기준이다. 10절은 후속 연동 기록으로 이 스펙의 완료 조건이 아니다.
값·이름·문구·시그니처는 구현에서 그대로 복사한다.

## 1. 모듈 배치와 의존 규칙

| 파일 | 책임 | 태스크 |
|---|---|---|
| `src/setlister/tracking/payload.py` (새 파일) | 사실 모델, 기록 단위·허용 목록, 결측 규칙, `build_opening_tags`·`build_run_payload`·`check_allowlist` | T1~T6 |
| `tests/tracking_payload_fixtures.py` (새 테스트 도우미) | 합성 사실 `live_full_facts()`·`upload_failed_facts()`·`backfill_facts()` (9절) | T1 |
| `tests/test_tracking_payload.py` | unit | T1~T6 |
| `tests/test_tracking_payload_outbox.py` | integration(임시 디렉터리 실제 outbox 파일) | T7 |

- `payload.py`가 import하는 것: 표준 라이브러리(`math`, `re`, `datetime`, `enum`, `collections.abc`, `typing`), pydantic, 같은 패키지 `setlister.tracking.outbox`의 공개 이름
  `Outcome`·`RunKind`·`RunRecord`·`RecordMetric`. **그 밖의 `setlister.*`는 import하지 않는다**(`db`·`ingest`·`segmentation`·`recognition`·`api`·`tracklist`, 같은 패키지의 `rest`·`sender`·`lifecycle`·`recorder`).
  D·E 모듈은 A 브랜치에 없으므로 이름도 문자열로도 참조하지 않는다. T1 테스트가 `ast`로 import 목록을 확인한다.
- `outbox.py`·`sender.py`·`recorder.py`·`lifecycle.py`·`rest.py`·`batch.py`·`keys.py`·`config.py`와 그 테스트, `tests/test_architecture.py`, `tests/conftest.py`는 **수정하지 않는다**.
  `pipeline.py`·`resume.py`·`orchestrator.py`·`api/main.py`·`db/models.py`도 열지 않는다. 새 의존성·락파일 변경 없음.
- 시계·난수·환경 변수·파일·네트워크를 읽지 않는다. 모든 시각은 사실 안의 **UTC epoch 밀리초 정수**(`*_ms`)다.
- `Any`·맨 컬렉션·`# type: ignore` 금지. 구현이 하나뿐인 Protocol·추상 클래스를 만들지 않는다. 모든 모델은 `ConfigDict(frozen=True, extra="forbid")`.

## 2. 기록 단위·결측 이유·허용 목록 (T2)

```python
SCHEMA_VERSION = "1"
SEGMENT_COVERAGE_SCHEMA = "1"
TRACKING_ENV = "dev"
SEGMENT_LABELS: tuple[str, ...] = ("singing", "humming", "bgm", "talk")  # 092 EXCLUSIVE_PRIORITY 순서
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


class RecordUnit(BaseModel):  # frozen, extra forbid
    name: str
    kind: UnitKind
    keys: tuple[str, ...]


RECORD_UNITS: tuple[RecordUnit, ...]  # 아래 표 순서 그대로
PARAM_KEYS: frozenset[str]  # PARAM 단위 키 합집합 (15개)
OPENING_TAG_KEYS: frozenset[str]  # 4절 시작 태그 (7개)
TERMINAL_TAG_KEYS: frozenset[
    str
]  # 4절 종료 고정 태그 7개 + TAG 단위 키 2개 + 모든 단위의 "missing.<name>" 49개
METRIC_KEYS: frozenset[str]  # METRIC 단위 키 합집합 (127개)
```

**완전성 규칙(R5).** `RECORD_UNITS`의 각 단위는 결과에서 정확히 하나로 나타난다.
(a) 그 단위의 키가 **모두** 있고 `missing.<name>` 태그가 없다, 또는 (b) 키가 **하나도** 없고 태그 `missing.<name>` = `MissingReason` 값 하나가 있다.
단위의 일부 키만 있는 경우는 없다. 결측 태그 수의 상한은 단위 수(49)다.

**단위 표** — `<l>`은 `SEGMENT_LABELS` 순서로 펼친다. 키 순서는 표 순서다.

| # | 이름 | 종류 | 키 |
|---|---|---|---|
| 1 | `classifier.model` | param | 같음 |
| 2 | `classifier.checkpoint_sha256` | param | 같음 |
| 3 | `threshold.singing` | param | 같음 |
| 4 | `threshold.speech` | param | 같음 |
| 5 | `smooth_seconds` | param | 같음 |
| 6 | `merge_gap_seconds` | param | 같음 |
| 7 | `min_candidate_seconds` | param | 같음 |
| 8 | `chunk_seconds` | param | 같음 |
| 9 | `chunk_overlap_seconds` | param | 같음 |
| 10 | `chunk_workers` | param | 같음 |
| 11 | `device` | param | 같음 |
| 12 | `recognition.mode` | param | 같음 |
| 13 | `recognition.model` | param | 같음 |
| 14 | `recognition.top_k` | param | 같음 |
| 15 | `catalog` | param | 같음 |
| 16 | `recognition.runtime` | tag | `recognition.runtime_status`, `recognition.failure` |
| 17 | `media.duration_seconds` | metric | 같음 |
| 18 | `time.queue_seconds` | metric | 같음 |
| 19 | `time.download_seconds` | metric | 같음 |
| 20 | `time.extract_seconds` | metric | 같음 |
| 21 | `time.segmenting_seconds` | metric | 같음 |
| 22 | `time.finalize_seconds` | metric | 같음 |
| 23 | `time.wall_seconds` | metric | 같음 |
| 24 | `time.speed_x` | metric | 같음 |
| 25 | `chunks.counts` | metric | `chunks.total`, `chunks.done`, `chunks.failed`, `chunks.other` |
| 26 | `chunks.wall` | metric | `chunks.wall_seconds_p50`, `chunks.wall_seconds_p95`, `chunks.wall_seconds_max` |
| 27 | `recovery.restarts` | metric | 같음 |
| 28 | `chunks.retries` | metric | 같음 |
| 29 | `tracks` | metric | `tracks.candidates`, `tracks.auto_titled`, `tracks.with_suggestions`, `suggestions.total` |
| 30 | `score.singing.counts` | metric | `score.singing.count`, `score.singing.null_count` |
| 31 | `score.singing.stats` | metric | `score.singing.min`, `score.singing.p50`, `score.singing.mean`, `score.singing.max` |
| 32 | `loudness.values` | metric | 같음 |
| 33 | `resource` | metric | `resource.children_cpu_seconds`, `resource.children_max_rss_mib` |
| 34 | `seg.raw` | metric | `seg_raw_s`, `seg_<l>_raw_s` (5) |
| 35 | `seg.range` | metric | `seg_duration_s`, `seg_clipped_s`, `seg_out_of_range_s`, `seg_covered_s`, `seg_unclassified_s`, `seg_multi_label_s`, `seg_dup_same_s`, `seg_dup_cross_s`, `seg_dup_excess_s`, 라벨마다 `seg_<l>_clipped_s`, `seg_<l>_union_s`, `seg_<l>_exclusive_s`, `seg_<l>_exclusive_ratio` (25) |
| 36 | `seg.count` | metric | `seg_<l>_count` (4), `seg_singing_short_count` (5) |
| 37~40 | `seg.len.<l>` | metric | `seg_<l>_p5_len_s`, `seg_<l>_p50_len_s`, `seg_<l>_p95_len_s` |
| 41 | `seg.loudness_delta` | metric | `seg_loudness_delta` |
| 42 | `seg.failed_chunk` | metric | `seg_failed_chunk_s` |
| 43 | `seg.processed_unclassified` | metric | `seg_processed_unclassified_s` |
| 44 | `seg.pre_merge` | metric | `"pre_" +` 34·35·36번 키 (35) |
| 45 | `recognition.candidates` | metric | 같음 |
| 46 | `recognition.counts` | metric | `recognition.ranked`, `recognition.skipped.no_window`, `recognition.skipped.empty`, `recognition.skipped.failed`, `recognition.suggestions_saved` |
| 47 | `recognition.window` | metric | `recognition.window_seconds.p50`, `.p95`, `.max`, `.sum` (접두사 `recognition.window_seconds`) |
| 48 | `recognition.load_seconds` | metric | 같음 |
| 49 | `recognition.memory_mib_after_load` | metric | 같음 |

모든 키는 099 3절 키 형식·금지 토큰 검사를 통과한다(T2 테스트가 `FORBIDDEN_KEY_TOKENS`로 확인).

**결측 이유 결정 순서.** 단위마다 아래를 위에서부터 보고 **처음 맞는 이유 하나**를 쓴다. 단위별 해당 여부는 5~7절 표의 "결측" 열이다.

1. `classifier_stub` — seg 단위(34~44)이고 `classifier.is_stub`.
2. `not_applicable` — 그 분석에 해당하지 않는 단위.
3. `not_recorded_at_analysis_time` — `run_kind=backfill`이고 그 단위가 "실시간만"이다.
4. `duration_missing` — 그 단위가 D를 쓰는데 D가 결측이다.
5. `inconsistent` — 그 단위의 교차 검사 위반.
6. 입력 사실이 `None` — 실시간 `not_measured`, 소급 `not_recorded_at_analysis_time`.
7. 단위별 계산 불가 — `not_reached`·`no_values`·`empty_denominator`·`unavailable_on_platform`(표에 적힌 것).

## 3. 사실 모델 (T1)

**형식**(자유 문자열은 이것만 받는다, 어기면 `ValidationError`)

| 이름 | 규칙 | 쓰는 곳 |
|---|---|---|
| `ModelId` | `^[a-z0-9][a-z0-9_\-]{0,31}@[a-z0-9_\-]{1,16}$` (점·`/`·`:`·대문자 없음 → 099 URL·이메일 모양에 걸릴 수 없다) | 분류기 모델, 인식 모델 |
| `Hex64` | `^[0-9a-f]{64}$` | 체크포인트·카탈로그 SHA-256 |
| `GitSha` | `^[0-9a-f]{7,40}$` (089 2절과 같음) | Git SHA |
| `ExceptionName` | `^[A-Z][A-Za-z0-9_]{0,63}$` | 인식 실패 클래스 이름 |

**수 타입** — `bool`은 int·float 어디에도 받지 않는다. 별도 표시가 없으면 int는 `>= 0`, float는 유한하고 `>= 0`.
`UnitFloat`는 유한하고 `0 <= x <= 1`. 시각 `*_ms`는 `>= 0` int.

```python
class RunContext(BaseModel):
    run_kind: RunKind
    platform: Literal["youtube", "upload"] | None
    git_sha: GitSha | None
    created_ms: int  # sources.created_at
    registered_ms: int  # 실시간: analysis_started 시각, 소급: CLI 실행 시각


class StageTimes(BaseModel):  # 4절 측정 경계. 모두 None이 기본
    download_started_ms: int | None = None
    extract_started_ms: int | None = None
    segmenting_started_ms: int | None = None
    finalize_started_ms: int | None = None


class ClassifierFacts(BaseModel):
    models: tuple[ModelId, ...]  # segments.model 고유값. 0~4개, 중복 없음(순서 무관)
    is_stub: bool
    checkpoint_sha256: Hex64 | None = None
    threshold_singing: UnitFloat | None = None
    threshold_speech: UnitFloat | None = None
    smooth_seconds: float | None = None
    merge_gap_seconds: float | None = None
    min_candidate_seconds: float | None = None
    chunk_seconds: float | None = None  # > 0
    chunk_overlap_seconds: float | None = None
    chunk_workers: int | None = None  # >= 1
    device: Literal["cpu", "cuda"] | None = None


class ChunkFacts(BaseModel):
    total: int
    done: int
    failed: int  # done + failed <= total
    wall_seconds: tuple[float, ...] | None = None  # 청크별 제출→결과 시간
    recovery_restarts: int | None = None


class TrackFacts(BaseModel):
    candidates: int  # method=segment, kind=song 행 수
    auto_titled: int  # method=embedding 행 수
    with_suggestions: int
    suggestions_total: int
    candidate_scores: tuple[UnitFloat | None, ...]  # 후보 트랙 confidence


class ResourceFacts(BaseModel):
    children_cpu_seconds: float
    children_max_rss_mib: float


# --- 092 이름 그대로 (D 정의 재사용, 계산하지 않음) ---
class LabelSecondsFacts(BaseModel):  # 092 LabelSeconds
    raw: float
    clipped: float | None
    union: float | None
    exclusive: float | None


class CoverageFacts(BaseModel):  # 092 SegmentCoverage, 필드 이름·의미 동일
    duration_seconds: float | None
    raw_seconds: float
    clipped_seconds: float | None
    out_of_range_seconds: float | None
    covered_seconds: float | None
    unclassified_seconds: float | None
    multi_label_seconds: float | None
    same_label_duplicate_seconds: float | None
    cross_label_duplicate_seconds: float | None
    duplicate_excess_seconds: float | None
    labels: dict[str, LabelSecondsFacts]  # 키는 정확히 SEGMENT_LABELS 4개


class SpanStatsFacts(BaseModel):  # 092 LabelSpanStats
    count: int
    p5_seconds: float | None
    p50_seconds: float | None
    p95_seconds: float | None
    short_count: int


class LoudnessFacts(BaseModel):  # 092 LoudnessAlignment
    expected: int | None
    actual: int | None
    delta: int | None  # 음수 허용(유일한 예외)


class SegmentMeasurement(BaseModel):
    coverage: CoverageFacts
    span_statistics: dict[str, SpanStatsFacts]  # 키는 정확히 SEGMENT_LABELS 4개


class SegmentFacts(BaseModel):
    post_merge: SegmentMeasurement
    pre_merge: SegmentMeasurement | None = None
    loudness: LoudnessFacts
    failed_chunk_seconds: float | None = None  # 096 failed_only_seconds 정의
    processed_unclassified_seconds: float | None = None  # 089 9절 정의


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


class RuntimeFacts(BaseModel):  # 095 RuntimeReport
    status: Literal[*RUNTIME_STATUSES]  # 구현은 Literal 8개 값을 그대로 적는다
    load_seconds: float | None = None
    memory_bytes_after_load: int | None = None
    failure: ExceptionName | None = None


class RecognitionFacts(BaseModel):  # 093 RecognitionStats + 정책
    mode: Literal["off", "suggest"]
    candidates: int
    model: ModelId | None = None
    top_k: int | None = None  # 1~5
    catalog_sha256: Hex64 | None = None
    ranked: int | None = None
    skipped: dict[Literal["no_window", "empty", "failed"], int] | None = None  # 있으면 세 키 모두
    suggestions_saved: int | None = None
    window_seconds: tuple[float, ...] | None = None
    runtime: RuntimeFacts | None = None


class AnalysisFacts(BaseModel):
    context: RunContext
    outcome: Outcome
    terminal_ms: int  # 실시간: 종료 상태 커밋 시각, 소급: sources.updated_at
    as_of_ms: int  # tracks.*·suggestions.*를 읽은 시각
    duration_seconds: float | None  # sources.duration_seconds 원값(비유한·음수도 받는다 → 결측 판정)
    stages: StageTimes
    classifier: ClassifierFacts
    chunks: ChunkFacts
    tracks: TrackFacts
    loudness_values: int | None  # 저장된 1초 음량 개수, 행 없음 None
    resource: ResourceFacts | None
    resource_supported: bool  # Linux RUSAGE_CHILDREN 가능 여부
    segments: SegmentFacts
    recognition: RecognitionFacts | None
```

**구조 검사**(`ValidationError`, 모델 생성 시점). 문구는 고정이며 값 원문을 넣지 않는다.

| 조건 | 문구 |
|---|---|
| `classifier.models`에 중복, 또는 5개 이상 | `classifier models must be at most 4 distinct ids` |
| `chunks.done + chunks.failed > chunks.total` | `chunk counts exceed the total` |
| `labels`·`span_statistics` 키가 `SEGMENT_LABELS`와 다름 | `segment labels must be exactly singing, humming, bgm, talk` |
| `skipped`가 있는데 세 키가 다 있지 않음 | `recognition skipped must have no_window, empty, failed` |
| `mode=off`인데 `model`·`top_k`·`catalog_sha256`·`ranked`·`skipped`·`suggestions_saved`·`window_seconds` 중 하나가 있음 | `recognition off must not carry suggest results` |
| `mode=suggest`인데 `model`·`top_k`·`ranked`·`skipped`·`suggestions_saved`·`window_seconds` 중 하나가 없음 | `recognition suggest must carry its results` |
| `run_kind=backfill`인데 `stages`의 값, `chunks.wall_seconds`, `chunks.recovery_restarts`, `resource`, `segments.pre_merge`, `recognition`, `classifier`의 `models`·`is_stub` 외 필드 중 하나가 있음 | `backfill facts must not carry live measurements` |
| `platform="upload"`인데 `stages.download_started_ms`가 있음 | `upload analyses have no download stage` |

`AnalysisFacts` 필드 집합에 제목·URL·채널·썸네일·이메일·메모·곡명·아티스트·사용자 id·분석(source) id가 없다. `extra="forbid"`라 넣으면 거절된다(AC-1).

## 4. 파라미터·태그 (T2)

```python
def build_opening_tags(context: RunContext) -> dict[str, str]: ...
```

**시작 태그**(`RunOpening.tags`, 항상 7개, 결측 없음). 099가 예약한 `tracksync.analysis_key`·`tracksync.outcome`·`tracksync.finalized`는 넣지 않는다(키 태그는 094가, outcome·finalized는 099 전송자가 붙인다).

| 키 | 값 |
|---|---|
| `tracksync.schema_version` | `SCHEMA_VERSION` |
| `tracksync.run_kind` | `live` \| `backfill` |
| `tracksync.env` | `TRACKING_ENV` |
| `tracksync.analysis_created_at` | `iso_ms(created_ms)` |
| `tracksync.registered_at` | `iso_ms(registered_ms)` |
| `tracksync.git_sha` | 값 또는 `unknown` |
| `tracksync.platform` | `youtube` \| `upload` \| `unknown` |

`iso_ms(ms) = (datetime(1970, 1, 1, tzinfo=UTC) + timedelta(milliseconds=ms)).isoformat(timespec="milliseconds")` → 예 `2026-01-01T00:00:00.000+00:00`. 부동소수 `fromtimestamp`를 쓰지 않는다.

**종료 고정 태그**(`RunRecord.tags`, 항상 7개)

| 키 | 값 |
|---|---|
| `tracksync.analysis_terminal_at` | `iso_ms(terminal_ms)` |
| `tracksync.terminal_at_source` | live `commit`, backfill `sources.updated_at` |
| `tracks.as_of` | `iso_ms(as_of_ms)` |
| `segment_coverage.schema` | `SEGMENT_COVERAGE_SCHEMA` |
| `eval.status` | `not_evaluable` |
| `eval.reason` | `no_verified_labels` |
| `tracksync.missing_count` | 결측 태그 수 `str(n)` |

089 9절 `segment_coverage.stage` 태그는 쓰지 않는다. 병합 뒤 값은 접두사 없음, 병합 전 값은 `pre_` 접두사이고 병합 전 측정 여부는 단위 44의 값·결측으로 드러난다. 089·092 `segment_coverage.missing` 쉼표 목록도 쓰지 않는다(2절 결측 태그).

**파라미터**(값 문자열 형식: float는 `repr(float(x))`(예 `0.05`, `10.0`), int는 `str(x)`)

| 단위 | 값 | 결측 |
|---|---|---|
| `classifier.model` | `models`를 정렬해 `+`로 연결 | 실시간·소급 모두 사실에서. `models == ()`이면 `no_values` |
| `classifier.checkpoint_sha256` | 그대로 | 실시간만. None → 6번 |
| `threshold.singing` / `threshold.speech` | float | 실시간만(소급은 현재 코드값으로 추정하지 않는다) |
| `smooth_seconds` / `merge_gap_seconds` / `min_candidate_seconds` | float | 실시간만 |
| `chunk_seconds` / `chunk_overlap_seconds` | float | 실시간만 |
| `chunk_workers` | int | 실시간만 |
| `device` | `cpu` \| `cuda` | 실시간만 |
| `recognition.mode` | `off` \| `suggest` | 실시간만. `recognition is None` → 6번 |
| `recognition.model` / `recognition.top_k` | 문자열 / int | 실시간만. `mode=off` → `not_applicable` |
| `catalog` | `catalog_sha256` | 실시간만. `mode=off` → `not_applicable`, suggest인데 None → 6번 |

## 5. 시간·청크·트랙·점수·자원 지표 (T3)

**측정 경계**(Z2가 사실을 채울 때의 기준). 각 시각은 그 상태 값을 **앱 DB에 커밋한 직후** 읽은 UTC 시각이다(089 4절 원자성 규칙의 커밋 지점).

| 사실 | 사건 |
|---|---|
| `context.created_ms` | `sources.created_at` |
| `stages.download_started_ms` | `DOWNLOADING` 커밋(YouTube만) |
| `stages.extract_started_ms` | `EXTRACTING_AUDIO` 커밋 |
| `stages.segmenting_started_ms` | `SEGMENTING` 커밋 |
| `stages.finalize_started_ms` | `finalize_source` 진입 |
| `terminal_ms` | 종료 상태(`done`·`partial`·`failed`) 커밋. 오디오 삭제 **전** |
| `chunks.wall_seconds` | 청크마다 메인 프로세스의 제출 → 결과 수신(풀 대기 포함, 순수 추론 아님) |

**적용 단계**: YouTube `download → extract → segmenting → finalize`, 업로드 `extract → segmenting → finalize`. 단계 i의 끝 = 다음 단계 시작, 마지막으로 기록된 단계의 끝 = `terminal_ms`.

**시간 검사**(실시간). 아래 중 하나라도 어기면 시간 단위 18~24 전체가 `inconsistent`:
기록된 단계 시작이 적용 단계의 **앞쪽 연속 구간**이 아님(빈 단계 뒤에 값이 있음), 시각이 줄어듦, `created_ms > 첫 시작`, `마지막 시작 > terminal_ms`.
적용 단계 시작이 하나도 없으면 18~24는 모두 `not_measured`(6번).

| 단위 | 정의 · 단위 | 분모 | 결측 |
|---|---|---|---|
| `media.duration_seconds` | D, 초 | — | D 결측 → `duration_missing` |
| `time.queue_seconds` | `(첫 시작 − created_ms)/1000`, 초 | — | 실시간만 |
| `time.download_seconds` | 다운로드 시작 → 끝, 초 | — | 실시간만. 업로드 → `not_applicable`, 시작 없음(앞 단계가 마지막) → `not_reached` |
| `time.extract_seconds` / `time.segmenting_seconds` / `time.finalize_seconds` | 같은 규칙 | — | 같은 규칙(업로드 해당 없음 제외) |
| `time.wall_seconds` | `(terminal_ms − 첫 시작)/1000`, 초 | — | 실시간만 |
| `time.speed_x` | `D / time.wall_seconds`, 배속(1보다 크면 실시간보다 빠름) | wall | 실시간만, D 결측 → `duration_missing`, wall 0 → `empty_denominator` |
| `chunks.counts` | `total`, `done`, `failed`, `other = total − done − failed`, 개 | — | 결측 없음 |
| `chunks.wall` | `wall_seconds`의 p50·p95(092 선형 보간)·최댓값, 초 | 청크 수 | 실시간만, None → 6번, `()` → `no_values` |
| `recovery.restarts` | 재시작 복구로 다시 돈 횟수, 개 | — | 실시간만, None → 6번 |
| `chunks.retries` | — | — | **v1은 항상 결측**: 실시간 `not_measured`, 소급 `not_recorded_at_analysis_time`(`chunks.attempt_count`가 늘지 않는다, 089 배경) |
| `tracks` | `candidates`, `auto_titled`, `with_suggestions`, `suggestions_total`, 개. `as_of_ms` 시점 값 | — | 결측 없음 |
| `score.singing.counts` | `len(candidate_scores)`, None 개수, 개 | — | 결측 없음 |
| `score.singing.stats` | None 아닌 점수의 최솟값·p50(선형 보간)·산술평균·최댓값. **가창 분류 점수**(길이 가중 평균, 092 3절)이며 확률·정확도가 아니다 | None 아닌 점수 수 | `len(candidate_scores) != tracks.candidates` → `inconsistent`, 값 0개 → `no_values` |
| `loudness.values` | 저장된 1초 음량 개수, 개 | — | None → `no_values` |
| `resource` | `getrusage(RUSAGE_CHILDREN)` 차이: CPU 초, 최대 RSS MiB | — | 실시간만, 그다음 `resource_supported=False` → `unavailable_on_platform`(이 단위만 6번보다 **먼저** 본다), None → 6번 |

`resource` 순서: 소급 → `not_recorded_at_analysis_time`, 실시간이고 `resource_supported=False` → `unavailable_on_platform`(사실 값과 무관), 아니면 None → `not_measured`.

**백분위수**: 오름차순 정렬 뒤 위치 `p/100 × (n − 1)`의 선형 보간(092 3절, numpy `linear`와 같음). n=1이면 그 값.

## 6. 구간 집계 지표 — D 092 정의 그대로 (T4)

계산하지 않고 사실을 옮긴다. 이름·단위는 092 5절 X1-A, 시간 규약은 092 1절(초, `[start, end)`, 분모 D 하나).

| 단위 | 키 ← 사실 (`m = post_merge`) | 결측 |
|---|---|---|
| `seg.raw` | `seg_raw_s ← m.coverage.raw_seconds`, `seg_<l>_raw_s ← labels[l].raw` | 1번, `inconsistent` |
| `seg.range` | `seg_duration_s ← duration_seconds`, `seg_clipped_s`, `seg_out_of_range_s`, `seg_covered_s`, `seg_unclassified_s`, `seg_multi_label_s`, `seg_dup_same_s ← same_label_duplicate_seconds`, `seg_dup_cross_s ← cross_label_duplicate_seconds`, `seg_dup_excess_s ← duplicate_excess_seconds`, `seg_<l>_{clipped,union,exclusive}_s ← labels[l]`, `seg_<l>_exclusive_ratio ← exclusive / D`(0~1) | 1번, D 결측 → `duration_missing`, `inconsistent` |
| `seg.count` | `seg_<l>_count ← span_statistics[l].count`, `seg_singing_short_count ← span_statistics["singing"].short_count` | 1번, `inconsistent` |
| `seg.len.<l>` | `seg_<l>_p{5,50,95}_len_s ← span_statistics[l].p{5,50,95}_seconds` | 1번, `inconsistent`, `count == 0` → `no_values` |
| `seg.loudness_delta` | `seg_loudness_delta ← loudness.delta`(개, 음수 가능) | 1번, D 결측 → `duration_missing`, 음량 검사 위반 → `inconsistent`, `delta is None` → `no_values` |
| `seg.failed_chunk` | `seg_failed_chunk_s ← failed_chunk_seconds` | 1번, D 결측 → `duration_missing`, None → 6번(소급도 계산 가능하므로 "실시간만" 아님) |
| `seg.processed_unclassified` | `seg_processed_unclassified_s ← processed_unclassified_seconds` | 위와 같음 |
| `seg.pre_merge` | `pre_` + `seg.raw`·`seg.range`·`seg.count` 키, `m = pre_merge` | 1번, 실시간만, D 결측 → `duration_missing`, `pre_merge` 검사 위반 → `inconsistent`, None → 6번 |

**D 결측** = `duration_seconds`가 None·0 이하·비유한(092 1절). 이때 `seg.raw`·`seg.count`는 값이 있다(092: raw는 D와 무관).

**측정 검사**(`post_merge`·`pre_merge` 각각, 허용 오차 `1e-6`). 하나라도 어기면 그 측정의 단위 전체가 `inconsistent`(post → 34~40, pre → 44):

1. D가 유효하면 `coverage.duration_seconds`가 D와 같고 범위 필드(`clipped`·`out_of_range`·`covered`·`unclassified`·`multi_label`·중복 3종, 라벨 `clipped`·`union`·`exclusive`)가 모두 값이 있다. D 결측이면 `coverage.duration_seconds`와 그 필드가 모두 None이다.
2. `Σ labels.raw = raw_seconds`.
3. D가 유효하면 092 항등식: `raw = clipped + out_of_range`, `clipped = covered + duplicate_excess`, `duplicate_excess = same + cross`,
   `Σ union = covered + cross`, `D = covered + unclassified`, `Σ exclusive = covered`, `multi_label ≤ cross`, 라벨마다 `exclusive ≤ union ≤ clipped ≤ raw`.
4. `span_statistics`: `count == 0`이면 세 백분위수가 None, 아니면 모두 값이 있고 `p5 ≤ p50 ≤ p95`. `short_count ≤ count`.

**음량 검사**: `expected`·`actual`이 모두 있으면 `delta == actual − expected`, 하나라도 None이면 `delta is None`. D가 유효하면 `expected == ceil(D)`.

## 7. 인식·평가 (T5)

093 3절 제안을 확정한다. `candidates`는 **제목 없는 가창 후보 수**이며 서로 다른 곡 수가 아니다.

| 단위 | 정의 · 단위 | 분모 | 결측 |
|---|---|---|---|
| `recognition.candidates` | `candidates`, 개 | — | 실시간만, `recognition is None` → 6번 |
| `recognition.counts` | `ranked`, `skipped.{no_window,empty,failed}`, `suggestions_saved`, 개 | `candidates`(`ranked + Σskipped = candidates`) | 실시간만, None → 6번, `mode=off` → `not_applicable`(2번), 불변식 위반 또는 `suggestions_saved > ranked × top_k` → `inconsistent` |
| `recognition.window` | `window_seconds`의 p50·p95·최댓값·합, 초 | 순위기 호출 수. 129부터 시도 트랙(`ranked + skipped.empty + skipped.failed`)마다 창 1~6개 | 실시간만, None → 6번, off → `not_applicable`, `시도 ≤ len(window_seconds) ≤ 6 × 시도`가 아니면 `inconsistent`(129 이전에는 `len ≠ 시도`), `()` → `no_values` |
| `recognition.runtime` (태그) | `recognition.runtime_status ← runtime.status`, `recognition.failure ← runtime.failure` 또는 `none` | — | 실시간만, `recognition is None` 또는 `runtime is None` → 6번 |
| `recognition.load_seconds` | `runtime.load_seconds`, 초 | — | 실시간만, `runtime is None` → 6번, `status ∈ {off, rights_unconfirmed, bundle_missing, pending, bundle_invalid}` → `not_applicable`, 값 None → 6번 |
| `recognition.memory_mib_after_load` | `memory_bytes_after_load / 1048576`, MiB(부모 프로세스, 격리 자식 미포함 — 100 2절) | — | 위와 같음 |

- 100 격리 실패(자식 사망 등)는 상태를 늘리지 않고 `recognition.skipped.failed`로 드러난다(100 2절). 102는 따로 표시하지 않는다.
- **평가**: 정확도 계열(`top1_accuracy`·`accepted_precision`·`correct_song_recall`·`none_rejection`, 093 `eval.top1`·`eval.topk`)은 **키를 만들지 않는다**.
  검증 정답이 서비스 DB에 없으므로 태그 `eval.status=not_evaluable`, `eval.reason=no_verified_labels`(089 10절)만 남긴다.
  `recognition.user_confirmed`·`user_revision_rate`·`user_agreement`는 v1 밖(X6-Eval)이다.

## 8. 빌더·허용 목록 검사 (T2~T6)

```python
class PayloadAllowlistError(ValueError): ...


class RunPayload(BaseModel):  # frozen, extra forbid
    opening_tags: dict[str, str]
    outcome: Outcome
    end_time_ms: int
    record: RunRecord  # 099 모델
    missing: dict[str, MissingReason]  # 단위 이름 → 이유 (Z5 summary.json.missing 원천)


def build_run_payload(facts: AnalysisFacts) -> RunPayload: ...
def check_allowlist(opening_tags: Mapping[str, str], record: RunRecord) -> None: ...
```

- `build_run_payload`: `opening_tags = build_opening_tags(facts.context)`, `outcome = facts.outcome`, `end_time_ms = facts.terminal_ms`,
  `record = RunRecord(params, tags, metrics)`. 태그 = 4절 종료 고정 태그 + `recognition.runtime` 값 + `missing.<단위>`. 지표는 모두 `step=0`, `value`는 float.
- **결정성(R6)**: `params`·`tags`·`missing`은 키 오름차순으로 넣은 dict, `metrics`는 키 오름차순 목록. 같은 사실이면 `RunPayload.model_dump_json()`이 같다.
  outbox 정규 JSON(099 3절 `sort_keys=True`)도 같다.
- 끝에서 `check_allowlist(opening_tags, record)`를 부른다. 예외 없이 끝나는 것이 정상이다. 예외가 나면 빌더 버그이므로 잡지 않는다(호출자 Z2가 넓게 잡아 기록을 건너뛴다 — 099 9절 2).
- `check_allowlist` — 순서대로 검사하고 처음 어긴 규칙의 문구로 `PayloadAllowlistError`. 키·값 원문을 넣지 않는다.

| 조건 | 문구 |
|---|---|
| 시작 태그 키 집합 ≠ `OPENING_TAG_KEYS` | `opening tags do not match the v1 allowlist` |
| 파라미터 키 ∉ `PARAM_KEYS` | `param key is not in the v1 allowlist` |
| 태그 키 ∉ `TERMINAL_TAG_KEYS` | `tag key is not in the v1 allowlist` |
| 지표 키 ∉ `METRIC_KEYS`, 또는 같은 키가 두 번 | `metric key is not in the v1 allowlist` |
| 2절 완전성 규칙 위반(단위 일부만, 값과 결측 태그 동시, 둘 다 없음) | `record units must be complete` |
| `missing.*` 값이 `MissingReason` 값이 아님, 또는 `tracksync.missing_count`가 결측 태그 수와 다름 | `missing tags are malformed` |
| 파라미터·태그 값이 250자 초과 | `record value exceeds 250 characters` |

**한도(R7)**: 파라미터 ≤ 15, 종료 태그 ≤ 7 + 2 + 49 = 58, 지표 ≤ 127. 094 `split_batch` 한도(파라미터 100·태그 100·지표 1000·합 1000·본문 1 MB) 안이라 종료 기록은 언제나 **요청 한 개**다
(전송자가 붙이는 `tracksync.outcome` 1개 포함). 가장 긴 값은 `classifier.model`(4 × 49 + 3 = 199자)이다.

## 9. 합성 고정 입력 (T1이 만들고 T2~T7이 쓴다)

`tests/tracking_payload_fixtures.py`. 실제 DB·실제 분석 값·연구 기록을 쓰지 않는다. 기준 시각 `T0 = 1767225600000`(2026-01-01T00:00:00Z).

**F1 구간 사실** (`f1_measurement()`): 092 4절 F1 그대로. D = 25.4.
coverage: raw 39.0, clipped 33.4, out_of_range 5.6, covered 23.9, unclassified 1.5, multi 6.5, same 1.0, cross 8.5, excess 9.5,
labels singing (27.0, 22.4, 22.4, 22.4), humming (1.0, 0.0, 0.0, 0.0), bgm (3.0, 3.0, 3.0, 1.0), talk (8.0, 8.0, 7.0, 0.5) — (raw, clipped, union, exclusive).
span_statistics(092 3절 정의로 F1 구간 길이에서 손계산. 통합 뒤 Z4-D가 D 함수와 대조): singing count 2·p5 5.85·p50 13.5·p95 21.15·short 2,
humming 1·1.0·1.0·1.0·1, bgm 2·1.05·1.5·1.95·2, talk 3·1.1·2.0·4.7·3.

| 사실 | LIVE_FULL | UPLOAD_FAILED | BACKFILL |
|---|---|---|---|
| context | live, youtube, git `0123abc`, created T0, registered T0+60000 | live, upload, git None, created T0, registered T0+30000 | backfill, youtube, git `0123abc`, created T0, registered T0+2592000000 |
| outcome · terminal · as_of | done · T0+270000 · T0+270000 | failed · T0+90000 · T0+90000 | partial · T0+270000 · T0+2592000000 |
| duration_seconds | 25.4 | None | 25.4 |
| stages | download T0+60000, extract T0+160000, segmenting T0+200000, finalize T0+260000 | extract T0+30000 | 없음 |
| classifier | models (`panns@1`,), stub False, checkpoint `"ab"*32`, 0.05, 0.1, 1.0, 10.0, 30.0, 600.0, 15.0, 2, cpu | models (), stub False, 나머지 LIVE_FULL과 같음 | models (`panns@1`,), stub False, 나머지 None |
| chunks | 2/2/0, wall (12.0, 20.0), restarts 0 | 0/0/0, wall (), restarts 0 | 2/1/1, wall None, restarts None |
| tracks | 2, 0, 1, 3, scores (0.42, 0.9) | 0, 0, 0, 0, () | 2, 0, 1, 3, (0.42, None) |
| loudness_values | 26 | None | 26 |
| resource · supported | (3.5, 512.0) · True | None · False | None · False |
| segments | post F1, pre F1, loudness (26, 26, 0), failed_chunk 0.0, processed_unclassified 1.5 | post: D None 커버리지(raw 0.0, 범위 필드 None, 라벨 raw 0.0·나머지 None), 통계 count 0·None, loudness (None, None, None), 나머지 None | post F1, pre None, loudness (26, 26, 0), failed_chunk 5.0, processed_unclassified None |
| recognition | suggest, candidates 2, `clews_raw@045`, top_k 3, catalog `"cd"*32`, ranked 1, skipped (0, 1, 0), saved 3, window (1.0, 3.0), runtime (ready, 4.0, 1073741824, None) | None | None |

**기대값 요점**

- LIVE_FULL: 결측은 `chunks.retries=not_measured` 하나(`tracksync.missing_count=1`). `time.queue_seconds 60.0`, `download 100.0`, `extract 40.0`, `segmenting 60.0`, `finalize 10.0`, `wall 210.0`, `speed_x 25.4/210`.
  `chunks.wall_seconds_p50 16.0`, `_p95 19.6`, `_max 20.0`. `score.singing.min 0.42`, `p50 0.66`, `mean 0.66`, `max 0.9`. `seg_singing_exclusive_ratio 22.4/25.4`, `pre_seg_covered_s 23.9`.
  `recognition.window_seconds.p50 2.0`, `.p95 2.9`, `.max 3.0`, `.sum 4.0`, `recognition.memory_mib_after_load 1024.0`, `recognition.failure=none`.
  파라미터 `classifier.model=panns@1`, `threshold.singing=0.05`, `chunk_workers=2`, `recognition.top_k=3`. 파라미터 15·지표 126·종료 태그 10(고정 7 + runtime 2 + 결측 1).
- UPLOAD_FAILED: `time.download_seconds=not_applicable`, `time.extract_seconds 60.0`, `segmenting`·`finalize=not_reached`, `queue 30.0`, `wall 60.0`, `time.speed_x=duration_missing`,
  `media.duration_seconds=duration_missing`, `classifier.model=no_values`, `chunks.wall=no_values`, `score.singing.stats=no_values`, `loudness.values=no_values`, `resource=unavailable_on_platform`,
  `seg.raw`·`seg.count` 값 0.0, `seg.range`·`seg.loudness_delta`·`seg.failed_chunk`·`seg.processed_unclassified`·`seg.pre_merge=duration_missing`, `seg.len.<l>=no_values` 4개,
  인식 파라미터 3개(`recognition.mode`·`recognition.model`·`recognition.top_k`)·`catalog`와 인식 단위 45~49·`recognition.runtime=not_measured`, `chunks.retries=not_measured`,
  `tracksync.platform=upload`, `tracksync.git_sha=unknown`.
- BACKFILL: 결측 33개 — 파라미터 2~15번(14) `not_recorded_at_analysis_time`, 시간 18~24(7), `chunks.wall`·`recovery.restarts`·`chunks.retries`·`resource`(4),
  `seg.processed_unclassified`·`seg.pre_merge`(2), 인식 16·45~49(6). `seg_failed_chunk_s 5.0`, `score.singing.count 2`·`null_count 1`·`min`=`max`=`p50`=`mean` 0.42,
  `chunks.other 0.0`, `tracksync.terminal_at_source=sources.updated_at`, `tracks.as_of=2026-01-31T00:00:00.000+00:00`.

## 10. 후속 인터페이스 (이 스펙 밖)

| 후속 | 102 인터페이스 | 규칙 |
|---|---|---|
| Z4-D | `CoverageFacts`·`LabelSecondsFacts`·`SpanStatsFacts`·`LoudnessFacts`·`SegmentMeasurement`·`SegmentFacts` | **108이 확정**([108 contract](../108-tracking-segment-facts/contract.md)): 어댑터는 `setlister.pipeline.segment_facts`(tracking은 pipeline을 import하지 않음). `CoverageFacts.model_validate(segment_coverage(spans, D).model_dump(mode="json"))`에 앞서 뺄셈 파생 다섯 필드의 잔차 `[-1e-6, 0)`만 `0.0`으로 바꾼다(총괄 D1, 102 모델·검증은 그대로, 큰 음수·비유한은 `ValidationError`). span_statistics·loudness는 같은 방식(정규화 없음). 9절 F1 손계산값과 `abs 1e-9, rel 0`으로 대조. `failed_chunk_seconds`는 096 공개 `failed_only_intervals`·`failed_only_seconds`(D2), `processed_unclassified_seconds`는 F = (실패 합집합 − 완료 합집합) ∩ `[0, D)`에서 `max(0, unclassified − Σ F_i의 092 미분류)`(D3). 이름이 어긋나면 102 계약을 먼저 고친다 |
| Z4-E | `RecognitionFacts`·`RuntimeFacts`·`RUNTIME_STATUSES` | E 통합 뒤: `RecognitionStats.skipped`의 `SkipReason` 키 → 문자열, `RuntimeReport` → `RuntimeFacts`, `RuntimeStatus` 값 집합 = `RUNTIME_STATUSES` 대조 |
| Z2-Pipeline | `build_opening_tags` → `analysis_started(tags=...)`, `build_run_payload` → `analysis_finished(tags=opening_tags, outcome, ended_at, record)` | 5절 측정 경계로 계측. 사실 생성·빌드 예외는 넓게 잡아 기록만 건너뛴다(분석·오디오 삭제 불변). 재조정은 같은 사실을 다시 만들어 `DUPLICATE`가 되게 한다(다른 값이면 `CONFLICT`로 첫 기록 유지). **101 G-Z5 전에는 Dev에서 켜지 않는다** |
| Z5-Artifact | `RunPayload.missing`, `RunPayload.record` | `summary.json`(`schema_version`, `missing`, 파라미터·지표), `config.json` 출처(`code_constant` \| `db` \| `missing`) |
| Backfill | `run_kind=backfill` 사실 규칙 | 089 7절 CLI가 읽기 전용 DB에서 사실을 만든다. 3절 구조 검사가 실시간 측정값을 막는다 |
| X6-Eval | `eval.*` 태그 | 정답 원천·수정 연결 확정 뒤 `SCHEMA_VERSION = "2"` |
