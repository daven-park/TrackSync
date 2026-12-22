# 092 기능 계약

상태: **Draft**. 1~4절(정의·백엔드 함수·고정 입력)은 D 단독으로 확정할 수 있다. 5절(A 기록)과 6절(B/C 표시)은
상대 담당과 합의한 뒤 확정한다. 이 스펙은 API 응답·DB·파이프라인을 바꾸지 않는다.

## 1. 시간 규약

- 모든 시간은 영상 기준 초(float)다. 구간은 `[start, end)`로 시작을 포함하고 끝을 제외한다.
- D = `sources.duration_seconds`. D가 `None`, 0 이하, 유한하지 않은 값이면 **결측**이다.
- 범위 = `[0, D)`. 구간을 범위로 자른 길이는 `max(0, min(end, D) - max(start, 0))`다.
- 1초 칸 k(`0 ≤ k < ceil(D)`)는 `[k, min(k+1, D))`이며 음량 값 `loudness[k]`와 같은 칸이다(`stitch_loudness`, specs/082).
- 백엔드는 반올림하지 않는다. 비교는 `pytest.approx(abs=1e-9)`로 한다. 백분율 반올림은 화면에서만 항목마다 따로 하고 합을
  100에 맞추는 보정은 하지 않는다.

## 2. 집계 정의 (R1, R2)

| 이름 | 정의 | 결측 D |
| --- | --- | --- |
| `raw_seconds` | Σ(end − start), 모든 구간 | 값 있음 |
| `clipped_seconds` | Σ 범위로 자른 길이 | null |
| `out_of_range_seconds` | raw − clipped | null |
| `covered_seconds` | 범위 안에서 어떤 구간이든 덮는 시간(전체 합집합) | null |
| `unclassified_seconds` | D − covered | null |
| `multi_label_seconds` | 범위 안에서 **서로 다른 라벨 2개 이상**이 덮는 시간 | null |
| `same_label_duplicate_seconds` | clipped − Σ분류별 union | null |
| `cross_label_duplicate_seconds` | Σ분류별 union − covered | null |
| `duplicate_excess_seconds` | clipped − covered (= same + cross) | null |
| 분류별 `raw` | 그 라벨 구간의 Σ(end − start) | 값 있음 |
| 분류별 `clipped` | 그 라벨 구간의 Σ 자른 길이 | null |
| 분류별 `union` | 그 라벨 구간의 범위 안 합집합 | null |
| 분류별 `exclusive` | 덮인 시간마다 우선순위가 가장 높은 라벨 하나에만 준 시간 | null |

항등식(AC-2): `raw = clipped + out_of_range`, `clipped = covered + duplicate_excess`,
`Σunion = covered + cross_label_duplicate`, `D = covered + unclassified = Σexclusive + unclassified`.
`multi_label_seconds ≤ cross_label_duplicate_seconds`이며 세 라벨이 겹치면 다르다(겹친 1초는 multi 1, cross 2).

배타 우선순위 `EXCLUSIVE_PRIORITY = (singing, humming, bgm, talk)`는 `labels_from_audioset`의 규칙 순서와 같다(Q3, 사용자 확인 전 기본값).
비율의 분모는 D 하나다. `union/D`의 합은 100%를 넘을 수 있고, `exclusive/D`와 `unclassified/D`의 합은 1이다.

## 3. 백엔드 인터페이스 — `src/setlister/segmentation/coverage.py`

순수 Python이다. numpy, `setlister.api`, `setlister.ingest`를 가져오지 않는다. `SegmentSpan`과 `SegmentLabel`만 쓴다.
모든 결과 모델은 `ConfigDict(frozen=True, extra="forbid")`인 pydantic 모델이다. 계산은 구간 경계를 정렬한 스윕(O(n log n))이다.

```python
EXCLUSIVE_PRIORITY: tuple[SegmentLabel, ...] = (SINGING, HUMMING, BGM, TALK)

class LabelSeconds(BaseModel):
    raw: float
    clipped: float | None
    union: float | None
    exclusive: float | None

class SegmentCoverage(BaseModel):
    duration_seconds: float | None          # 결측이면 None
    raw_seconds: float
    clipped_seconds: float | None
    out_of_range_seconds: float | None
    covered_seconds: float | None
    unclassified_seconds: float | None
    multi_label_seconds: float | None
    same_label_duplicate_seconds: float | None
    cross_label_duplicate_seconds: float | None
    duplicate_excess_seconds: float | None
    labels: dict[SegmentLabel, LabelSeconds]   # 네 라벨 모두 항상 있음, 구간이 없으면 0.0

def segment_coverage(spans: Sequence[SegmentSpan], duration_seconds: float | None) -> SegmentCoverage

def second_labels(spans: Sequence[SegmentSpan], duration_seconds: float | None) -> list[SegmentLabel | None] | None
    # 길이 ceil(D). 칸 k의 라벨 = 칸 중앙 m = (k + min(k+1, D)) / 2를 덮는 라벨 중 우선순위 최고. 없으면 None. D 결측이면 None.

class LoudnessAlignment(BaseModel):
    expected: int | None    # ceil(D), D 결측이면 None
    actual: int | None      # 음량 배열 길이, 없으면 None
    delta: int | None       # actual − expected, 둘 중 하나라도 None이면 None

def loudness_alignment(loudness_length: int | None, duration_seconds: float | None) -> LoudnessAlignment
```

