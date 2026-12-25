# 108 계약

1~5절은 **확정**이며 T1~T4의 기준이다(spec "결정 기록" 총괄 D1~D3, 2026-12-23). 6절은 선행 계약과의 관계다.
값·이름·문구·시그니처는 구현에서 그대로 복사한다. 여기 적지 않은 089·092·096·102 계약은 **바뀌지 않는다**.

## 1. 모듈 배치와 의존 규칙

| 파일 | 책임 | 태스크 |
|---|---|---|
| `src/setlister/pipeline/segment_audit.py` (096 파일 수정) | 공개 `failed_only_intervals`·`failed_only_seconds`·`window_coverages` 추가. 비공개 `_failed_only_seconds` 삭제, `_chunk_evidence`·`_overlap_attribution`이 공개 함수를 쓴다 | T1 |
| `src/setlister/pipeline/segment_facts.py` (새 파일) | `RESIDUE_TOLERANCE`, `coverage_facts`, `measurement_facts`, `loudness_facts` | T2 |
| 같은 파일 | `processed_unclassified_seconds`, `segment_facts` | T3 |
| `tests/segment_facts_fixtures.py` (새 테스트 도우미) | 4절 입력 도우미 | T1(만듦), T2~T4(덧붙임) |
| `tests/test_segment_audit_intervals.py` (새 파일, `pytest.mark.unit`) | 3.1절 | T1 |
| `tests/test_segment_facts.py` (새 파일, `pytest.mark.unit`) | 2절·3.2절 | T2, T3 |
| `tests/test_segment_facts_payload.py` (새 파일, `pytest.mark.unit`) | 확인 테스트(102 빌더와 연결) | T4 |

- `segment_facts.py`가 import하는 것: `math`(`fsum`·`isfinite`), `collections.abc`(`Sequence`), `setlister.segmentation.coverage`(`SegmentCoverage`·`segment_coverage`·`span_statistics`·`loudness_alignment`),
  `setlister.segmentation.spans`(`SegmentSpan`), `setlister.pipeline.segment_audit`(`ChunkRow`·`failed_only_intervals`·`failed_only_seconds`·`window_coverages`),
  `setlister.tracking.payload`(`CoverageFacts`·`LoudnessFacts`·`SegmentFacts`·`SegmentMeasurement`·`SpanStatsFacts`). **그 밖의 `setlister.*`·`sqlalchemy`·`sqlite3`·`logging`은 import하지 않는다.**
- **의존 방향**: `setlister.tracking.*`와 `setlister.segmentation.*` 어느 모듈도 `setlister.pipeline`을 import하지 않는다(역의존 없음). T2 테스트가 `ast`로 확인한다. `tests/test_architecture.py`는 고치지 않는다.
- `segment_audit.py`의 새 import는 없다(`ChunkStatus`·`SegmentCoverage`·`segment_coverage`·`SegmentSpan`·`fsum`·`Sequence` 이미 있음). `itertools.product`가 더 쓰이지 않으면 import에서 뺀다.
- 수정하지 않는 것: `segmentation/coverage.py`·`spans.py`(092), `tracking/*`(102 사실 모델·빌더·`_TOLERANCE` 포함), 096 CLI(`main`)·DB 읽기(`open_readonly`·`load_sources`)·`SourceRows`·`ChunkRow`·`ChunkEvidence`·`audit_source`·`build_report`·`render_report`·`REPORT_SCHEMA`,
  앱 파일(`pipeline.py`·`resume.py`·`orchestrator.py`·`api/main.py`·`db/models.py`), 기존 테스트·도우미(`tests/tracking_payload_fixtures.py`·`tests/segment_audit_fixture.py`는 import만), `tests/test_architecture.py`, `tests/conftest.py`.
- 시계·난수·환경 변수·파일·DB·네트워크를 읽지 않는다. 새 의존성·락파일 변경 없음. 로그를 남기지 않는다.
- `Any`·맨 컬렉션·`# type: ignore` 금지. 구현이 하나뿐인 Protocol·추상 클래스를 만들지 않는다. 새 pydantic 모델을 만들지 않는다(102 사실 모델과 092·096 모델만 쓴다).

