# 도메인 계약 — TRK 트랙리스트

**책임**: 영상 하나의 트랙(시작 시각 + 곡) 목록을 보관하고, 사람과 기계가 같은 목록을 함께 고치게 한다.
기계(SEG·REC)가 만든 트랙을 사람이 고친 내역은 정정 데이터로 남긴다.
**상태**: 012(트랙 API), 013(편집 화면), 016(정정 기록), 026(트랙 메모), 027(챕터 줄)에서 구현.

## 용어

| 용어 | 뜻 |
|---|---|
| 트랙(Track) | 결과 화면의 한 줄. DESIGN.md의 `SetlistEntry` |
| 후보 트랙 | 곡명이 비어 있는 트랙 (`title = null`). 구간 분류가 만든다 |
| 출처(method) | 트랙을 누가 만들었나: `manual` 사람, `segment` 구간 분류, `embedding` 곡 인식 |
| 정정(Correction) | 기계가 만든 트랙(`method != manual`)을 사람이 고치거나 지운 기록 |

## 엔티티

### Track
필드는 [erd.md](../../erd.md#tracks--012).

불변식 (API가 422로 강제)
- kind는 song(기본) / chapter(027). chapter는 title 필수·artist/confidence null·method manual. 기계 song→chapter 수정도 변경 전 method로 정정 기록을 남긴다.
- 곡 수·가창시간은 song만 센다. chapter는 비노래 표식이다.
- `startTime ≥ 0`.
- `endTime`이 있으면 `endTime > startTime`.
- 영상 길이(`sources.duration_seconds`)를 알면 `startTime < 길이`, `endTime ≤ 길이`.
- `title`, `artist`는 앞뒤 공백을 지운 뒤 1~200자. 빈 문자열은 받지 않는다(지우려면 `null`).
- `note`는 앞뒤 공백을 지운 뒤 최대 200자(026). 지운 결과가 빈 문자열이면 에러가 아니라 `null`로 저장한다
  — `title`/`artist`와 다르게 빈 값을 보내도 받아 준다(사용자가 메모를 비우는 쪽이다).
- `confidence`는 0~1. 사람이 만들거나 고친 값에는 넣지 않는다.
- 사람이 직접 추가한 트랙은 `method = manual`, `confidence = null`.
- 사람이 기계 song 트랙을 고쳐도 `method`는 그대로 둔다 (chapter 전환은 위 예외) — 정정 기록이 "기계가 무엇을 냈고 사람이 무엇으로
  고쳤는지"를 남긴다(016).

정렬
- 목록은 항상 `startTime` 오름차순, 같으면 `id` 오름차순.

같은 시각 중복
- 막지 않는다. 같은 구간에 후보와 수동 트랙이 함께 있을 수 있고, 사용자가 하나를 지운다.

미확정 노래 후보에 추천을 붙일 수 있다. 로컬 071에서 추천 UUID를 확정하면 트랙과 기존 update 정정 기록을 같은 트랜잭션에 저장한다. 트랙 삭제·재생성과 시작·끝 시각 변경은 그 추천을 함께 지운다.

### TrackCorrection
필드는 [erd.md](../../erd.md#track_corrections--016).
- 기록 대상: 변경 전 `method != manual`인 트랙에 대한 **수정**(`update`)과 **삭제**(`delete`). 수동 트랙의 변경은 기록하지
  않는다(라벨 가치가 없다).
- `before`는 변경 전 값 전체, `after`는 변경 후 값 전체(`delete`는 null).
- 값이 바뀌지 않은 수정은 기록하지 않는다.
- 트랙이 지워져도 기록은 남는다 (`trackId = null`, `sourceId` 유지). 트랙을 지우는 모든 경로 — 사용자 삭제와 시스템의
  후보 재생성(015) — 가 같은 트랜잭션에서 그 트랙을 가리키던 기록의 `track_id`를 비운다. id가 재사용되므로 안 비우면 기록이
  다른 트랙을 가리킨다.
- 시스템이 후보를 지우는 일은 정정이 아니다 — `delete` 기록을 만들지 않는다.
- 기록은 트랙 변경과 같은 트랜잭션에서 남긴다 — 하나만 성공하는 경우가 없다.

## 포트

```python
def list_tracks(session, source_id: int) -> list[TrackRecord]                 # 정렬 규칙 적용
def add_track(session, source: SourceRecord, data: TrackCreate) -> TrackRecord   # method=manual
def update_track(session, source: SourceRecord, track: TrackRecord, data: TrackUpdate, user: UserRecord) -> TrackRecord
def delete_track(session, track: TrackRecord, user: UserRecord) -> None
def replace_candidate_tracks(session, source_id: int, spans: list[SegmentSpan]) -> None   # 015, method=segment, 호출자가 커밋
```
`TrackCreate`/`TrackUpdate`는 pydantic 모델로 요청 모양(범위·길이·null 허용)을 검증하고, 교차 필드·영상 길이 규칙은 service가
`TrackValidationError`로 알린다 — 추가한 값과 수정 후 합친 값에 같은 규칙을 쓴다. `TrackUpdate`는 보낸 필드만 바꾼다(부분 수정).
`replace_candidate_tracks`는 그 작업의 `kind = song`·`method = segment`이면서 `title = null`인 트랙을 지우고, `spans`마다 `kind = song`·`title/artist = null`·`method = segment`·`confidence = 구간 신뢰도` 트랙을 만든다. 곡명이 있는 song 트랙(어느 출처든)과 시간이 겹치는 구간은 건너뛴다 ([segmentation.md](segmentation.md#규칙)). 지우기 전에 그 후보를 가리키던 정정 기록의 `track_id`를 비운다. 커밋하지 않는다 — 끝 상태 처리가 구간 병합·끝 상태와 한 트랜잭션으로 묶는다.
012의 시그니처는 [012 계약](../../../specs/012-track-api/contract.md)이고, `user` 인자는 정정 기록(016)에서 붙는다.

## 외부 계약

| 기능 | 계약 |
|---|---|
| 트랙 조회(타임라인에 포함)·추가·수정·삭제 | [012](../../../specs/012-track-api/contract.md) |
| 편집 화면 | [013](../../../specs/013-track-editor/contract.md) |
| 정정 기록 | [016](../../../specs/016-correction-log/contract.md) |
| 챕터 줄 | [027](../../../specs/027-chapter-track/contract.md) |
| 트랙 메모 | [026](../../../specs/026-track-note/contract.md) |

## 다른 도메인과의 관계

- IDN: 트랙 API는 작업 소유자만, 아니면 404.
- ING: 트랙은 `sources`에 매달린다. 작업 상태와 무관하게 편집할 수 있다(API 기준).
- SEG: 끝 상태가 되면 `singing` 구간마다 후보 트랙을 만든다(015). 트랙을 만드는 곳은 이 도메인의 service 하나다 — 파이프라인은 `replace_candidate_tracks`를 부를 뿐 `TrackRecord`를 직접 만들지 않는다.
- REC (020 로컬 실험 범위): 수락한 새 후보의 title과 artist를 채우고 confidence는 null, method는 embedding으로 저장한다. 운영 REC 초안은 후보 트랙의 `title`·`artist`·`confidence`·`song_id`를 채운다(ML 보류). 채운 뒤 `method = embedding`.
- EXP: 트랙 목록을 읽기만 한다.

## 범위 밖

장르·키 — Post-MVP 후보 ([wireframe-analysis.md](../../wireframe-analysis.md) W-71·W-75).
트랙 메모(W-76)는 026, 챕터(W-75)는 027에서 구현한다. 챕터는 후보 생성/삭제/겹침 판단에서 제외하여 보존한다.