### 구조 통계 (R4)

```python
class LabelSpanStats(BaseModel):
    count: int
    p5_seconds: float | None     # count == 0이면 None
    p50_seconds: float | None
    p95_seconds: float | None
    short_count: int             # 길이 < MIN_CANDIDATE_SECONDS(30) − 1e-6 인 구간 수

def span_statistics(spans: Sequence[SegmentSpan]) -> dict[SegmentLabel, LabelSpanStats]

SCORE_BIN_EDGES: tuple[float, ...] = (0.05, 0.10, 0.15, ..., 0.95)   # 19개 리터럴, 20칸
class ScoreHistogram(BaseModel):
    counts: list[int]   # 길이 20. 칸 i = bisect_right(SCORE_BIN_EDGES, score)
    missing: int        # confidence가 None인 후보 수

def score_histogram(scores: Sequence[float | None]) -> ScoreHistogram
```

- 길이는 원본 `end − start`(자르지 않음). 백분위수는 오름차순 정렬 뒤 위치 `p/100 × (n − 1)`의 선형 보간(numpy `linear`와 같다).
- 칸 경계는 `i × 0.05` 계산 대신 소수 리터럴을 쓴다(`0.15/0.05 = 2.9999…` 오차 방지). 1.0은 마지막 칸이다.
- 히스토그램 입력은 `candidate_spans`가 고른 후보의 confidence(트랙 가창 점수)다. 이 점수는 `_union`의 길이 가중 평균으로,
  분모에 겹친 원본 길이가 중복으로 들어가고 병합 빈틈은 들어가지 않는다(Q4, 바꾸지 않음).

### 비교 (R7)

```python
class ShareComparison(BaseModel):
    legacy: dict[SegmentLabel, float] | None     # 분류별 raw / Σraw (현재 segmentShares의 분모). Σraw == 0이면 None
    exclusive: dict[SegmentLabel, float] | None  # 분류별 exclusive / D
    union: dict[SegmentLabel, float] | None      # 분류별 union / D
    unclassified: float | None                   # unclassified / D

def compare_shares(coverage: SegmentCoverage) -> ShareComparison
```

## 4. 고정 입력 F1 (AC-1, AC-4, AC-5, AC-7)

D = 25.4. 구간(라벨, start, end): singing 0–5, singing 8–30, talk 10–15, bgm 12–14, talk 14–16, humming 26–27,
bgm 6–7, talk 6.5–7.5. confidence는 결과에 영향이 없다(테스트는 `None`, model `"test@0"`).

| 값 | 기대 |
| --- | --- |
| raw / clipped / out_of_range | 39.0 / 33.4 / 5.6 |
| covered / unclassified / multi_label | 23.9 / 1.5 / 6.5 |
| same_label_duplicate / cross_label_duplicate / duplicate_excess | 1.0 / 8.5 / 9.5 |
| singing raw · clipped · union · exclusive | 27.0 · 22.4 · 22.4 · 22.4 |
| humming | 1.0 · 0.0 · 0.0 · 0.0 |
| talk | 8.0 · 8.0 · 7.0 · 0.5 |
| bgm | 3.0 · 3.0 · 3.0 · 1.0 |
| `second_labels` | 길이 26. [4]=singing, [5]=None, [6]=bgm, [7]=None, [8]=singing, [25]=singing |
| `loudness_alignment(26, 25.4)` / `(27, 25.4)` / `(None, 25.4)` / `(26, None)` | delta 0 / 1 / None / None |
| `compare_shares` legacy singing | 27/39 |
| `compare_shares` exclusive singing / unclassified | 22.4/25.4 / 1.5/25.4 |

해설: talk 6.5–7.5는 bgm 6–7과 0.5초 겹치고 7–7.5만 talk로 남는다. 7초 칸의 중앙 7.5는 talk 끝(제외)이라 None이다.
talk 14–16과 10–15의 1초가 같은 라벨 중복, 26–27 허밍은 전부 범위 밖이다. 이 값은 `Fraction`으로 검산했다.

## 5. A(MLflow 기록)에 주는 계약 — Draft, A와 합의 필요

- 스키마 버전 태그 `segment_coverage.schema = "1"`, 측정 시점 태그 `segment_coverage.stage = "post_merge" | "pre_merge"`.
  과거 분석(소급 등록)은 `post_merge`만 가능하다. 병합 전 구간은 DB에 남지 않기 때문이다(`store.py:58`).
