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
| method | `"manual"` \| `"segment"` \| `"embedding"` (`TrackMethod`, `db/models.py`의 `StrEnum`) |

> 2026-11-13 026에서 갱신: `note: string | null` 필드 추가(트랙 메모). `TrackCreate`·`TrackUpdate` 요청에도
> `note`가 추가된다 — 상세는 [026 계약](../026-track-note/contract.md).

## `POST /jobs/{jobId}/tracks`
- 요청 `TrackCreate`
  ```json
  {"startTime": 874, "endTime": 1096, "title": "사건의 지평선", "artist": "윤하"}
  ```
  | 필드 | 필수 | 규칙 |
  |---|---|---|
  | startTime | 예 | ≥ 0 (NaN·무한대 불가), 영상 길이를 알면 < 길이 |
  | endTime | 아니오 | > startTime, 영상 길이를 알면 ≤ 길이 |
  | title | 예 | 앞뒤 공백 제거 후 1~200자 |
  | artist | 아니오 | 앞뒤 공백 제거 후 1~200자 (빈 문자열 불가 — 생략하거나 null) |
  모르는 키는 거절한다(`extra="forbid"`) — `method`·`confidence`를 실어 보내도 조용히 무시하지 않고 422.
- 응답 `201` `TrackOut` (`method: "manual"`, `confidence: null`)
- 에러: 422 (검증), 404, 401

## `PATCH /jobs/{jobId}/tracks/{trackId}`
- 요청 `TrackUpdate` — 보낸 키만 적용 (`model_fields_set` 기준).
  | 필드 | null 허용 | 규칙 |
  |---|---|---|
  | startTime | **아니오** | 위와 같음 |
  | endTime | 예 (지우기) | 적용 후 값 기준 > startTime |
  | title | **아니오** | 1~200자 |
  | artist | 예 (지우기) | 1~200자 |
- 빈 본문 `{}`은 아무것도 바꾸지 않고 `200`으로 현재 트랙을 돌려준다.
- 응답 `200` `TrackOut`. `method`·`confidence`는 바꾸지 않는다.
- 에러: 422, 404, 401

## `DELETE /jobs/{jobId}/tracks/{trackId}`
- 응답 `204` (본문 없음). 에러: 404, 401

## 422 에러 본문

검증 위치는 두 곳이고, 본문 모양이 다르다 (공통 규칙의 422 참고).

| 규칙 | 검증하는 곳 | `detail` |
|---|---|---|
| 필수 키 없음, 타입 틀림, `startTime < 0`·NaN, 공백뿐이거나 200자 초과인 `title`/`artist`, `title: null`·`startTime: null`, 모르는 키 | pydantic (`TrackCreate`·`TrackUpdate`) | 배열 (FastAPI 기본) |
| 합친 결과가 `endTime ≤ startTime` | 도메인 (`TrackValidationError`) | `"endTime must be greater than startTime"` |
| 영상 길이를 알고 `startTime ≥ 길이` | 도메인 | `"startTime must be less than the video duration"` |
| 영상 길이를 알고 `endTime > 길이` | 도메인 | `"endTime must not exceed the video duration"` |

도메인 규칙은 한 함수가 **추가할 값 / 수정 후 합친 값** 둘 다에 같은 방식으로 적용한다. 영상 길이를 모르면(`duration_seconds`가 null) 길이 규칙은 건너뛴다.
위 순서대로 처음 걸린 규칙 하나만 돌려준다.

## `GET /timeline/{videoId}` (변경)
- 응답에 `"tracks": [TrackOut, …]` 추가 (시작 시각, id 순).

## `GET /jobs` (변경)
- 각 항목에 `"trackCount": int` 추가 (곡명 없는 후보 포함 전체 트랙 수).

## 내부 인터페이스 — `src/setlister/tracklist/`

```python
# tracklist/schemas.py  — pydantic, 요청 모양 검증(위 표의 첫 행). camelCase alias. 교차 필드·영상 길이 규칙은 service가 한다.
class TrackCreate(BaseModel): ...
class TrackUpdate(BaseModel): ...   # 보낸 키 = model_fields_set. startTime·title은 null 불가, endTime·artist는 null로 지움

# tracklist/service.py
def list_tracks(session, source_id: int) -> list[TrackRecord]
def add_track(session, source: SourceRecord, data: TrackCreate) -> TrackRecord
def update_track(session, source: SourceRecord, track: TrackRecord, data: TrackUpdate) -> TrackRecord
def delete_track(session, track: TrackRecord) -> None
class TrackValidationError(ValueError): ...   # 라우터가 422로 바꾼다 (영상 길이 초과, endTime ≤ startTime 등)
```
- `TrackRecord`와 `TrackMethod`(`StrEnum`)는 `db/models.py`에 둔다 (모든 ORM 모델·상태값은 한 곳). `method`는 `Source.status`처럼
  `Enum(..., native_enum=False, values_callable=…)`로 VARCHAR에 값 그대로 저장한다.
- `tracklist`는 `setlister.api`를 import하지 않는다 (`tests/test_architecture.py`가 막는다). 응답 모델 `TrackOut`은 `api/schemas.py`.
- 라우터: `api/routers/tracks.py`. 작업 소유권 확인(`get_current_user` + 없거나 남의 것이면 404)과 트랙이 그 작업 소속인지 확인(아니면 404)만 하고,
  나머지는 `tracklist.service`에 넘긴 뒤 `TrackValidationError`를 `HTTPException(422, detail=str(error))`로 바꾼다.
- **등록**: `api/main.py`의 `app.include_router(tracks.router)`, prefix `/jobs/{job_id}/tracks` (CONTRIBUTING 4.1).
  012 구현 당시엔 `main.py`를 다른 브랜치(023)가 고치고 있어 `jobs.py`가 포함했고, 023 병합 뒤 옮겼다 (경로·동작 동일).
- 새 테이블은 `Base.metadata.create_all`이 시작 시 만든다. 기존 테이블의 컬럼 변경은 없다.
