# 015 계약

공통 규칙은 [docs/contracts/README.md](../../docs/contracts/README.md#공통-규칙). 도메인 규칙(라벨·병합·후보·재처리·모델 기록)은
[segmentation.md](../../docs/contracts/domains/segmentation.md), [tracklist.md](../../docs/contracts/domains/tracklist.md)가 기준이다.

## API

### `GET /timeline/{videoId}` (변경)
`segments`의 의미가 **청크 목록 → 구간 분류 결과**로 바뀐다. 결과 화면(`JobView`)은 이 필드를 쓰지는 않지만 본문 가드가 모양을 검사한다
(011) — 가드를 구간 모양으로 같이 바꾼다.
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
| segments[].startTime, endTime | number (영상 기준 초) |
| segments[].label | `"singing"` \| `"humming"` \| `"talk"` \| `"bgm"` (`SegmentLabel`, `db/models.py`의 `StrEnum`) |
| segments[].confidence | number \| null |

- 순서는 `startTime` 오름차순, 같으면 `id`. 작업이 끝나기 전에는 병합 전 구간(청크별 원본)이 보일 수 있고, 끝 상태가 되면 병합된 구간이다.
- 구간이 없으면 `[]` (청크 분할 전, 스텁 처리기, 노래 없는 영상).
- `model`·`chunk_index`는 내부 기록이라 응답에 없다. 응답에 날짜시간 필드는 없다 (생기면 `UtcDateTime`).
- 이 변경은 청크 목록을 읽던 기존 테스트(`tests/test_timeline.py`의 청크 기반 두 개)를 바꾼다 — `tasks.md`의 "기존 테스트 변경".

## 내부 인터페이스

```python
# src/setlister/db/models.py
class SegmentLabel(StrEnum): SINGING = "singing"; HUMMING = "humming"; TALK = "talk"; BGM = "bgm"
class SegmentRecord(Base):  # segments — docs/erd.md. source_id, chunk_index|None, start_time, end_time, label, confidence|None, model

# src/setlister/segmentation/spans.py  (새 도메인 패키지 — 모델과 무관한 순수 로직, setlister.api를 import하지 않는다)
class SegmentSpan(BaseModel): start: float; end: float; label: SegmentLabel; confidence: float | None; model: str   # frozen, 검증, 피클 가능
MERGE_GAP_SECONDS = 2.0   # 018이 10.0으로 바꿨다 (segmentation.md)
MIN_CANDIDATE_SECONDS = 30.0
def to_source_spans(spans: list[SegmentSpan], chunk_start: float) -> list[SegmentSpan]
def merge_segments(spans: list[SegmentSpan], gap: float = MERGE_GAP_SECONDS) -> list[SegmentSpan]   # 시작 시각순으로 돌려준다
def candidate_spans(segments: list[SegmentSpan], min_length: float = MIN_CANDIDATE_SECONDS) -> list[SegmentSpan]

# src/setlister/segmentation/store.py  (DB 접근 — 커밋은 호출자)
def replace_chunk_segments(session, source_id: int, chunk_index: int, spans: list[SegmentSpan]) -> None
def merge_stored_segments(session, source_id: int) -> list[SegmentSpan]
def list_segments(session, source_id: int) -> list[SegmentRecord]

# src/setlister/ingest/orchestrator.py (변경)
ChunkProcessor = Callable[[str], list[SegmentSpan]]      # 모듈 최상위 함수 — ProcessPool 경계를 넘는다 (ML 자리, 018이 끼운다)
def stub_processor(audio_path: str) -> list[SegmentSpan]: return []
def process_chunks(session, chunks, processor=stub_processor, executor_factory=ProcessPoolExecutor) -> None
    # 성공한 청크: replace_chunk_segments(session, source_id, chunk_index, to_source_spans(spans, chunk.start_time or 0.0))
    # 청크 상태 변경과 같은 트랜잭션(마지막 한 번의 commit). DB는 메인 프로세스만 쓴다 — 워커는 스팬만 돌려준다.

# src/setlister/ingest/pipeline.py — finalize_source (002 → 015로 확장)
def finalize_source(session, source) -> None
    # 1. spans = merge_stored_segments(session, source.id)
    # 2. replace_candidate_tracks(session, source.id, candidate_spans(spans))
    # 3. 청크 상태로 done/partial/failed 결정 (002 표)
    # 4. session.commit()    ← 1~3이 한 트랜잭션: 중간에 죽으면 상태도 후보도 바뀌지 않고, 재시작이 처음부터 다시 한다
    # 5. [ML 020 자리]
    # 6. remove_source_dir(source.id)   (004, 항상 마지막)
    # 첫 처리(`_extract_chunks_and_finish`)와 재시작 재처리(`resume.reprocess_sources`)가 같은 `finalize_source`를 쓴다.

# src/setlister/tracklist/service.py (012 확장)
def replace_candidate_tracks(session, source_id: int, spans: list[SegmentSpan]) -> None
    # 그 작업의 method=segment·title=None 트랙을 지우고, 곡명 있는 트랙과 겹치지 않는 spans마다 후보를 만든다. 커밋하지 않는다.
```

### 재시작 재처리 (003)와의 관계
`recover_incomplete_sources`는 done 아닌 청크만 `pending`으로 되돌리고 `reprocess_sources`가 그 청크만 다시 돌린다. 이미 `done`인 청크의 구간은
저장돼 있고(청크 처리 결과와 청크 상태가 한 커밋), 다시 돌린 청크는 `replace_chunk_segments`가 자기 이전 구간만 바꾼다. 그다음 같은
`finalize_source`가 전체를 병합하므로 중복이 생기지 않는다.

## 화면

### `lib/segments.ts` (새)
```ts
export type Segment = { startTime: number; endTime: number; label: "singing" | "humming" | "talk" | "bgm"; confidence: number | null };
export function isSegmentList(value: unknown): value is Segment[];   // 모든 필드 검사, 라벨은 위 네 값만
```
`JobView`의 타임라인 가드가 `segments`에 `isSegmentList`를 쓴다 (`Array.isArray`만 보던 것을 바꾼다). 모양이 틀리면 011과 같은 "작업 상태를 불러오지 못했어요".

### `TrackList` (013) 확장
- `title === null`인 행: 곡명 자리에 배지 "곡명 입력 필요" — 경고가 아니라 할 일이라 error 토큰을 쓰지 않고 `secondary` 토큰
  (`border-secondary text-secondary`), `break-keep`. 시각·길이·"수정"·"삭제"는 그대로다. 버튼의 `aria-label`·편집 폼의 이름에는 기존처럼 "제목 없음"을 쓴다
  (013). 곡명이 있는 행은 바뀌지 않는다.
- "수정"으로 곡명을 넣어 저장하면 배지가 사라진다 (013의 저장 흐름 그대로).

### `ResultHeader` (013) 확장
```ts
type Props = { …013, untitledCount: number };
```
- `untitledCount > 0`이면 메타 줄(`tabular-nums`, `text-on-surface-variant`)에 "곡명 미정 N개" (총 N곡 다음). 0이면 보이지 않는다.
- `JobView`가 `untitledCount = tracks.filter(title === null).length`를 넘긴다. 트랙을 고치면 헤더가 같이 바뀐다 (트랙 상태는 `JobView`가 가진다, 013).
- 내보내기(014)는 바뀌지 않는다: 댓글에는 곡명이 있는 트랙만, CSV에는 후보 포함 전부.
