# 016 계약

## API
외부 계약 변화 없음. `PATCH`·`DELETE /jobs/{jobId}/tracks/{trackId}`(012)의 응답은 그대로이고, 부수 효과로
정정 기록이 생긴다. 정정 기록을 읽는 API는 없다 (평가 스펙에서 필요해질 때).

## 기록 형식
`before_json` / `after_json`은 `JSON` 열(SQLAlchemy `JSON`, SQLite에는 텍스트로 저장)이고, 값은 아래 키를 가진 JSON 객체다.
키는 `tracks` 열 이름(snake_case)과 같다 — 내부 라벨 데이터라 camelCase 응답 규칙을 따르지 않는다.
```json
{"start_time": 872.0, "end_time": 1094.5, "title": null, "artist": null, "confidence": 0.91, "method": "segment"}
```
> 2026-11-13 026에서 갱신: 스냅샷에 `note` 키 추가 (`{..., "note": null, ...}`) — 상세는
> [026 계약](../026-track-note/contract.md).

| 상황 | action | track_id | before_json | after_json |
|---|---|---|---|---|
| 기계 트랙 수정 (값이 바뀐 경우만) | `update` | 그 트랙 | 수정 전 | 수정 후 |
| 기계 트랙 삭제 | `delete` | null | 삭제 전 | null |
| 수동 트랙 수정·삭제 | 기록 없음 | | | |
| 값이 바뀌지 않는 수정 | 기록 없음 | | | |
| 시스템이 후보를 지움 (015 `replace_candidate_tracks`) | 기록 없음 | | | |

`user_id` = 요청자, `source_id` = 트랙의 작업, `created_at` = 기록 시각(UTC, API로 나가지 않는다).

## 끊어진 `track_id` 방지 (R7)
SQLite는 `PRAGMA foreign_keys`가 꺼져 있으면 외래 키를 강제하지 않고(이 프로젝트는 켜지 않는다: `db/database.py`), `tracks`에
AUTOINCREMENT가 없어 지운 id가 곧 다시 쓰인다. 그래서 트랙을 지우는 **모든** 코드 경로가 같은 트랜잭션에서 그 트랙을 가리키는
`track_corrections.track_id`를 NULL로 만든다.

| 지우는 곳 | 하는 일 |
|---|---|
| `tracklist.service.delete_track` (사용자 삭제) | (기계 트랙이면 `delete` 기록 추가) + 그 트랙을 가리키던 기록 전부 `track_id = null` |
| `tracklist.service.replace_candidate_tracks` (시스템 삭제) | 지울 후보(`method=segment`, `title is null`)를 가리키던 기록 전부 `track_id = null`. `delete` 기록은 만들지 않는다 |

사용자가 시각만 고친 후보가 재생성으로 지워지면 그 `update` 기록은 `track_id = null`, `source_id`는 그대로 남는다.

## 내부 인터페이스

```python
# db/models.py
class CorrectionAction(StrEnum): UPDATE = "update"; DELETE = "delete"   # 열: varchar, 값 = erd.md
class TrackCorrectionRecord(Base): ...   # erd.md track_corrections; before_json/after_json: Mapped[dict[str, JsonValue]]

# tracklist/schemas.py
class TrackSnapshot(BaseModel):          # frozen, extra="forbid" — 트랙 값 6개 전체
    start_time: float; end_time: float | None; title: str | None
    artist: str | None; confidence: float | None; method: TrackMethod
# 쓸 때 snapshot.model_dump(mode="json"), 읽을 때 TrackSnapshot.model_validate(record.before_json)로 좁힌다.

# tracklist/service.py (012) 변경 — 시그니처에 user 추가
def update_track(session, source, track, data: TrackUpdate, user: UserRecord) -> TrackRecord
def delete_track(session, track, user: UserRecord) -> None
    # method != manual이면 TrackCorrectionRecord를 같은 세션에 add한 뒤 한 번에 commit
def replace_candidate_tracks(session, source_id, spans) -> None   # 015 — 지우기 전에 정정 기록의 track_id를 NULL로
```
라우터는 `get_current_user`의 사용자를 넘기기만 한다. 검증 실패(`TrackValidationError`)는 기록을 add하기 전에 일어나므로 아무것도
남지 않는다. 트랙 변경과 기록은 한 번의 `session.commit()`으로 저장돼, 기록 저장이 실패하면 트랙 변경도 반영되지 않는다.
