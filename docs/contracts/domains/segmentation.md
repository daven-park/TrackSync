# 도메인 계약 — SEG 구간 분류

**책임**: 오디오에서 "언제 노래했는가"를 찾는다. 결과는 영상 기준 구간(`Segment`) 목록이고, 노래 구간은
트랙 후보가 된다. 곡이 *무엇인지*는 REC가 맡는다.
**상태**: 파이프라인(저장·병합·후보 생성)은 015에서 구현 (`src/setlister/segmentation/`). **분류기는 PANNs CNN14(`panns@1`, 017 선택·018 구현)** — `segmentation/panns.py`의 `panns_classifier`가 프로덕션 처리기이고(`SETLISTER_SEGMENT_CLASSIFIER`, 기본 `panns`), `stub_processor`는 테스트·CI·e2e용이다. 임계값·병합 간격은 018이 캐시된 확률로 정했다([DESIGN.md 3장](../../../DESIGN.md)). `panns@1`은 프레임마다 `labels_from_audioset`의 우선순위 singing → humming → bgm(음악 ≥ 0.5, 대화 < 0.1) → 나머지 talk로 한 라벨을 낸다 — `bgm`도 나오고, `talk`는 묵음까지 받아 "그 밖의 모든 소리"에 가깝다(humming은 규칙상 가능하나 라벨이 없어 미측정). 예전 문구 "`panns@1`은 `bgm`을 내지 않는다"는 현재 임계값과 달라 정정했다(092 조사 결과·X4-Doc: Dev 분석 1 핸드오프에 bgm 구간이 있다).

## 용어

| 용어 | 뜻 |
|---|---|
| 구간(Segment) | 영상 기준 `[start, end)`와 라벨 |
| 스팬(SegmentSpan) | 분류기가 청크 하나에 대해 낸 구간 (청크 기준 시각) |
| 분류기(Classifier) | 청크 오디오 → 스팬 목록. ML 모델이 들어가는 자리 |

## 라벨

와이어프레임 결과 화면의 파형 범례를 그대로 따른다.

| 라벨 | 뜻 | 범례 | 트랙 후보? |
|---|---|---|---|
| `singing` | 한 곡을 제대로 부른 구간 | 완곡 가창 | **예** |
| `humming` | 짧은 허밍·후렴만 부른 구간 | 짧은 허밍/후렴 | 아니오 |
| `talk` | 대화·소통 | 대화/소통 | 아니오 |
| `bgm` | 원곡·배경음악 재생 (스트리머가 부르지 않음) | BGM (079 감지 구간 막대) | 아니오 |

## 엔티티

### SegmentSpan (분류기 출력, 저장 안 함)
```python
class SegmentLabel(StrEnum):    # db/models.py — singing | humming | talk | bgm
class SegmentSpan(BaseModel):   # segmentation/spans.py — frozen, extra="forbid". 피클 가능해야 함 (프로세스 경계를 넘는다)
    start: float                # 청크 기준 초, ≥ 0, 유한
    end: float                  # > start
    label: SegmentLabel
    confidence: float | None    # 0~1
    model: str                  # 낸 분류기의 "이름@버전" (공백 없음, @ 포함)
```
- 경계에서 검증한다: 모델이 `end ≤ start`, 신뢰도 범위 밖, `model` 형식 틀림을 돌려주면 값 생성이 실패하고, 처리기 안에서 일어나므로 그 청크가
  `failed`가 된다 (저장소에는 잘못된 구간이 들어가지 않는다).
