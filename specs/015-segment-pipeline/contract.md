# 015 계약

## API

### `GET /timeline/{videoId}` (변경)
`segments`의 의미가 **청크 목록 → 구간 분류 결과**로 바뀐다. 화면(011·013)은 이 필드를 쓰지 않으므로 깨지는 곳이 없다.
```json
{
  "segments": [
    {"startTime": 872.0, "endTime": 1094.5, "label": "singing", "confidence": 0.91},
    {"startTime": 1094.5, "endTime": 1680.0, "label": "talk", "confidence": null}
  ],
  "tracks": [ … ], "sourceTitle": "…", "platform": "youtube", "sourceUrl": "…",
  "thumbnailUrl": null, "durationSeconds": 15158.0
}
```
| 필드 | 타입 |
|---|---|
| segments[].label | `"singing"` \| `"humming"` \| `"talk"` \| `"bgm"` |
| segments[].confidence | number \| null |

## 내부 인터페이스

```python
# src/setlister/segmentation/spans.py  (새 패키지 — 모델과 무관한 순수 로직)
class SegmentSpan(NamedTuple): start: float; end: float; label: str; confidence: float | None
MERGE_GAP_SECONDS = 2.0
MIN_CANDIDATE_SECONDS = 30.0
def to_source_spans(spans, chunk_start: float) -> list[SegmentSpan]
def merge_segments(spans, gap: float = MERGE_GAP_SECONDS) -> list[SegmentSpan]
def candidate_spans(segments, min_length: float = MIN_CANDIDATE_SECONDS) -> list[SegmentSpan]

# ingest/orchestrator.py (변경)
ChunkProcessor = Callable[[str], list[SegmentSpan]]
def stub_processor(audio_path: str) -> list[SegmentSpan]: return []
def process_chunks(...) -> None
    # 성공한 청크의 반환 스팬을 to_source_spans(…, chunk.start_time)로 바꿔 SegmentRecord로 저장 (같은 트랜잭션)

# ingest/pipeline.py — finalize_source (002) 확장, 순서: 상태 결정 → 구간 병합 → 후보 → (ML 020) → 정리(004)
def merge_stored_segments(session, source_id: int) -> list[SegmentSpan]
    # 저장된 구간을 읽어 merge_segments 후 그 작업의 구간을 병합 결과로 교체

# tracklist/service.py (012) 확장
def replace_candidate_tracks(session, source_id: int, spans: list[SegmentSpan]) -> None
    # 그 작업의 method=segment 이면서 title=None인 트랙을 지우고 spans로 다시 만든다
```

## 화면

### `TrackList` (013) 확장
- `title === null`인 행: 곡명 자리에 배지 "곡명 입력 필요"(error-container 토큰 아님 — 경고가 아니라 할 일이므로
  secondary 토큰), "수정" 버튼으로 곡명을 넣는다.

### `ResultHeader` (013) 확장
- `untitledCount > 0`이면 "곡명 미정 N개".
