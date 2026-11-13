# 026 계약

공통 규칙은 [docs/contracts/README.md](../../docs/contracts/README.md#공통-규칙). 이 문서는 `note` 필드가
012·013·014·016의 기존 계약에 더하는 것만 적는다. 그 문서들의 나머지 규칙(소유권 404, 정렬, 복사·다운로드
동작 등)은 바뀌지 않는다.

## API — 012 `TrackOut`/`TrackCreate`/`TrackUpdate`에 추가되는 필드

### `TrackOut` (응답)
```json
{
  "id": 7,
  "startTime": 874.0,
  "endTime": 1096.0,
  "title": "사건의 지평선",
  "artist": "윤하",
  "note": "감동 레전드 구간 😭",
  "confidence": null,
  "method": "manual"
}
```
| 필드 | 타입 | 설명 |
|---|---|---|
| note | string \| null | 트랙 메모. null = 메모 없음 |

### `POST /jobs/{jobId}/tracks` 요청 (`TrackCreate`)
| 필드 | 필수 | 규칙 |
|---|---|---|
| note | 아니오 | 앞뒤 공백 제거. 지운 결과가 빈 문자열이면 `null`로 저장(에러 아님). 지운 결과가 200자를 넘으면 422 |

### `PATCH /jobs/{jobId}/tracks/{trackId}` 요청 (`TrackUpdate`)
| 필드 | null 허용 | 규칙 |
|---|---|---|
| note | 예 (지우기) | 위와 같음. 키를 안 보내면 그대로, `null`을 보내면 지운다, 공백만 있는 문자열을 보내면 지운 것과 같다(저장값은 `null`) |

- `note`는 `title`/`artist`와 달리 **빈 문자열이 에러가 아니다** — 공백만 있는 값은 조용히 `null`이 된다
  (title·artist는 빈 값이면 422, 지우려면 `null`을 보내야 한다).

### 422 에러 본문 (추가되는 경우만)
| 규칙 | 검증하는 곳 | `detail` |
|---|---|---|
| 지운 `note`가 200자 초과 | pydantic (`TrackCreate`·`TrackUpdate`) | 배열 (FastAPI 기본, `title`/`artist` 길이 초과와 같은 모양) |

도메인 규칙(`TrackValidationError`, 문자열 `detail`)은 `note` 때문에 새로 생기지 않는다 — 교차 필드 규칙이
없기 때문이다.

### `GET /timeline/{videoId}` (변경)
- `tracks[]`의 각 항목에 `note` 포함 (위 `TrackOut`과 같음).

## 정정 기록 (016) — `TrackSnapshot`
```json
{"start_time": 872.0, "end_time": 1094.5, "title": null, "artist": null, "note": null, "confidence": 0.91, "method": "segment"}
```
`before_json`/`after_json`에 `note` 키가 추가된다(snake_case, 다른 스냅샷 필드와 같은 규칙). `note`만 바뀐
수정도 "값이 바뀐 수정"이라 기계 트랙(`method != manual`)이면 정정 기록을 남긴다(016의 기존 규칙 그대로 —
스냅샷 비교에 `note`가 포함되므로 저절로 적용된다).

## 화면 — 013 `TrackList`/`TrackRow` 확장

### `frontend/src/lib/tracks.ts` — `Track`에 `note` 추가
```ts
export type Track = {
  id: number; startTime: number; endTime: number | null;
  title: string | null; artist: string | null;
  note: string | null;                                    // 026
  confidence: number | null; method: "manual" | "segment" | "embedding";
};
export type TrackCreateBody = { startTime: number; endTime?: number; title: string; artist?: string; note?: string };
export type TrackUpdateBody = { startTime?: number; endTime?: number | null; title?: string; artist?: string | null; note?: string | null };
```
`isTrack`은 `note`도 `isStringOrNull`로 검사한다. `TrackCreateBody`는 쓰지 않는다(추가 폼은 메모를 받지
않음 — 아래 참고) — 타입만 미래의 호출자를 위해 넓혀 둔다.

### `TrackRow` (`track-list.tsx`) — 편집 폼에 메모 입력 추가
- `Draft`에 `note: string` 추가. `draftOf`는 `track.note ?? ""`.
- 편집 폼(`<form aria-label="<곡명> 편집">`)에 입력 하나 더: `aria-label="메모"`, `placeholder="선택"`, 모노
  폰트 아님(일반 텍스트 칸, `artist` 입력과 같은 스타일).
- `changesOf`: `after.note !== before.note`면 `body.note = after.note.trim() || null`(비우면 `null`,
  artist와 같은 패턴).
- 보기 모드: 메모가 있으면(`track.note`) `artist` 아래에 메모 텍스트를 보여준다(이탤릭, `text-on-surface-variant`
  톤으로 아티스트와 구분). 없으면 아무것도 렌더링하지 않는다.

### `TrackForm` (`track-form.tsx`) — 변경 없음
추가 폼에는 메모 입력을 두지 않는다(범위 밖, spec.md 결정 참고). 타입은 바뀌지만 이 컴포넌트는 `note`를
보내지 않는다.

## 댓글 내보내기 — 014 `lib/export.ts` 확장

```ts
export type ExportTrack = {
  startTime: number; endTime: number | null;
  title: string | null; artist: string | null; note: string | null;   // 026
  confidence: number | null;
};
```
`Track`은 이미 `ExportTrack`의 상위 집합이라 그대로 넘긴다(변경 없음).

### `formatComment` (변경)
- 한 줄 = `시각 아티스트 - 곡명` (또는 `시각 곡명`), 메모가 있으면(`note !== null`) 그 뒤에 ` (메모)`를
  덧붙인다 — `${시각} ${곡 텍스트} (${note})`.
- 메모가 없으면 지금과 같다(덧붙이지 않음).
- 정렬·후보 트랙 제외·형식 규칙은 바뀌지 않는다.

예 (메모 있는 트랙 1개 포함):
```
00:14:32 윤하 - 사건의 지평선 (감동 레전드 구간 😭)
00:28:10 NewJeans - Hype Boy (Acoustic ver.)
```

### `toCsv` (변경 없음)
메모 열을 추가하지 않는다(범위 밖). `ExportTrack`에 `note`가 생겨도 `toCsv`는 그 필드를 쓰지 않는다.

## 내부 인터페이스 — `src/setlister/tracklist/`

```python
# tracklist/schemas.py
NoteText = Annotated[str, StringConstraints(strip_whitespace=True, max_length=200)]

class TrackCreate(BaseModel):
    ...
    note: NoteText | None = None   # 빈 문자열(공백만)은 검증 후 None으로 정규화

class TrackUpdate(BaseModel):
    ...
    note: NoteText | None = None   # model_fields_set으로 "보냈는지" 판단 (기존 artist와 같은 방식)
```
- `title`/`artist`에 쓰는 `Text`(`min_length=1`)와 달리 `note`는 `min_length` 제약이 없다 — 빈 문자열을
  422로 막지 않고 `None`으로 정규화해야 하기 때문이다. 정규화는 두 모델 모두 `@field_validator("note")`로
  한다(공유 헬퍼 함수 하나를 호출).
- `tracklist/service.py`: `add_track`이 `TrackRecord(..., note=data.note)`를 만든다. `update_track`은
  이미 `data.model_fields_set`을 순회해 `setattr`하므로 `note`가 그 집합에 있으면 자동으로 반영된다 —
  이 함수 자체는 바뀌지 않는다. `_snapshot`(`TrackSnapshot.model_validate`)도 모델에 `note`가 생기면
  자동으로 포함한다.
- `db/models.py`: `TrackRecord.note: Mapped[str | None] = mapped_column(default=None)`.
- `api/schemas.py`: `TrackOut.note: str | None` 추가.
- `tracklist/schemas.py`: `TrackSnapshot.note: str | None` 추가.
- 라우터(`api/routers/tracks.py`)·등록·새 테이블 생성 규칙은 바뀌지 않는다(012와 같음, `note`는 기존
  `tracks` 테이블의 새 칸일 뿐 새 테이블이 아니다 — 기존 로컬 DB에는 수동 반영이 필요하다, spec.md "데이터
  변경" 참고).