## 2. 잔차 정규화 (T2, 총괄 D1)

```python
RESIDUE_TOLERANCE = 1e-6

_SUBTRACTED_FIELDS = (            # 092 정의에서 뺄셈으로 만드는 필드. 이 순서·이 다섯 개만
    "out_of_range_seconds",       # raw − clipped
    "unclassified_seconds",       # D − covered
    "same_label_duplicate_seconds",   # clipped − union
    "cross_label_duplicate_seconds",  # union − covered
    "duplicate_excess_seconds",       # clipped − covered
)

def coverage_facts(coverage: SegmentCoverage) -> CoverageFacts
```

1. `data = coverage.model_dump(mode="json")`.
2. `_SUBTRACTED_FIELDS`의 각 이름에 대해 값 `v`가 `float`이고 `isfinite(v)`이고 `-RESIDUE_TOLERANCE <= v < 0`이면 `data[name] = 0.0`. 그 밖(`None`, `0.0`, `-0.0`, 양수, `v < -1e-6`, `nan`, `±inf`)은 그대로.
3. `return CoverageFacts.model_validate(data)` — 102 엄격 검증. 비유한·큰 음수는 여기서 `pydantic.ValidationError`가 난다(잡지 않는다).

- 다른 필드(`raw_seconds`·`clipped_seconds`·`covered_seconds`·`multi_label_seconds`·`duration_seconds`, `labels.*`)는 양수 폭의 `fsum`이라 정규화하지 않는다. `span_statistics`·음량은 정규화하지 않는다.
- `-0.0`은 `< 0`이 아니므로 그대로 두며 102가 받는다.
- 102 `_TOLERANCE`(교차 검사 허용 오차)를 import하지 않는다. 값은 같지만(1e-6) 뜻이 다른 상수다.

## 3. 공개 함수

### 3.1 096 공유 구간 함수 (T1, 총괄 D2) — `setlister.pipeline.segment_audit`

```python
def failed_only_intervals(
    chunks: Sequence[ChunkRow], duration_seconds: float | None
) -> tuple[tuple[float, float], ...] | None

def failed_only_seconds(intervals: Sequence[tuple[float, float]]) -> float

def window_coverages(
    spans: Sequence[SegmentSpan], windows: Sequence[tuple[float, float]]
) -> tuple[SegmentCoverage, ...]
```

`failed_only_intervals` 규칙(순서대로):

1. `duration_seconds is None`이거나 `chunks`가 비었거나 `start_time`·`end_time` 중 하나라도 `None`인 청크가 있으면 `None`.
   `duration_seconds`는 호출자가 092 `segment_coverage(...).duration_seconds`(검증된 D 또는 `None`)로 넘긴다. 이 함수는 D를 다시 검증하지 않는다.
2. 청크마다 `(max(start_time, 0.0), min(end_time, D))`로 자른다. `status == ChunkStatus.FAILED`인 것과 `ChunkStatus.DONE`인 것만 쓰고 다른 상태는 무시한다.
3. 실패 범위·완료 범위를 각각 기존 `_merged_intervals`로 합친다(길이 0 이하 제외, 맞닿으면 합침).
4. 실패 합집합 − 완료 합집합을 시작 순 두 포인터 훑기로 구한다. 결과는 **서로소·시작 순·길이 양수** 구간이며 끝점은 잘린 청크 끝점 그대로다(끝점에 산술을 하지 않는다).
   완료 구간과 맞닿기만 한 실패 구간은 줄지 않는다(반열린 구간 `[s, e)`).
5. 비용: 정렬 + 선형. 모든 청크 쌍(`product`)을 돌지 않는다.

`failed_only_seconds(intervals) = fsum(end - start for start, end in intervals)`. 빈 튜플은 `0.0`.

`window_coverages(spans, windows)`: 창 `(a, b)`마다 그 창과 겹치는 구간을 `[a, b)`로 자르고 `a`만큼 당긴 `SegmentSpan`(`model_copy(update={"start": …, "end": …})`) 목록으로
`segment_coverage(window_spans, b - a)`를 부른 결과를 창 순서대로 돌려준다. 096 `_overlap_attribution`의 기존 계산을 그대로 옮긴 것이다. 빈 `windows` → `()`.

