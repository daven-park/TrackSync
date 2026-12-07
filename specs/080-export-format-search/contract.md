# 080 계약 — 댓글 형식 선택 + 트랙 검색

공통 규칙은 [docs/contracts/README.md](../../docs/contracts/README.md#공통-규칙), 내보내기 규칙은 [EXP 도메인 계약](../../docs/contracts/domains/export.md).
색·모양은 075 계약·`ui.ts`, 아이콘은 077 계약 규칙. API 변경 없음.
**배치 규칙**: 복사 카드 제목 줄은 `flex flex-wrap items-center justify-between gap-2`라 375px에서 형식 선택이 제목 아래로 내려간다. 검색칸은 카드 폭(`w-full`).

## `lib/export.ts`

```ts
export type CommentFormat = "standard" | "bracket" | "title-first" | "markdown";
export const COMMENT_FORMATS: { value: CommentFormat; label: string }[] = [
  { value: "standard", label: "00:00 가수 - 제목" },
  { value: "bracket", label: "[00:00] 가수 - 제목" },
  { value: "title-first", label: "00:00 제목 / 가수" },
  { value: "markdown", label: "Markdown 목록" },
];
export function formatComment(input: ExportInput, format: CommentFormat = "standard"): string
```

한 줄 = `{시각 부분} {본문}{메모}`. 시각 문자열 `t = formatTimestamp(startTime, useHours)`(규칙 그대로).

| format | 시각 부분 | song 본문(아티스트 있음 / 없음) | chapter 본문 |
|---|---|---|---|
| standard | `t` | `아티스트 - 곡명` / `곡명` | `🎙️ 제목` |
| bracket | `[t]` | `아티스트 - 곡명` / `곡명` | `🎙️ 제목` |
| title-first | `t` | `곡명 / 아티스트` / `곡명` | `🎙️ 제목` |
| markdown | `- **t**` | `아티스트 - 곡명` / `곡명` | `🎙️ 제목` |

메모가 있으면 본문 뒤에 ` (메모)`. 후보(`title` null) 제외, 시작 시각 오름차순(안정 정렬), `\n`으로 잇고 끝 줄바꿈 없음, 빈 결과는 `""` — 모두 기존 규칙 그대로.

### 형식 예 (AC-1, 영상 길이 15158초)

입력: 챕터 "오프닝" 0초 · 윤하 - 사건의 지평선 872초 · NewJeans - Hype Boy 1690초 메모 "레전드" · 아티스트 없는 Sparks 3940초 · 후보(곡명 null) 2640초.

standard
```
00:00:00 🎙️ 오프닝
00:14:32 윤하 - 사건의 지평선
00:28:10 NewJeans - Hype Boy (레전드)
01:05:40 Sparks
```
bracket
```
[00:00:00] 🎙️ 오프닝
[00:14:32] 윤하 - 사건의 지평선
[00:28:10] NewJeans - Hype Boy (레전드)
[01:05:40] Sparks
```
title-first
```
00:00:00 🎙️ 오프닝
00:14:32 사건의 지평선 / 윤하
00:28:10 Hype Boy / NewJeans (레전드)
01:05:40 Sparks
```
markdown
```
- **00:00:00** 🎙️ 오프닝
- **00:14:32** 윤하 - 사건의 지평선
- **00:28:10** NewJeans - Hype Boy (레전드)
- **01:05:40** Sparks
```

## `lib/tracks.ts`

```ts
export function matchesTrackQuery(track: Track, query: string): boolean
```
`q = query.trim().toLowerCase()`. `q === ""` → `true`. 그 밖에 `track.title`이 null이면 `false`, 아니면 `title`이나 `artist`(있으면)의 `toLowerCase()`가 `q`를 포함하면 `true`.

## 복사 카드 (`frontend/src/components/copy-card.tsx`)

props에 `format: CommentFormat; onFormatChange: (format: CommentFormat) => void`를 더한다(`text`는 이미 고른 형식의 글자를 받는다).
```
section …(그대로)
├─ div flex flex-wrap items-center justify-between gap-2
│   ├─ h2 (그대로: 점 + "유튜브 댓글용 타임스탬프")
│   └─ select aria-label="댓글 형식" value={format}
│         className: h-9 rounded-lg border border-outline-variant bg-surface-container-lowest px-2 text-sm text-on-surface {FOCUS}
│         option ×4  value/label = COMMENT_FORMATS
│         onChange → onFormatChange(값)  — 값은 COMMENT_FORMATS에서 찾아 좁힌다(`as` 단언 없이 `.find`)
├─ CopyButton "전체 복사" (그대로)
└─ 버튼 줄: <ExportButtons input={input} format={format} /> + "직접 곡 추가" (그대로)
```

## 내려받기 버튼 (`frontend/src/components/export-buttons.tsx`)

props `{ input: ExportInput; format?: CommentFormat }`. "TXT 받기"의 글자와 비활성 조건은 `formatComment(input, format)`(생략 시 기본). CSV는 그대로.

## 트랙 목록 (`frontend/src/components/track-list.tsx`)

props에 `query?: string`(기본 `""`)을 더한다.
- 그릴 때만 `tracks.filter((t) => matchesTrackQuery(t, query))`. `useHours`, `onSaved`/`onDeleted`의 `onChange` 계산, 포커스 처리는 **전체 `tracks`** 기준 그대로.
- `tracks.length > 0`이고 걸러진 것이 0개면, 목록 대신 `p className="rounded-xl border border-dashed border-outline-variant bg-surface-container-low p-4 text-on-surface-variant"` "검색과 맞는 트랙이 없어요".
- `tracks.length === 0`의 기존 빈 안내는 그대로.

## 결과 영역 (`frontend/src/components/result-area.tsx`)

- 상태 `format: CommentFormat`(기본 "standard"), `query: string`(기본 "").
- `const comment = formatComment(input, format)` — `CopyCard text={comment} format onFormatChange={setFormat}`, `CommentPreview text={comment}`.
- 트랙 카드: h2 바로 아래에 검색칸, `TrackList query={query}`.
  ```
  div relative
  ├─ <Search aria-hidden="true" className="pointer-events-none absolute top-1/2 left-3 size-4 -translate-y-1/2 text-on-surface-variant"/>
  └─ input type="search" aria-label="트랙 검색" placeholder="곡명, 아티스트 검색" value={query} onChange={…}  className={`${INPUT} pl-9`}
  ```
- 헤더(`job-view.tsx`)의 `formatComment(content.timeline)`은 바꾸지 않는다(기본 형식, R2).

## 도메인 계약 갱신 (스펙 정의 커밋에서 Claude가)

[EXP 도메인 계약](../../docs/contracts/domains/export.md)의 함수 시그니처를 `formatComment(input, format = "standard")`로, "유튜브 댓글 포맷"에 위 형식 표를 더한다.

## 사용자 문구 (한국어, 그대로 복사)

| 위치 | 문구 |
|---|---|
| 형식 선택 | 댓글 형식(이름) / 00:00 가수 - 제목 / [00:00] 가수 - 제목 / 00:00 제목 / 가수 / Markdown 목록 |
| 검색 | 트랙 검색(이름) / 곡명, 아티스트 검색(placeholder) / 검색과 맞는 트랙이 없어요 |

## 내부 인터페이스

- `CommentFormat`·`COMMENT_FORMATS`·`formatComment(input, format?)`(`lib/export.ts`), `matchesTrackQuery`(`lib/tracks.ts`),
  `CopyCard`의 `format`·`onFormatChange`, `ExportButtons`의 `format?`, `TrackList`의 `query?`.