- 지표 이름: `seg_duration_s`, `seg_raw_s`, `seg_clipped_s`, `seg_out_of_range_s`, `seg_covered_s`, `seg_unclassified_s`,
  `seg_multi_label_s`, `seg_dup_same_s`, `seg_dup_cross_s`, `seg_dup_excess_s`, `seg_<label>_{raw,clipped,union,exclusive}_s`,
  `seg_<label>_exclusive_ratio`(분모 D), `seg_<label>_count`, `seg_<label>_p{5,50,95}_len_s`, `seg_singing_short_count`,
  `seg_loudness_delta`. 단위는 초, 비율은 0~1.
- **결측**: MLflow 지표에는 null이 없다. 값이 None이면 지표를 남기지 않고 `segment_coverage.missing`에 빠진 이름을 쉼표로 적는다.
  0으로 기록하지 않는다. D 결측이면 `seg_duration_s`도 남기지 않는다.
- 미분류에는 실패한 청크의 시간이 포함된다. A가 청크 상태로 `seg_failed_chunk_s`(실패 청크 범위 합집합 − 완료 청크 범위, `[0, D)`로 자름)를
  따로 남기면 순수 미분류와 구분된다. 계산 위치는 A 소유(`pipeline.py`)다.
- 병합 전 측정(제안): `finalize_source`(`pipeline.py:151`)에서 `merge_stored_segments` 호출 전에 `list_segments` 결과로
  `segment_coverage`를 한 번 더 부른다. 병합이 만든 중복(빈틈 메움)과 청크 겹침 중복을 구분하는 유일한 방법이다. 결과는 기록 전용이며
  파이프라인 동작을 바꾸지 않는다.
- 점수 히스토그램 이름 `seg_singing_score_hist`(아티팩트 JSON, `{"edges": [...], "counts": [...], "missing": n}`).
  "가창 분류 점수"로 표기하고 노래 시간 비율·곡명 정확도와 섞지 않는다.
- 권한: 값은 집계 수치이며 URL·제목·사용자 정보를 담지 않는다. 소스 식별은 A의 익명 분석 ID를 쓴다.

## 6. B/C(표시)에 주는 계약 — Draft, B/C와 합의 필요

프런트엔드 `frontend/src/lib/segments.ts`(D 소유)에 아래를 **추가**한다. 기존 `segmentShares`·`labelAt`은 C가 옮길 때까지 그대로 둔다.

```ts
export const EXCLUSIVE_PRIORITY = ["singing", "humming", "bgm", "talk"] as const;
export type SegmentCoverage = {
  durationSeconds: number;
  exclusiveSeconds: Record<Segment["label"], number>;
  unionSeconds: Record<Segment["label"], number>;
  unclassifiedSeconds: number;
  multiLabelSeconds: number;
};
export function segmentCoverage(segments: Segment[], durationSeconds: number | null): SegmentCoverage | null; // D 결측이면 null
export function exclusiveLabelAt(segments: Segment[], time: number): Segment["label"] | null; // 우선순위 최고 라벨
export function labelsAt(segments: Segment[], time: number): Segment["label"][]; // 덮는 라벨 전부, 우선순위 순
export function percentOf(seconds: number, durationSeconds: number): number; // Math.round(seconds / D * 100), 보정 없음
```

표시 규칙(제안):

- 범례 비율 = `percentOf(exclusiveSeconds[label], D)`. 미분류가 0초보다 크면 `미분류 N%`를 함께 보인다. 합이 99·101이어도 그대로 둔다.
- D가 없으면 비율 대신 `—`를 보이고 색 띠만 그린다(현재는 구간 합을 분모로 쓴다).
- 파형 막대 색 = 막대 가운데 시각의 `exclusiveLabelAt`, 없으면 `UNCLASSIFIED_FILL`. 높이는 음량 값 그대로(C 소유).
- 분류 띠: 라벨마다 별도 줄에 그 라벨 구간을 `[0, D)`로 잘라 그린다. 겹침은 두 줄에 함께 보인다. 겹친 시간을 따로 표시할지는 C가 정한다.
- 호버 정보 = `labelsAt` 전부를 우선순위 순서로 보인다. 색 토큰(`SEGMENT_FILL`, `SEGMENT_LEGEND`)은 바꾸지 않는다.
- 일반 화면의 트랙 점수 표기는 B 범위다. 이 스펙은 점수 정의(가창 분류 점수, 길이 가중 평균)만 제공한다.

## 7. 공용 파일 — 이번 단계에서 편집하지 않음

| 파일 | 필요 여부 | 소유권 후보 |
| --- | --- | --- |
| `src/setlister/api/schemas.py` (`TimelineOut`) | 백엔드 집계를 API로 내보낼 때만. 기본안은 프런트 계산이라 불필요 | 총괄 |
| `src/setlister/ingest/pipeline.py` | 병합 전 측정·청크 실패 시간 기록 | A |
| `docs/contracts/domains/segmentation.md` | `:5` "`panns@1`은 bgm을 내지 않는다" 정정, 겹침·비율 규칙 추가 | 총괄(공용 문서) |
| `frontend/src/components/segment-timeline.tsx` | 새 함수로 전환 | C |
| DB 모델·마이그레이션·의존성·락파일 | 불필요 | — |