096 사용처(동작 불변):

- `_chunk_evidence`: `failed_only_seconds` 필드 = `failed_only_intervals(chunks, duration)`이 `None`이면 `None`, 아니면 `failed_only_seconds(그 결과)`. 겹침 창·`overlap_seconds` 계산과 `None` 조건은 그대로.
- `_overlap_attribution`: 창별 계산을 `window_coverages(spans, windows)`로 바꾼다. inside·outside 계산은 그대로.

### 3.2 어댑터 (T2·T3) — `setlister.pipeline.segment_facts`

```python
def measurement_facts(spans: Sequence[SegmentSpan], duration_seconds: float | None) -> SegmentMeasurement
def loudness_facts(loudness_length: int | None, duration_seconds: float | None) -> LoudnessFacts
def processed_unclassified_seconds(
    spans: Sequence[SegmentSpan],
    coverage: SegmentCoverage,
    failed_only: Sequence[tuple[float, float]] | None,
) -> float | None
def segment_facts(
    *,
    post_merge: Sequence[SegmentSpan],
    pre_merge: Sequence[SegmentSpan] | None,
    chunks: Sequence[ChunkRow],
    duration_seconds: float | None,
    loudness_length: int | None,
) -> SegmentFacts
```

- `measurement_facts`: `SegmentMeasurement(coverage=coverage_facts(segment_coverage(spans, D)), span_statistics={…})`.
  `span_statistics`는 `span_statistics(spans)`의 각 항목을 `SpanStatsFacts.model_validate(stats.model_dump(mode="json"))`로, 키는 `str(label)`(`SegmentLabel` 값 문자열).
- `loudness_facts`: `LoudnessFacts.model_validate(loudness_alignment(loudness_length, D).model_dump(mode="json"))`. 음수 `delta`는 그대로(부호 있는 측정).
- `processed_unclassified_seconds`: `failed_only is None`이거나 `coverage.unclassified_seconds is None`이면 `None`. 아니면
  `max(0.0, coverage.unclassified_seconds - fsum(c.unclassified_seconds or 0.0 for c in window_coverages(spans, failed_only)))`.
  원래 `unclassified_seconds`는 `coverage`에 그대로 남는다(이 함수는 그 값을 바꾸지 않는다).
- `segment_facts`(092는 post 구간마다 한 번만 부른다):
  1. `coverage = segment_coverage(post_merge, duration_seconds)`
  2. `failed = failed_only_intervals(chunks, coverage.duration_seconds)`
  3. `SegmentFacts(post_merge=<coverage로 만든 측정 — measurement_facts와 같은 규칙, segment_coverage 재호출 없음>, pre_merge=None if pre_merge is None else measurement_facts(pre_merge, duration_seconds), loudness=loudness_facts(loudness_length, duration_seconds), failed_chunk_seconds=None if failed is None else failed_only_seconds(failed), processed_unclassified_seconds=processed_unclassified_seconds(post_merge, coverage, failed))`
- 처리된 미분류는 **post_merge 구간**으로만 계산한다(102 `seg_processed_unclassified_s`에는 `pre_` 짝이 없다).
- 예외를 잡지 않는다. 102 구조 위반(`ValidationError`)은 Z2가 잡는다(102 결정 기록).

## 4. 고정 입력과 기대값

`tests/segment_facts_fixtures.py`. 합성 입력만 쓴다. 비교는 `pytest.approx(…, abs=1e-9, rel=0)`, 정수·`None`·튜플 길이는 정확히.

- `f1_spans()`: 092 4절 F1 그대로(singing 0–5, singing 8–30, talk 10–15, bgm 12–14, talk 14–16, humming 26–27, bgm 6–7, talk 6.5–7.5; confidence `None`, model `"test@0"`). D = 25.4, 092 `unclassified` 1.5(미분류 `[5, 6)`·`[7.5, 8)`).
- `chunk(index, status, start, end)` → `ChunkRow(chunk_index=index, status=status, attempt_count=0, start_time=start, end_time=end)`. 아래 `(상태, 시작, 끝)`의 index는 나열 순서 0부터.
- `regression_spans()`: bgm 1.3–10.9, talk 3.5–6.8. D = 17.8. 092 원값 `same_label_duplicate_seconds == -3.552713678800501e-15`(음수, `>= -1e-6`), `duplicate_excess_seconds == 3.299999999999997`, `cross_label_duplicate_seconds == 3.3000000000000007`.

