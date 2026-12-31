# 141 계약

## 1. 댓글 함수 (`frontend/src/lib/export.ts`)

```ts
export type ExportSuggestion = { title: string; artist: string; score?: number | null; lowConfidence?: boolean };

export type ExportTrack = {
  // 기존 필드 그대로 +
  suggestions?: readonly ExportSuggestion[]; // 141, rank 순(API 순서). 공유 화면처럼 없으면 undefined
};

export type CommentOptions = { includeSuggestions?: boolean };

export function formatComment(input: ExportInput, format: CommentFormat = "standard", options: CommentOptions = {}): string;

// 141: 곡명 없는 트랙의 1위 추천이 댓글에 들어갈 만한가 (점수가 숫자이고 lowConfidence가 아님)
export function confidentSuggestion(track: ExportTrack): ExportSuggestion | null;
```

- `confidentSuggestion`: `track.title === null`이고 `track.suggestions?.[0]`이 있고, 그 `score`가 `number`이며 `lowConfidence !== true`면 그 추천, 아니면 `null`.
  점수 기준값(0.80)을 프런트에 다시 쓰지 않는다 — API의 `lowConfidence`(백엔드 `SUGGESTION_CONFIDENCE`)를 따른다.
- `formatComment`: `options.includeSuggestions === true`면 `title === null`인 트랙 중 `confidentSuggestion`이 있는 트랙을
  `{ title: 추천.title, artist: 추천.artist || null }`로 보고 **확정 song과 똑같은 규칙**(형식별 본문, 메모 ` (메모)`, 시간순, `useHours`)으로 줄을 만든다.
  기본(옵션 없음·false)은 지금과 같다.
- `Track`(lib/tracks.ts)의 `suggestions: TrackSuggestion[]`는 `ExportSuggestion`과 모양이 맞아 그대로 넘긴다(새 변환 없음).

예 (standard, 길이 4시간, 00:20:00 트랙은 1위 `Zombie / The Cranberries` 0.956, 00:30:00 트랙은 1위 0.72 `lowConfidence`):

```
00:14:32 윤하 - 사건의 지평선
00:20:00 The Cranberries - Zombie
```

## 2. 다운로드 (`frontend/src/components/export-buttons.tsx`)

`ExportButtons({ input, format, includeSuggestions = false })` — TXT 내용은 `formatComment(input, format, { includeSuggestions })`. CSV는 그대로.

## 3. 댓글 카드 (`copy-card.tsx`, `result-area.tsx`)

- `ResultArea`가 `const [includeSuggestions, setIncludeSuggestions] = useState(true)`를 갖고 `formatComment(input, format, { includeSuggestions })`를 만든다.
- `CopyCard` props에 `includeSuggestions: boolean`, `onIncludeSuggestionsChange: (value: boolean) => void`를 더하고 `ExportButtons`에 넘긴다.
- 체크박스는 형식 `<select>` 바로 아래, 미리보기 위:

```tsx
<label className="flex w-fit cursor-pointer items-center gap-2 text-sm text-on-surface">
  <input type="checkbox" className={`accent-secondary ${FOCUS}`} checked={includeSuggestions}
    onChange={(event) => onIncludeSuggestionsChange(event.target.checked)} />
  추천 곡 포함
</label>
```

- 접근성 이름 `추천 곡 포함`(role `checkbox`). 문구는 이것뿐(설명 문단 없음, 133의 "도움말 없음" 원칙).

## 4. 머리글 복사 (`job-view.tsx`)

`commentText={formatComment(content.timeline, "standard", { includeSuggestions: true })}`.

## 5. 트랙 행 (`track-list.tsx`, `TrackRow` 안 279줄 근처)

`track.title === null`일 때:

| 조건 | 보이는 것 |
|---|---|
| `track.suggestions?.[0]` 없음 | 지금 그대로 `곡명 미확인` 배지 |
| 1위 추천 있음 | 아래 블록 |

```tsx
<div className={`flex min-w-0 flex-col gap-1${top.lowConfidence ? " opacity-60" : ""}`}>
  <p className="flex min-w-0 flex-wrap items-center gap-2">
    <span className="w-fit shrink-0 rounded-full border border-secondary px-2 py-0.5 text-xs font-semibold break-keep text-secondary">추천</span>
    <span className="min-w-0 font-semibold break-words text-on-surface">{top.title}</span>
  </p>
  <p className="text-sm break-words text-on-surface-variant">{top.artist}</p>
  {typeof top.score === "number" && (
    <p className="text-xs text-on-surface-variant">
      <span className="whitespace-nowrap">점수 {top.score.toFixed(2)}</span>
      {top.lowConfidence && <span className="whitespace-nowrap"> · 확신 낮음</span>}
    </p>
  )}
</div>
```

- (T9) 가수와 점수를 다른 줄로 둔다 — 한 줄이면 375px에서 가수 이름·점수가 중간에서 끊겼다(T7·T8 화면). 점수 줄의 `점수 0.72`와 `확신 낮음`은 두 줄로 나뉘지 않게 `whitespace-nowrap` 조각으로 감싼다(T7, 2027-01-01 화면 확인에서 발견).
- 배지 클래스는 기존 `곡명 미확인` 배지와 같다(글자만 `추천`). `track.artist` 줄은 곡명 없는 트랙에선 지금도 null이라 그대로 둔다.
- `추천 곡 N개` 펼치기·라디오·확정 버튼은 바꾸지 않는다. 확정되면 `title`이 생겨 이 블록은 사라진다.
- `candidate-summary.tsx`·`result-header.tsx`의 `곡명 미확인 N개` 집계는 그대로(title null 기준).

## 6. e2e (`frontend/e2e/suggested-comment.spec.ts`, 새 파일)

`song-suggestions.spec.ts`의 시드 방식을 따른다. 끝난 작업에 곡명 없는 트랙 2개를 넣고 추천을 점수와 함께 저장:

- 트랙 A(start 10): `별빛/가수 A` 0.91, `푸른 밤/가수 B` 0.55, `꿈의 끝/가수 C` 0.50
- 트랙 B(start 20): `새벽/가수 D` 0.72, `노을/가수 E` 0.60, `바다/가수 F` 0.40

기대(T9 뒤): 행 A에 `추천`·`별빛`·`가수 A`·`점수 0.91`, 행 B에 `가수 D`·`점수 0.72 · 확신 낮음`. 미리보기(`댓글 미리보기`)에 `가수 A - 별빛` 줄이 있고 `새벽`은 없다.
`추천 곡 포함` 체크 해제 → `별빛` 줄이 사라진다. 콘솔 오류 0. 스크린샷 라이트·다크 375px.
