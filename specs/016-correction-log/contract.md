# 016 계약

## API
외부 계약 변화 없음. `PATCH`·`DELETE /jobs/{jobId}/tracks/{trackId}`(012)의 응답은 그대로이고, 부수 효과로
정정 기록이 생긴다.

## 기록 형식
`before_json` / `after_json`은 아래 키를 가진 JSON 객체 문자열.
```json
{"startTime": 872.0, "endTime": 1094.5, "title": null, "artist": null, "confidence": 0.91, "method": "segment"}
```

| 상황 | action | track_id | before_json | after_json |
|---|---|---|---|---|
| 기계 트랙 수정 | `update` | 그 트랙 | 수정 전 | 수정 후 |
| 기계 트랙 삭제 | `delete` | null | 삭제 전 | null |
| 수동 트랙 수정·삭제 | 기록 없음 | | | |

## 내부 인터페이스

```python
# tracklist/service.py (012) 변경 — 시그니처에 user 추가
def update_track(session, source, track, data: TrackUpdate, user: UserRecord) -> TrackRecord
def delete_track(session, track, user: UserRecord) -> None
    # method != manual이면 TrackCorrectionRecord를 같은 세션에 add한 뒤 한 번에 commit

# api/models.py
class TrackCorrectionRecord(Base): ...  # erd.md track_corrections
```
라우터는 `get_current_user`의 사용자를 넘긴다. 검증 실패(`TrackValidationError`)는 add 전에 일어나므로 기록이 남지 않는다.
