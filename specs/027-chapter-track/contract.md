# 027 계약

012·013·014·016·026의 공통 규칙은 유지하고 아래만 확장한다.

## API
인증은 setlister_session 쿠키. 기존 작업 소유자만 접근한다.

### POST /jobs/{jobId}/tracks — 201
```json
{"startTime": 0, "title": " 라이브 시작 및 오프닝 ", "kind": "chapter"}
```
응답:
```json
{"id": 7, "startTime": 0.0, "endTime": null, "title": "라이브 시작 및 오프닝", "artist": null, "note": null, "confidence": null, "method": "manual", "kind": "chapter"}
```
| 필드 | 요청 | 응답 타입/nullable | 규칙 |
|---|---|---|---|
| kind | 선택, 기본 song | song 또는 chapter / 불가 | null·다른 값 422 |
| title | 필수 | string 또는 null (song 후보만) | trim 후 1~200자, chapter는 null 불가 |
| artist | 선택, 기본 null | string 또는 null | chapter는 null만 허용 |
| confidence, method | 요청 불가 | number 또는 null / manual·segment·embedding | chapter는 null/manual |
| startTime, endTime, note | 012·026과 같음 | number / number 또는 null / string 또는 null | 기존 시간·메모 규칙 유지 |

### PATCH /jobs/{jobId}/tracks/{trackId} — 200
예: `{"kind":"chapter","artist":null,"title":"토크"}`.
kind 생략은 유지. song→chapter는 저장값+요청을 합쳐 title·artist를 검사한 후 method manual/confidence null로 정규화.
chapter→song은 method manual/confidence null 유지. note·시각은 그대로다. 실패 시 아무것도 바꾸지 않는다.
기계 트랙 전환은 **변경 전** method 기준으로 016 정정 기록을 남긴다.

### GET /timeline/{videoId} — 200
tracks[] 각 항목은 위 응답과 같고 kind 필수. startTime, id 순(기존 규칙).

### GET /jobs — 200
jobs[].trackCount는 kind song인 행만 센다(제목 미정 후보 포함).

### 에러
| 상태 | 조건 | 본문 |
|---|---|---|
| 401 | 비인증 | {"detail":"not authenticated"} |
| 404 | 없거나 남의 작업 | {"detail":"no job with that id"} (timeline은 기존 "no source with that id") |
| 404 | 잘못된 작업의 트랙/트랙 없음 | {"detail":"no track with that id"} |
| 422 | kind enum/null, 제목 요청값 누락·blank/null 등 pydantic 위반 | detail 배열 (FastAPI 기본) |
| 422 | 합친 chapter에 title null | {"detail":"chapter title is required"} |
| 422 | 합친 chapter에 artist 있음 | {"detail":"chapter artist must be null"} |
| 422 | 시간 규칙 위반 | 012 기존 detail |

## 화면
- `frontend/src/components/track-form.tsx`: Props `{jobId: number; onAdded: (track: Track) => void}` 유지.
  모드 버튼 `트랙 추가`/`챕터 추가`(aria-pressed), 기본 song. form aria-label은 선택한 모드 이름.
  chapter 모드 입력: 시작 시각·끝 시각·챕터 제목. artist 없음. `추가` 클릭은 POST에 kind chapter를 포함한다.
  song은 기존 body(kind 생략) 유지. 모드 변경은 입력·오류 초기화, 저장 중 모드/저장 버튼 비활성.
- `frontend/src/components/track-list.tsx`: Props 기존 유지. chapter 제목 앞 🎙️, 편집 제목 라벨 `챕터 제목`, artist 입력 없음.
  시각/메모/저장/취소/삭제·focus는 기존과 같음.
- `frontend/src/lib/tracks.ts`: `TrackKind = "song" | "chapter"`; Track.kind 필수, create/update body.kind 선택.
  isTrack은 종류도 검증. singingSeconds는 song만 계산.
- `frontend/src/components/job-view.tsx`: 결과 헤더 trackCount는 song만 계산.

| 상태 | 표시/동작 |
|---|---|
| 로딩 | 기존 JobView `불러오는 중…`; 저장 중 `추가` 및 모드 버튼 disabled |
| 빈 목록 | 기존 `아직 트랙이 없어요. 곡이 시작한 시각과 곡명을 넣어 추가해 보세요.`와 두 모드 버튼 |
| 에러 | 기존 시각/일반 422·저장 실패 문구, 입력 보존. chapter 도메인 detail도 일반 `입력값을 확인해 주세요` |
| 정상 | 시간순 song/chapter 행, 챕터 🎙️, 댓글 미리보기와 복사·TXT |

## 내보내기
`ExportTrack.kind: "song" | "chapter"` 필수. `formatComment`는 chapter에서 `시각 🎙️ 제목`, note 있으면
`시각 🎙️ 제목 (메모)`. song은 026 그대로, 제목 null 제외. startTime순, 동시각 안정 정렬, 시각 형식은 014 그대로.
CSV는 모든 행을 기존 열로 내보내고 🎙️·kind 열을 새로 넣지 않는다.

## 내부 인터페이스
- models.py: `TrackKind(StrEnum)` SONG/CHAPTER; TrackRecord.kind `_str_enum(TrackKind)`, default=SONG, server_default="song".
- TrackCreate.kind 기본 SONG; TrackUpdate.kind 선택(보낸 null은 거절); TrackOut.kind·TrackSnapshot.kind 필수.
- add_track/update_track는 chapter 교차 필드 규칙을 서비스에서 검증한다. `_check_times` 후 검증하며 title 먼저, artist 다음.
- update_track는 chapter 정규화 후 스냅샷을 만들고 before.method로 정정 여부 판단.
- replace_candidate_tracks: 기존 시그니처 유지, 삭제/겹침 판단은 song만 대상으로, 생성 후보는 기본 SONG.
- snapshot JSON에 snake_case 필드 kind 추가. 이전 JSON 재작성/데이터 마이그레이션 없음.