- 모델 이름·버전은 **스팬이 들고 간다**: 구간 행의 `model` 열이 된다 ([erd.md](../../erd.md#segments--015)). 스텁은 스팬이 없으니 남기는 것도 없다
  (규약 예시는 `stub@0`, `panns@1`). 모델을 바꿔 다시 처리하면 같은 작업에 서로 다른 `model`이 섞일 수 있고, 병합된 구간의 `model`은 거기 든 값을 `+`로 잇는다.

### Segment (저장)
필드는 [erd.md](../../erd.md#segments--015). 불변식: `0 ≤ start < end`, 라벨은 위 4개 중 하나.

## 포트

```python
# ML이 구현하는 자리 (018). 015까지는 스텁/가짜. 새 구현은 기존 코드를 고치지 않고 진입점에서 끼운다 (CONTRIBUTING.md 3.1).
SegmentClassifier = Callable[[str], list[SegmentSpan]]   # ING의 ChunkProcessor로 그대로 쓰인다. 모듈 최상위 함수(피클 가능)

# 015 — 모델과 무관한 순수 로직 (segmentation/spans.py)
def to_source_spans(spans: list[SegmentSpan], chunk_start: float) -> list[SegmentSpan]  # 오프셋 적용
def merge_segments(spans: list[SegmentSpan], gap: float = MERGE_GAP_SECONDS) -> list[SegmentSpan]
def candidate_spans(segments: list[SegmentSpan], min_length: float = MIN_CANDIDATE_SECONDS) -> list[SegmentSpan]

# 015 — 저장 (segmentation/store.py, 호출자가 커밋한다)
def replace_chunk_segments(session, source_id: int, chunk_index: int, spans: list[SegmentSpan]) -> None
    # 그 청크의 이전 구간을 지우고 spans(영상 기준)를 chunk_index와 함께 저장
def merge_stored_segments(session, source_id: int) -> list[SegmentSpan]
    # 그 작업의 구간을 모두 읽어 merge_segments → 전부 지우고 병합 결과를 chunk_index=NULL로 저장, 병합 결과를 돌려준다
def list_segments(session, source_id: int) -> list[SegmentRecord]   # start_time, id 순
```

## 규칙

| 규칙 | 값 | 이유 |
|---|---|---|
| 오프셋 | 영상 기준 = 청크 기준 + 청크 `start_time` (`start_time`을 모르는 청크는 0) | |
| 병합 | 같은 라벨 스팬이 겹치거나 맞닿거나 간격이 `MERGE_GAP_SECONDS = 10.0`초 **이하**면 하나로 (018이 2.0에서 올렸다. 10.0초는 합치고 10.01초는 안 합친다). 다른 스팬을 완전히 포함하는 스팬도 하나로. 입력 순서는 상관없다 | 청크 겹침(15초) 구간에서 같은 노래가 두 번 잡히는 것과, 분류기의 짧은 끊김을 없앤다 |
| 병합 시 경계 | 시작 = 가장 이른 시작, 끝 = 가장 늦은 끝 | |
| 병합 시 신뢰도 | 합쳐진 원본 스팬 길이로 가중한 평균. 하나라도 null이면 null | |
| 병합 시 모델 | 든 `model`을 처음 나온 순서로 `+`로 잇는다 (같으면 그대로) | 어느 모델이 낸 구간인지 잃지 않는다 |
| 다른 라벨이 겹칠 때 | 그대로 둔다 (병합은 같은 라벨끼리만) | 판단은 분류기 품질 문제 — 018에서 다룬다 |
| 경계 부동소수점 | 간격·길이 비교는 `1e-6`초의 여유를 둔다 (`2.4→4.4`의 간격이 2.0000000000000004라서 안 합쳐지는 일이 없게) | |
| 후보 최소 길이 | `singing` 구간 중 `MIN_CANDIDATE_SECONDS = 30.0`초 **이상**만 후보 (30.0초는 후보, 29.9초는 아님) | 후렴만 부른 짧은 구간은 `humming`이 맡지만, 분류기가 놓친 짧은 `singing`도 거른다 |
| 후보 트랙 | `startTime = 구간 start`, `endTime = 구간 end`, `kind = song`, `title/artist = null`, `method = segment`, `confidence = 구간 신뢰도` | |
| 청크 재처리 | 청크의 스팬을 저장할 때 **그 청크의 이전 구간을 먼저 지운다** (`chunk_index`가 같은 행). 다른 청크의 구간은 건드리지 않는다 | 재시작 후 청크를 다시 돌려도 중복이 없다 |
| 끝 상태 재처리 | 같은 작업을 다시 끝 상태 처리하면 구간은 다시 병합되고(이미 병합된 구간끼리는 더 합쳐지지 않으므로 결과가 같다), `method = segment`·곡명 없는 후보는 지우고 다시 만든다 | 사람 입력 보존, 중복 없음 |
| 곡명이 있는 트랙 | 곡명이 있는 song 트랙은 지우지 않는다. 그 트랙과 **시간이 겹치는 구간은 후보를 다시 만들지 않는다** (곡명을 넣은 후보가 같은 노래의 빈 후보와 함께 되살아나지 않게). 겹침: 끝 시각이 있으면 구간과 열린 구간끼리 겹침, 없으면 그 시작 시각이 구간 안(`start ≤ t < end`) | AC-7 |
| 끝 상태 처리 순서 | 구간 병합 → 후보 트랙 → 끝 상태 결정 → **한 번에 커밋** → (ML 020 곡 인식) → 오디오 정리(004). 정리는 항상 마지막 | 중간에 죽으면 아무것도 커밋되지 않아 재시작이 처음부터 다시 한다 |

사람이 시각만 고친 곡명 없는 후보는 재처리 때 지워지고 구간 기준으로 다시 만들어진다 — 끝 상태 재처리는 작업이 끝나기 전에 서버가 죽은 경우에만 일어나므로 감수한다.
`MERGE_GAP_SECONDS`는 018이 실데이터(세 영상의 캐시된 PANNs 확률)로 맞췄다(2초 → 10초: 낮은 singing 임계값에서는 가창 프레임이 쪼개져 2초로는 30초 후보가 안 만들어진다). `MIN_CANDIDATE_SECONDS`(30초)는 그대로다.

027: chapter는 사용자가 추가하며 분류기는 만들지 않는다. 챕터는 후보 재생성 때 보존하고 겹침 억제 대상에서 제외한다.

## 외부 계약

[015](../../../specs/015-segment-pipeline/contract.md). 구간 자체를 화면에 그리는 파형 시각화는 Post-MVP.

## 분류기 선택과 구현

| 항목 | 완료 스펙 |
|---|---|
| 분류기 후보 비교·선택 — 선택: PANNs CNN14(조건부 → 018에서 확정) — 017 완료 ([DESIGN.md 3장](../../../DESIGN.md)) | [017](../../../specs/017-segment-classifier-spike/spec.md) |
| 선택한 분류기를 `SegmentClassifier`로 구현, 스텁 교체, 임계값·후보 규칙 확정 — 018 완료(목표 미달, 한계는 DESIGN.md 3장) | [018](../../../specs/018-panns-classifier/spec.md) |

## 겹침·비율 집계 (092·096·103·107·108)

저장된 구간은 겹친다 — 같은 라벨끼리(청크 겹침 15초·10초 병합의 빈틈 메움), 다른 라벨끼리(병합 빈틈 메움·청크 겹침 창), 영상 끝 너머(마지막 1초 미만 조각)까지.
그래서 라벨별 길이 합은 영상 길이와 같지 않다. 아래 집계는 **분석 결과에만 적용하는 파생 계산**이며 분류기·병합·후보 규칙(위 "규칙")을 바꾸지 않는다.
정의의 원문은 [092 계약](../../../specs/092-segmentation-evaluation/contract.md) 1~3절이고, 이 절은 그 요약과 소비처를 모은 것이다.

### 시간 규약

- 영상 기준 초, 구간 `[start, end)`. D = `sources.duration_seconds`. D가 `None`·0 이하·비유한이면 **결측**이다.
- 범위 `[0, D)`. 자른 길이 = `max(0, min(end, D) − max(start, 0))`. 1초 칸 k는 `[k, min(k+1, D))`이고 음량 `loudness[k]`와 같은 칸이다.
- 백엔드는 반올림하지 않는다. 반올림은 화면의 `percentOf` 한 곳에서만 하고, 합을 100에 맞추는 보정은 하지 않는다.

### 집계 정의 (092 2절, 백엔드 `segmentation/coverage.py` `segment_coverage`)

| 이름 | 정의 | D 결측 |
|---|---|---|
| `raw_seconds` | Σ(end − start), 모든 구간 | 값 있음 |
| `clipped_seconds` | Σ 범위로 자른 길이 | null |
| `out_of_range_seconds` | raw − clipped | null |
| `covered_seconds` | 범위 안에서 어떤 구간이든 덮는 시간(전체 합집합) | null |
| `unclassified_seconds` | D − covered | null |
| `multi_label_seconds` | 범위 안에서 서로 다른 라벨 2개 이상이 덮는 시간 | null |
| `same_label_duplicate_seconds` | clipped − Σ라벨별 union | null |
| `cross_label_duplicate_seconds` | Σ라벨별 union − covered | null |
| `duplicate_excess_seconds` | clipped − covered (= same + cross) | null |
| 라벨별 `raw`·`clipped`·`union` | 그 라벨 구간만의 원본 합·자른 합·범위 안 합집합 | `raw`만 값 있음 |
| 라벨별 `exclusive` | 덮인 시간마다 우선순위가 가장 높은 라벨 하나에만 준 시간 | null |

- 항등식: `raw = clipped + out_of_range`, `clipped = covered + duplicate_excess`, `Σunion = covered + cross_label_duplicate`, `D = covered + unclassified = Σexclusive + unclassified`.
  `multi_label ≤ cross_label_duplicate`(세 라벨이 겹친 1초는 multi 1, cross 2).
- **배타 우선순위** `EXCLUSIVE_PRIORITY = (singing, humming, bgm, talk)` — `labels_from_audioset` 규칙 순서와 같다(2026-12-22 총괄 결정). 범례 순서 `SEGMENT_LABELS`와는 다르다.
- **비율의 분모는 D 하나다.** `union/D`의 합은 100%를 넘을 수 있고, `exclusive/D`와 `unclassified/D`의 합은 1이다. 옛 분모 Σraw(겹침을 두 번 셈)는 백엔드 비교 지표 `compare_shares.legacy`에만 남는다.
- 계산은 경계 이벤트 스윕(정렬 뒤 O(n))이다. 맞닿은 구간 `[0,5)`·`[5,10)`은 겹침도 빈틈도 없다. 칸별 배타 라벨은 `second_labels`(칸 중앙 기준)다.
- 구조 통계 `span_statistics`(라벨별 개수·길이 p5/p50/p95·30초 미만 개수), 가창 점수 히스토그램 `score_histogram`(0.05 간격 20칸 + `missing`), 음량 길이 대조 `loudness_alignment`(`ceil(D)` 대 실제 길이)도 같은 모듈에 있다(092 3절).
  트랙 가창 점수는 병합 `_union`의 길이 가중 평균 그대로다 — 겹친 원본 길이를 중복으로 세고 빈틈은 세지 않는다(2026-12-22 총괄 결정으로 유지).

### 저장된 분석의 감사 (096, `pipeline/segment_audit.py`)

- 끝난 분석에는 **병합 뒤 행(`chunk_index = NULL`)만** 남는다(`merge_stored_segments`). 병합 전 집계는 저장 행으로 복원할 수 없고, 측정 시점은 `post_merge`다.
- **실패 전용 시간** `failed_only_seconds` = |(`failed` 청크 범위 합집합) − (`done` 청크 범위 합집합)| ∩ `[0, D)`. 다른 상태 청크는 무시한다. 청크가 없거나 청크 시각이 하나라도 없거나 D가 결측이면 null.
  공개 함수 `failed_only_intervals`·`failed_only_seconds`로 계산한다(108 D2).
- **청크 겹침 창**: 청크 쌍의 교집합을 `[0, D)`로 잘라 합친 창. 창별 `segment_coverage`(`window_coverages`)로 다른 라벨·같은 라벨 중복을 창 안·밖으로 나눈다.
  `post_merge`의 `cross_label_outside`는 병합 빈틈 메움이 만든 다른 라벨 겹침의 하한, `cross_label_inside`는 미판정 몫이다(096 3절).

### 기록 사실 (108, `pipeline/segment_facts.py` → 102 `SegmentFacts`)

- `seg_failed_chunk_s` = F의 길이, F = (실패 합집합 − 완료 합집합) ∩ `[0, D)` — 위 096 정의와 같은 함수(108 D3, 089 계약 9절).
- `seg_processed_unclassified_s` = 구간을 F 구간마다 잘라 092를 다시 써서 **덮이지 않은 F만** 전체 미분류에서 빼고 0에서 자른 값. 원래 `seg_unclassified_s`는 그대로 따로 남긴다.
  결측(`None`)과 빈 입력(`()`·`0.0`)은 구분한다.
- 092가 뺄셈으로 만든 0 이상 필드의 부동소수 잔차 `[-1e-6, 0)`만 어댑터에서 `0.0`으로 바꾼 뒤 102로 엄격 검증한다(108 D1). 더 큰 음수·비유한 값은 가리지 않는다.
- 108은 평가 결과를 만든다. 실시간 기록은 116의 런처로 활성화하며 [Dev 배포](../../../deploy/README.md#gcp-릴리스와-메일-설정)에서 120의 설정을 적용한다.

### 화면 계산 (103·107, `frontend/src/lib/segments.ts`)

- 103이 092와 같은 정의의 순수 함수를 더했다: `EXCLUSIVE_PRIORITY`, `segmentCoverage(segments, D)`(D 결측이면 `null`; `exclusiveSeconds`·`unionSeconds`·`unclassifiedSeconds`·`multiLabelSeconds`),
  `labelsAt(segments, t)`(덮는 라벨 전부, 우선순위 순), `exclusiveLabelAt(segments, t)`(`labelsAt(...)[0] ?? null`), `percentOf(seconds, D)`(`Math.round(seconds / D * 100)`, 보정 없음).
  고정 입력에서 백엔드와 `1e-9` 안에서 같다(103 계약 4절).
- 098이 화면 호출부를 이 함수로 옮긴 뒤 107이 옛 헬퍼 `labelAt`(배열 첫 구간 라벨)·`SegmentShares`·`segmentShares`(분모 Σraw)를 지웠다. 새 코드는 이 셋을 되살리지 않는다.

## 화면 표시 (079·082)

결과 화면 감지 구간 카드는 구간 라벨 색을 쓴다. 082부터 처리 중 저장한 1초 단위 음량(`source_loudness`)이 있으면 그 파형의 막대마다 그 시각의 라벨 색(구간 밖은 중립색)을 입히고, 없으면 079의 칸 막대(점수에 따른 진하기)를 보인다.
