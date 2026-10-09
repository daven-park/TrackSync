# 도메인 계약 — SEG 구간 분류

**책임**: 오디오에서 "언제 노래했는가"를 찾는다. 결과는 영상 기준 구간(`Segment`) 목록이고, 노래 구간은
트랙 후보가 된다. 곡이 *무엇인지*는 REC가 맡는다.
**상태**: 파이프라인(저장·병합·후보 생성)은 015에서 구현. **분류기 모델은 ML 보류** — 선택은 SEG-0 스파이크
(ML 보류 017), 구현은 018. 그 전까지 처리기 자리는 스텁이고, 테스트는 가짜 분류기를 쓴다.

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
| `bgm` | 원곡·배경음악 재생 (스트리머가 부르지 않음) | (범례 없음) | 아니오 |

## 엔티티

### SegmentSpan (분류기 출력, 저장 안 함)
```python
class SegmentSpan(NamedTuple):  # 피클 가능해야 함 — 프로세스 경계를 넘는다
    start: float  # 청크 기준 초
    end: float
    label: str  # 위 라벨 중 하나
    confidence: float | None
```

### Segment (저장)
필드는 [erd.md](../../erd.md#segments--015). 불변식: `0 ≤ start < end ≤ 영상 길이`, 라벨은 위 4개 중 하나.

## 포트

```python
# ML이 구현하는 자리 (018). 015까지는 스텁/가짜.
SegmentClassifier = Callable[[str], list[SegmentSpan]]   # ING의 ChunkProcessor로 그대로 쓰인다

# 015 — 모델과 무관한 순수 로직
def to_source_spans(spans: list[SegmentSpan], chunk_start: float) -> list[SegmentSpan]  # 오프셋 적용
def merge_segments(spans: list[SegmentSpan], gap: float = MERGE_GAP_SECONDS) -> list[SegmentSpan]
def candidate_spans(segments: list[SegmentSpan], min_length: float = MIN_CANDIDATE_SECONDS) -> list[SegmentSpan]
```

## 규칙

| 규칙 | 값 | 이유 |
|---|---|---|
| 오프셋 | 영상 기준 = 청크 기준 + 청크 `start_time` | |
| 병합 | 같은 라벨 스팬이 겹치거나 간격이 `MERGE_GAP_SECONDS = 2.0`초 이하면 하나로 | 청크 겹침(15초) 구간에서 같은 노래가 두 번 잡히는 것과, 분류기의 짧은 끊김을 없앤다 |
| 병합 시 신뢰도 | 길이 가중 평균, 한쪽이라도 null이면 null | |
| 다른 라벨이 겹칠 때 | 그대로 둔다 (병합은 같은 라벨끼리만) | 판단은 분류기 품질 문제 — 018에서 다룬다 |
| 후보 최소 길이 | `singing` 구간 중 `MIN_CANDIDATE_SECONDS = 30.0`초 이상만 후보 | 후렴만 부른 짧은 구간은 `humming`이 맡지만, 분류기가 놓친 짧은 `singing`도 거른다 |
| 후보 트랙 | `startTime = 구간 start`, `endTime = 구간 end`, `title/artist = null`, `method = segment`, `confidence = 구간 신뢰도` | |
| 재처리 | 같은 작업을 다시 처리하면 그 작업의 구간과 `method = segment`·곡명 없는 후보를 지우고 다시 만든다. 사용자가 곡명을 넣은 후보는 건드리지 않는다 | 사람 입력 보존 |

두 상수는 분류기가 정해진 뒤(018) 실데이터로 다시 맞춘다.

## 외부 계약

[015](../../../specs/015-segment-pipeline/contract.md). 구간 자체를 화면에 그리는 파형 시각화는 Post-MVP.

## ML 경계 (보류)

| 항목 | 보류 스펙 |
|---|---|
| 분류기 후보 비교·선택 (휴리스틱 / inaSpeechSegmenter / PANNs·YAMNet) | 017 |
| 선택한 분류기를 `SegmentClassifier`로 구현, 스텁 교체 | 018 |