### 4.1 실패 전용 구간과 처리된 미분류 (구간 F1, D 25.4 — E1만 예외)

| ID | 청크 `(상태, 시작, 끝)` | `failed_only_intervals` | `failed_chunk_seconds` | 덮이지 않은 F | `processed_unclassified_seconds` |
|---|---|---|---|---|---|
| P1 부분 겹침 | done 0–4, failed 3–9, done 7.8–25.4 | `((4.0, 7.8),)` | 3.8 | `[5,6)` 1.0 + `[7.5,7.8)` 0.3 = 1.3 | 0.2 |
| P2 D 자름 | failed 20–30, done 0–22 | `((22.0, 25.4),)` | 3.4 | 0.0 (singing 8–30) | 1.5 |
| P3 실패 겹침 합침·다른 상태 무시 | failed 4–6, failed 5–8, pending 0–25.4 | `((4.0, 8.0),)` | 4.0 | 1.0 + 0.5 = 1.5 | 0.0 (0에서 자름, 결과 `>= 0`) |
| P4 맞닿음 | failed 0–5, done 5–25.4 | `((0.0, 5.0),)` | 5.0 | 0.0 | 1.5 |
| P5 완료만 | done 0–25.4 | `()` | 0.0 | 0.0 | 1.5 (= unclassified) |
| P6 실패를 완료가 모두 덮음 | failed 0–25.4, done 0–25.4 | `()` | 0.0 | 0.0 | 1.5 |
| P7 두 조각 | failed 4–9, done 5.5–7.2, pending 3–8 | `((4.0, 5.5), (7.2, 9.0))` | 3.3 | `[5,5.5)` 0.5 + `[7.5,8)` 0.5 = 1.0 | 0.5 |
| P8 0 앞 자름·맞닿은 실패 합침 | failed −2–3, failed 3–5, done 4.5–4.6 | `((0.0, 4.5), (4.6, 5.0))` | 4.9 | 0.0 (singing 0–5) | 1.5 |
| P9 범위 밖 실패 | failed 26–30, done 0–25.4 | `()` | 0.0 | 0.0 | 1.5 |
| E1 빈 구간 | 구간 없음, D 10.0; failed 2–4 | `((2.0, 4.0),)` | 2.0 | 2.0 | 8.0 (unclassified 10.0) |

P8 청크의 시작 −2는 `ChunkRow` 값으로 그대로 넣는다(096 `ChunkRow`는 부호를 검사하지 않는다).

### 4.2 결측과 빈 입력 (구간 F1)

| ID | 입력 | `failed_only_intervals` | `failed_chunk_seconds` · `processed_unclassified_seconds` |
|---|---|---|---|
| E2 청크 없음 | `chunks=()`, D 25.4 | `None` | `None` · `None` |
| E3 시각 결측 | done 0–20, failed `(5, None)`, D 25.4 (또는 시작 `None`) | `None` | `None` · `None` |
| E4 D 없음 | done 0–25.4, D `None` | `None` | `None` · `None`, `post_merge.coverage.duration_seconds is None` |
| E5 D 무효 | 같은 청크, D `0.0`·`-1.0`·`nan`·`inf` | `None`(092가 D를 `None`으로) | `None` · `None` |
| E6 다른 상태만 | pending 0–25.4, D 25.4 | `()` | `0.0` · 1.5 |

결측(`None`)과 빈 결과(`()`·`0.0`)는 다르다. 102에서 전자는 `missing.seg.*`, 후자는 값 `0.0`/unclassified가 된다.

### 4.3 `window_coverages`

F1 구간, 창 `((4.0, 7.8), (22.0, 25.4))` → 2개. 첫째 `duration_seconds` 3.8·`covered_seconds` 2.5·`unclassified_seconds` 1.3, 둘째 3.4·3.4·0.0.
각 결과가 직접 자르고 당긴 구간으로 부른 `segment_coverage`와 모든 필드에서 같다. `windows=()` → `()`.

