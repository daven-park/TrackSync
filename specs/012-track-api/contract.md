# 012 계약

공통: 인증 필요. `jobId`가 없거나 남의 것이면 `404 {"detail": "no job with that id"}`,
트랙이 없거나 그 작업 소속이 아니면 `404 {"detail": "no track with that id"}`.

## 트랙 객체 `TrackOut`
```json
{
  "id": 7,
  "startTime": 874.0,
  "endTime": 1096.0,
  "title": "사건의 지평선",
  "artist": "윤하",
  "confidence": null,
  "method": "manual"
}
```
| 필드 | 타입 |
|---|---|
| id | int |
| startTime | number |
| endTime | number \| null |
| title | string \| null (null = 후보) |
| artist | string \| null |
| confidence | number \| null |
| method | `"manual"` \| `"segment"` \| `"embedding"` |

## `POST /jobs/{jobId}/tracks`
- 요청 `TrackCreate`
  ```json
  {"startTime": 874, "endTime": 1096, "title": "사건의 지평선", "artist": "윤하"}
  ```
  | 필드 | 필수 | 규칙 |
  |---|---|---|
  | startTime | 예 | ≥ 0, 영상 길이를 알면 < 길이 |
  | endTime | 아니오 | > startTime, 영상 길이를 알면 ≤ 길이 |
  | title | 예 | 앞뒤 공백 제거 후 1~200자 |
  | artist | 아니오 | 앞뒤 공백 제거 후 1~200자 (빈 문자열 불가 — 생략하거나 null) |
- 응답 `201` `TrackOut` (`method: "manual"`, `confidence: null`)
- 에러: 422 (검증), 404, 401

## `PATCH /jobs/{jobId}/tracks/{trackId}`
- 요청 `TrackUpdate` — 보낸 키만 적용 (`model_fields_set` 기준).
  | 필드 | null 허용 | 규칙 |
  |---|---|---|
  | startTime | 아니오 | 위와 같음 |
  | endTime | 예 (지우기) | 적용 후 값 기준 > startTime |
  | title | **아니오** | 1~200자 |
  | artist | 예 (지우기) | 1~200자 |
- 응답 `200` `TrackOut`. `method`·`confidence`는 바꾸지 않는다.
- 에러: 422, 404, 401

## `DELETE /jobs/{jobId}/tracks/{trackId}`
- 응답 `204` (본문 없음). 에러: 404, 401

## `GET /timeline/{videoId}` (변경)
- 응답에 `"tracks": [TrackOut, …]` 추가 (시작 시각, id 순).

## `GET /jobs` (변경)
- 각 항목에 `"trackCount": int` 추가 (곡명 없는 후보 포함 전체 트랙 수).

## 내부 인터페이스 — `src/setlister/tracklist/`

```python
# tracklist/schemas.py  — pydantic, 불변식 검증. 영상 길이 검증은 service가 한다.
class TrackCreate(BaseModel): ...
class TrackUpdate(BaseModel): ...

# tracklist/service.py
def list_tracks(session, source_id: int) -> list[TrackRecord]
def add_track(session, source: SourceRecord, data: TrackCreate) -> TrackRecord
def update_track(session, source: SourceRecord, track: TrackRecord, data: TrackUpdate) -> TrackRecord
def delete_track(session, track: TrackRecord) -> None
class TrackValidationError(ValueError): ...   # 라우터가 422로 바꾼다 (영상 길이 초과, endTime ≤ startTime 등)
```
- `TrackRecord`는 `api/models.py`에 둔다 (모든 ORM 모델은 한 곳).
- 라우터: `api/routers/tracks.py` (prefix `/jobs/{job_id}/tracks`), `api/main.py`에 등록.
