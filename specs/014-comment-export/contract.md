# 014 계약

## 사용하는 API
없음 — 결과 영역이 가진 트랙 목록과 타임라인 메타데이터만 쓴다.

## 함수 — `frontend/src/lib/export.ts`
[export.md](../../docs/contracts/domains/export.md)의 시그니처·규칙 그대로. 시각 표기는 013의 `lib/timecode.ts`를 쓴다.
```ts
export function formatComment(input: ExportInput): string;
export function toCsv(input: ExportInput): string;
export function exportFileName(sourceTitle: string | null, ext: "txt" | "csv"): string;
```

## 컴포넌트

### `CommentPreview` — `frontend/src/components/comment-preview.tsx` (client)
```ts
type Props = { text: string; onCopy: () => Promise<boolean> };
```
- 제목 "유튜브 댓글용 타임스탬프", 안내 "유튜브 댓글에 붙여넣으면 시각이 재생 링크로 바뀌어요".
- `text`가 비면: "곡명이 있는 트랙을 추가하면 여기에 댓글 형식으로 보여요", "전체 복사" 비활성.
- 아니면 `<pre>`(모노, 선택 가능)에 `text`, 버튼 "전체 복사".
- 복사 결과: 성공 → `role="status"` "클립보드에 복사했어요" 2초 표시. 실패 → `role="alert"` "복사하지 못했어요. 텍스트를 직접 선택해 복사해 주세요".

### `ExportButtons` — `frontend/src/components/export-buttons.tsx` (client)
```ts
type Props = { input: ExportInput };
```
- "TXT 받기": `formatComment` 결과가 비면 비활성. 내용 = `formatComment`, 파일 이름 `exportFileName(…, "txt")`, MIME `text/plain;charset=utf-8`.
- "CSV 받기": 트랙이 0개면 비활성. 내용 = `toCsv`, 파일 이름 `exportFileName(…, "csv")`, MIME `text/csv;charset=utf-8`.
- 다운로드: `Blob` → `URL.createObjectURL` → 임시 `<a download>` 클릭 → `revokeObjectURL`.

### 복사 동작 (공유)
- `copyText(text): Promise<boolean>` — `navigator.clipboard.writeText` 성공 true, 예외·미지원 false.
  `frontend/src/lib/clipboard.ts`.

### 연결
- `ResultArea`: `ExportInput = { tracks, durationSeconds, sourceTitle }`를 만들어 `CommentPreview`·`ExportButtons`에 넘긴다.
- `ResultHeader`: 버튼 "타임스탬프 복사" (`text`가 비면 비활성) → 같은 `copyText`. 결과 알림은 `CommentPreview`와 같은 문구.