### 4.4 잔차 정규화 경계 (2절)

F1 커버리지(`segment_coverage(f1_spans(), 25.4)`)를 `model_copy(update={name: v})`로 바꾼 입력. `name`은 `_SUBTRACTED_FIELDS` 다섯 개 각각.

| v | 결과 |
|---|---|
| `-1e-6` | 그 필드 `0.0` |
| `-3.552713678800501e-15` | `0.0` |
| `-0.0` | 그대로 통과(`ValidationError` 없음) |
| `0.0`, `1e-15`, `None` | 그대로 |
| `-1.0000001e-6`, `-1.0`, `nan`, `inf`, `-inf` | `ValidationError` |

추가: `covered_seconds`(대상 아님)를 `-1e-9`로 바꾸면 정규화하지 않아 `ValidationError`. 회귀 입력은 원값 `CoverageFacts.model_validate(…model_dump(mode="json"))`이 `ValidationError`, `coverage_facts`는 `same_label_duplicate_seconds == 0.0`이고 나머지 필드는 092 원값과 정확히 같다.

### 4.5 F1·음량 대조 (102 9절)

- `measurement_facts(f1_spans(), 25.4)`와 102 `tests/tracking_payload_fixtures.py`의 `f1_measurement()`: `coverage`의 모든 수 필드와 `labels.*`, `span_statistics` 4라벨의 `count`·`short_count`(정확)·`p5/p50/p95_seconds`가 `abs 1e-9, rel 0`으로 같다.
  `None` 위치도 같다. 키 집합은 정확히 `{"singing", "humming", "bgm", "talk"}`.
- `loudness_facts(26, 25.4) == LoudnessFacts(expected=26, actual=26, delta=0)`, `(25, 25.4)` → delta `-1`, `(None, 25.4)` → `(26, None, None)`, `(26, None)` → `(None, 26, None)`.

### 4.6 계산 비용 확인 (T3)

D = 43200.0, 청크 72개 `[600k, 600k+600)`(k 짝수 done, 홀수 failed), 구간 singing `[20j, 20j+10)` j = 0…2159.
→ F 36개 각 600초, `failed_chunk_seconds` 21600.0, `unclassified` 21600.0, 덮이지 않은 F 10800.0, `processed_unclassified_seconds` 10800.0(`abs 1e-6`). 시간 단언은 하지 않는다.

## 5. 096 보존 규칙 (T1)

- 096 기존 테스트(`tests/test_segment_audit_report.py`·`_rows.py`·`_cli.py`·`_readonly.py`)는 **고치지 않고** 통과한다. `failed_only_seconds` 값은 기존 S1~S6·두 추가 케이스와 `abs 1e-9`로 같다.
- `ChunkEvidence`·`SourceAudit`·리포트 JSON 키·`missing` 사유 코드·`REPORT_SCHEMA = "096.1"`·CLI 인자·종료 코드·읽기 전용 열기는 바뀌지 않는다.
- 청크 시각 결측·청크 없음·D 무효일 때 `overlap_windows`·`overlap_seconds`·`failed_only_seconds`·`Attribution` 네 값이 모두 `None`인 규칙은 그대로다.

## 6. 선행 계약과의 관계

- **102 contract 10절 Z4-D 행**을 이 스펙 기준으로 고쳤다(D1 정규화 한 단계, 어댑터 위치, D3 정의). 102 1~9절·사실 모델·빌더·고정 입력은 그대로다.
- **096 contract 3절**에 공개 함수 세 개(3.1절)와 `failed_only_seconds`·창 안 계산이 그 함수를 쓴다는 문장을 더했다. 값의 정의는 그대로다.
- 089 9절 `seg_processed_unclassified_s = max(0, unclassified − len(실패 범위 − covered))`의 "실패 범위"는 이 스펙에서 F(실패 − 완료, `[0, D)`)로 읽는다(총괄 D3). 089 문서는 바꾸지 않는다.
- 092 정의·모델은 그대로다. 음수 잔차는 092 결과를 바꾸지 않고 어댑터에서만 정규화한다.
