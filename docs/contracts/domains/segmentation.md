# 도메인 계약 — SEG 구간 분류

**책임**: 오디오에서 "언제 노래했는가"를 찾는다. 결과는 영상 기준 구간(`Segment`) 목록이고, 노래 구간은
트랙 후보가 된다. 곡이 *무엇인지*는 REC가 맡는다.
**상태**: 파이프라인(저장·병합·후보 생성)은 015에서 구현 (`src/setlister/segmentation/`). **분류기는 PANNs CNN14(`panns@1`, 017 선택·018 구현)** — `segmentation/panns.py`의 `panns_classifier`가 프로덕션 처리기이고(`SETLISTER_SEGMENT_CLASSIFIER`, 기본 `panns`), `stub_processor`는 테스트·CI·e2e용이다. 임계값·병합 간격은 018이 캐시된 확률로 정했다([DESIGN.md 3장](../../../DESIGN.md)). `panns@1`은 `bgm`을 내지 않는다(singing·talk만; humming은 규칙상 가능하나 라벨이 없어 미측정).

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

## ML 경계 (보류)

| 항목 | 보류 스펙 |
|---|---|
| 분류기 후보 비교·선택 — 선택: PANNs CNN14(조건부 → 018에서 확정) — 017 완료 ([DESIGN.md 3장](../../../DESIGN.md)) | [017](../../../specs/017-segment-classifier-spike/spec.md) |
| 선택한 분류기를 `SegmentClassifier`로 구현, 스텁 교체, 임계값·후보 규칙 확정 — 018 완료(목표 미달, 한계는 DESIGN.md 3장) | [018](../../../specs/018-panns-classifier/spec.md) |

## 화면 표시 (079·082)

결과 화면 감지 구간 카드는 구간 라벨 색을 쓴다. 082부터 처리 중 저장한 1초 단위 음량(`source_loudness`)이 있으면 그 파형의 막대마다 그 시각의 라벨 색(구간 밖은 중립색)을 입히고, 없으면 079의 칸 막대(점수에 따른 진하기)를 보인다.
