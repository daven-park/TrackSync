# 014 계약

## 사용하는 API
없음 — 결과 영역이 가진 트랙 목록과 타임라인 메타데이터만 쓴다.

## 함수 — `frontend/src/lib/export.ts`
[export.md](../../docs/contracts/domains/export.md)의 시그니처·규칙 그대로. 시각 표기는 013의 `lib/timecode.ts`(`formatTimestamp`·`hoursFor`)를 **그대로 써서** 다시 구현하지 않는다.
> 2026-10-11 025에서 갱신: `useHoursFor` → `hoursFor`. 훅이 아닌 순수 함수라 `use` 접두어를 떼서 `export.ts`의 별칭(`useHoursFor as hoursFor`)과 사유 주석도 없앴다.
```ts
export type ExportTrack = { startTime: number; endTime: number | null; title: string | null; artist: string | null; confidence: number | null };
// 2026-11-13 026에서 갱신: `note: string | null` 추가, `formatComment`가 메모를 줄 끝에 붙인다 — 026 계약 참고.
export type ExportInput = { tracks: ExportTrack[]; durationSeconds: number | null; sourceTitle: string | null };
export function formatComment(input: ExportInput): string;
export function toCsv(input: ExportInput): string;
export function exportFileName(sourceTitle: string | null, ext: "txt" | "csv"): string;
```
`Track`(013)은 `ExportTrack`의 상위 집합이라 `tracks`에 그대로 넘긴다.

## 클립보드 — `frontend/src/lib/clipboard.ts`
```ts
export function copyText(text: string): Promise<boolean>;  // navigator.clipboard.writeText 성공 true, 예외·미지원 false
```

## 컴포넌트

### `CopyButton` — `frontend/src/components/copy-button.tsx` (client)
미리보기의 "전체 복사"와 헤더의 "타임스탬프 복사"가 함께 쓴다 (버튼 + 결과 알림 한 벌, 복사 동작이 하나).
```ts
type Props = { text: string; label: string; className: string };
```
- `<button>`(이름 = `label`)과 그 옆의 알림 자리. `text`가 빈 문자열이면 버튼은 `disabled`.
- 누르면 `copyText(text)`.
  - 성공 → `role="status"` "클립보드에 복사했어요"를 2초 보여주고 지운다. 2초 안에 다시 누르면 타이머를 새로 시작한다. 언마운트하면 타이머를 지운다.
  - 실패 → `role="alert"` "복사하지 못했어요. 텍스트를 직접 선택해 복사해 주세요" (다음 클릭까지 남는다).
  - 새로 누르면 앞의 알림은 사라진다.

### `CommentPreview` — `frontend/src/components/comment-preview.tsx` (client)
```ts
type Props = { text: string };
```
- 제목 "유튜브 댓글용 타임스탬프", 안내 "유튜브 댓글에 붙여넣으면 시각이 재생 링크로 바뀌어요".
- `text`가 비면: "곡명이 있는 트랙을 추가하면 여기에 댓글 형식으로 보여요"를 `<pre>` 자리에 `<p>`로 보이고 "전체 복사"(`CopyButton`)는 비활성.
- 아니면 `<pre aria-label="댓글 미리보기">`(`font-mono`, `tabular-nums`, 줄바꿈 유지, 선택 가능)에 `text`, 버튼 "전체 복사".

### `ExportButtons` — `frontend/src/components/export-buttons.tsx` (client)
```ts
type Props = { input: ExportInput };
```
- "TXT 받기": `formatComment` 결과가 비면 비활성. 내용 = `formatComment`, 파일 이름 `exportFileName(…, "txt")`, MIME `text/plain;charset=utf-8`.
- "CSV 받기": 트랙이 0개면 비활성(후보 트랙만 있어도 활성). 내용 = `toCsv`, 파일 이름 `exportFileName(…, "csv")`, MIME `text/csv;charset=utf-8`.
- 다운로드: `Blob` → `URL.createObjectURL` → 임시 `<a download>` 클릭 → `revokeObjectURL`.

### 연결
- `JobView`: `ResultArea`에 `sourceTitle`(= `timeline.sourceTitle`)을 더 넘기고, `ResultHeader`에 `commentText`(= `formatComment({ tracks, durationSeconds, sourceTitle })`)를 넘긴다. 트랙 상태는 013처럼 `JobView`가 갖는다.
- `ResultArea`: props `{ jobId, tracks, durationSeconds, sourceTitle, onChange }`. `ExportInput = { tracks, durationSeconds, sourceTitle }`를 만들어 `CommentPreview`(`text = formatComment(input)`)와 `ExportButtons`에 넘긴다.
- `ResultHeader`: props에 `commentText: string`. 버튼 "타임스탬프 복사"(`CopyButton`, `text = commentText`)가 헤더 제목 줄 오른쪽에 있다. 비면 비활성. 알림 문구는 미리보기와 같다.

## 결과 헤더 글꼴 (R7) — `frontend/src/components/result-header.tsx`
- 메타 줄(길이 · 총 N곡 · 총 가창시간 · 분석 완료, 상태 문구·플랫폼 배지 포함)은 본문 폰트 + `tabular-nums` — 줄 컨테이너에 `tabular-nums`, 어느 요소에도 `font-mono`를 쓰지 않는다. 문구·수치 내용은 011·013 그대로다.
- 모노 폰트(`font-mono`)는 두 곳에만 쓴다: 트랙 행의 시각(013, `track-list.tsx`·`track-form.tsx` 입력 포함)과 댓글 미리보기 `<pre>`.
- 이 규칙은 DESIGN.md 11장 "타이포그래피"와 011·013 계약의 해당 줄에 "014에서 갱신" 메모로 남긴다.

## 서버 422 한국어 문구 (R8) — `frontend/src/lib/tracks.ts`
백엔드의 영어 `detail`은 [012 계약](../012-track-api/contract.md#422-에러-본문)의 일부라 바꾸지 않는다. 변환은 `lib/tracks.ts`의 422 처리(`invalid`) **한 곳**에서만 한다.
`TrackResult`의 `invalid.message`는 이제 항상 한국어 문구다 (`failureMessage`·`TrackForm`·`TrackList`는 그대로 `message`를 보여준다).

| 422 `detail` | 화면 문구 |
|---|---|
| `"endTime must be greater than startTime"` | 끝 시각은 시작 시각보다 늦어야 해요 |
| `"startTime must be less than the video duration"` | 시작 시각이 영상 길이를 넘어요 |
| `"endTime must not exceed the video duration"` | 끝 시각이 영상 길이를 넘어요 |
| 위에 없는 문자열 | 입력값을 확인해 주세요 |
| 배열 (pydantic) | 입력값을 확인해 주세요 |
| 그 밖의 모양(숫자 등) | `failed` → "트랙을 저장하지 못했어요" (013과 같음) |

- 위 표의 키 조회에 `Object.prototype` 속성 이름(`"constructor"` 등)이 걸리지 않게 `Map`으로 찾는다.
