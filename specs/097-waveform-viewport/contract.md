# 097 계약 — 개요·상세 보기 창과 탐색

> 값·이름·문구는 구현에서 그대로 복사한다. 줄번호는 HEAD `e20aff1` 기준. 091 `waveform.ts`의 기존 export(`percentile`·`aggregateBars`·
> `compareAggregations`·`normalizeRelative`)는 바꾸지 않는다. 시각은 초(실수), 칸 k = `[k, k+1)`. `clamp(v, lo, hi) = Math.min(hi, Math.max(lo, v))`.

## 0. 단위·결측·플레이어

| 항목 | 정의 |
|---|---|
| `end` | `timelineEnd(segments, durationSeconds)`(`segments.ts:59`, D). 082와 같다 |
| `View` | `{ start: number; span: number }`, 불변식 `0 ≤ start ≤ end − span`, `0 < span ≤ end` |
| 원본 음량 | `loudness: number[]`(API, `isLoudness`로 0~100 정수 확인됨). 바꾸지 않는다. 배열 밖 초 = 결측 → 막대 없음 |
| 막대 값 | `aggregateBars(loudness, from, to, bars, DISPLAY_METHOD)` — 결측은 `null`. 표시 높이 = `max(2, v)`, 절대 척도(정규화 안 함) |
| 재생 시각 | `currentTime: number \| null` — B가 넘긴 값 그대로(090: 재생·버퍼링 중 500ms 폴링). 보간·예측하지 않는다. 표시 때 `[0, end]`로 자른다 |
| 이동 | `onSeek?(seconds)` — B가 `seek` 명령 하나로 바꾼다(090 contract 1.3 "특정 시각 탐색"). C는 한 동작에 최대 한 번 부른다. 없으면 보기 전용 |

## 1. 순수 함수 — `frontend/src/lib/waveform.ts`에 추가 (C)

```ts
export const DISPLAY_METHOD: BarMethod = "rms";      // 091 결정(RMS 잠정·절대 척도)
export const BAR_PITCH_PX = 4;
export const OVERVIEW_BARS = { min: 48, max: 360, fallback: 240 } as const;
export const DETAIL_MAX_BARS = 600;
export const DETAIL_MIN_BAR_PX = 2;
export const DETAIL_SPANS = [60, 120, 300, 600, 1800] as const;   // 1·2·5·10·30분
export const DEFAULT_DETAIL_SPAN = 600;
export const FOLLOW_LEAD = 0.1;   // 넘어간 뒤 커서 위치(범위의 10%)
export const FOLLOW_EDGE = 0.9;   // 이 비율을 넘으면 넘어간다
export const KEY_STEP = 5;
export const KEY_STEP_LARGE = 60;

export type View = { start: number; span: number };

// width가 null이거나 ≤ 0이면 fallback. 아니면 clamp(Math.floor(width / BAR_PITCH_PX), min, max).
export function overviewBarCount(width: number | null): number;
// Math.min(DETAIL_MAX_BARS, Math.ceil(span), width > 0 ? Math.floor(width / DETAIL_MIN_BAR_PX) : ∞). 1초 = 막대 하나를 넘지 않는다.
export function detailBarCount(span: number, width: number | null): number;
// [...DETAIL_SPANS.filter((s) => s < end), end]
export function detailSpans(end: number): number[];
// detailSpans(end).includes(DEFAULT_DETAIL_SPAN) ? DEFAULT_DETAIL_SPAN : end
export function defaultSpan(end: number): number;
// span === end → "전체", 아니면 `${span / 60}분`
export function spanLabel(span: number, end: number): string;
// 지금 중심(view.start + view.span / 2)을 유지: { start: clamp(중심 − span / 2, 0, end − span), span }
export function recenterView(view: View, span: number, end: number): View;
// time이 null이거나 view.start ≤ time ≤ view.start + FOLLOW_EDGE × span이면 view.start.
// 아니면 clamp(time − FOLLOW_LEAD × span, 0, end − span).
export function followViewStart(view: View, time: number | null, end: number): number;
// width ≤ 0이면 view.start. 아니면 clamp(view.start + (clamp(x, 0, width) / width) × view.span, 0, end).
export function timeAtX(x: number, width: number, view: View, end: number): number;
// clamp(start + dx × end / width, 0, end − span). width ≤ 0이면 start.
export function panViewStart(start: number, dx: number, width: number, end: number, span: number): number;
// ArrowRight/ArrowLeft = base ± (shift ? KEY_STEP_LARGE : KEY_STEP), Home = 0, End = end, 그 밖 null. 결과는 clamp(…, 0, end).
export function keyPreview(key: string, shift: boolean, base: number, end: number): number | null;
```

## 2. `LoudnessBars` — 새 파일 `frontend/src/components/loudness-bars.tsx` (표현 전용)

```ts
type Props = {
  values: (number | null)[];             // 막대 값 0~100, null = 결측
  labels: (Segment["label"] | null)[];   // 같은 길이, 막대 색. 097은 막대 가운데 시각의 labelAt(D) — 7절에서 exclusiveLabelAt으로 바꾼다
  from: number; to: number;
  playedUntil: number | null;
  name: string;                          // svg aria-label
};
```
```
svg role="img" aria-label={name} viewBox="0 0 {N} 100" preserveAspectRatio="none" className="absolute inset-0 h-full w-full"
  values[i] !== null 일 때만 rect x={i + 0.15} width={0.7} height={h} y={(100 − h) / 2}, h = max(2, values[i])
    className = (labels[i] === null ? UNCLASSIFIED_FILL : SEGMENT_FILL[labels[i]]) + (dim ? " opacity-50" : "")
    dim = playedUntil !== null && from + ((i + 1) / N) × (to − from) > playedUntil
```
082 `segment-timeline.tsx:81-86`의 rect 좌표 규칙 그대로. `transition`·`animate` 클래스 없음.

## 3. `useElementWidth` — 새 파일 `frontend/src/lib/use-element-width.ts`

```ts
export function useElementWidth<T extends HTMLElement>(): [ref: RefObject<T | null>, width: number | null];
```
`typeof ResizeObserver === "undefined"`면 항상 `null`. 아니면 마운트 때 observe, 콜백마다 `Math.round(entry.contentRect.width)`를 상태로, 언마운트 때 `disconnect()`.

## 4. 개요 — 새 파일 `frontend/src/components/waveform-overview.tsx`

props: `loudness: number[]`, `segments: Segment[]`, `tracks: Track[]`, `end: number`, `currentTime: number | null`, `view: View`,
`onViewChange: (start: number, follow: boolean) => void`, `onSeek?: (seconds: number) => void`.
폭은 내부 `useElementWidth`. 막대 수 = `overviewBarCount(width)`.

```
div ref data-testid="waveform-overview" className="relative h-12 w-full touch-pan-y select-none" (onSeek 있으면 + " cursor-pointer")
├─ div absolute inset-0 overflow-hidden rounded-lg bg-surface-container
│   ├─ LoudnessBars name="전체 음량 파형" from=0 to=end values=aggregateBars(loudness, 0, end, bars, DISPLAY_METHOD)
│   │     labels[i] = labelAt(segments, ((i + 0.5) / bars) × end) playedUntil=currentTime
│   ├─ div data-testid="overview-window" aria-hidden="true" className="absolute inset-y-0 rounded-md border-2 border-secondary bg-secondary/10 cursor-grab"
│   │     style left = `${view.start / end × 100}%`, width = `${view.span / end × 100}%`
│   └─ (currentTime ≠ null) span data-testid="overview-cursor" aria-hidden="true" className="absolute inset-y-0 w-0.5 -translate-x-1/2 bg-on-surface"
│         style left = `${clamp(currentTime, 0, end) / end × 100}%`
└─ 트랙 마커: 082 `segment-timeline.tsx:109-119`의 button 그대로(클래스·aria-label `"{곡명} {formatTimestamp(start, end ≥ 3600)}"`·stopPropagation·disabled), left = start / end × 100%
```

포인터(`setPointerCapture` 사용, x = `clientX − rect.left`, 폭 = `rect.width`):
- `pointerdown`이 `overview-window` 위 → **창 끌기**: `pointermove`마다 `onViewChange(panViewStart(시작 start, x − 시작 x, 폭, end, view.span), false)`. `onSeek` 0번. `onSeek` 없어도 동작한다.
- 그 밖 → **누르기**: `pointerup` 때 누른 뒤 움직임이 4px 이하이면 t = `timeAtX(x, 폭, {start: 0, span: end}, end)`로 `onSeek?.(t)` 한 번, `onSeek`이 있으면 `onViewChange(clamp(t − view.span / 2, 0, end − view.span), true)`. 4px 넘게 움직였으면 아무것도 안 한다.
- `pointercancel`·`lostpointercapture`(up 없이) → 아무것도 하지 않는다.

## 5. 상세 — 새 파일 `frontend/src/components/waveform-detail.tsx`

props: `loudness: number[]`, `segments: Segment[]`, `end: number`, `currentTime: number | null`, `view: View`,
`onViewChange: (start: number, follow: boolean) => void`, `onSeek?: (seconds: number) => void`.
폭은 내부 `useElementWidth`. 막대 수 = `detailBarCount(view.span, width)`. 상태: `preview: number | null`, `hover: { x: number; time: number } | null`.
`useHours = end >= 3600`, 시각 글자 = `formatTimestamp(t, useHours)`.

```
div className="flex flex-col gap-1"
├─ div ref data-testid="waveform-detail" className="relative h-24 w-full touch-pan-y select-none"
│     onSeek 있음: role="slider" tabIndex={0} aria-label="재생 위치" aria-valuemin={0} aria-valuemax={Math.round(end)}
│                  aria-valuenow={Math.round(v)} aria-valuetext={시각(v)}, v = preview ?? currentTime ?? view.start; className + FOCUS + " cursor-ew-resize"
│   ├─ div absolute inset-0 overflow-hidden rounded-lg bg-surface-container
│   │   ├─ LoudnessBars name="상세 음량 파형" from=view.start to=view.start+view.span labels = 막대 가운데 시각의 labelAt playedUntil=currentTime
│   │   ├─ (currentTime이 범위 안) span data-testid="segment-cursor" aria-hidden className="absolute inset-y-0 w-0.5 -translate-x-1/2 bg-on-surface"
│   │   └─ (preview ≠ null) span data-testid="preview-cursor" aria-hidden className="absolute inset-y-0 w-0.5 -translate-x-1/2 bg-secondary"
│   ├─ (preview ≠ null) div aria-hidden className="pointer-events-none absolute -top-1 z-20 -translate-x-1/2 -translate-y-full rounded-md bg-secondary px-2 py-1 text-xs font-medium tabular-nums text-on-secondary" 글자 = 시각(preview)
│   └─ (preview === null && hover ≠ null) 말풍선 — 082 `segment-timeline.tsx:121-127` 클래스 그대로, 글자는 아래
└─ 눈금: 082 `segment-timeline.tsx:130-136` 그대로, 값 = view.start + view.span × k / 4
```
left 비율 = `(t − view.start) / view.span × 100%`.

- **드래그**(onSeek 있을 때): `pointerdown` → capture, `preview = timeAtX(x, 폭, view, end)`. `pointermove`(눌린 동안) → 같은 식으로 갱신. `pointerup` → 놓은 좌표의 `timeAtX(x, 폭, view, end)`로 `onSeek` **한 번**(마지막 move와 좌표가 다르면 놓은 좌표, AC-10 x=400 → 1600), `preview = null`.
  `pointercancel`·`lostpointercapture`(up 없이) → `preview = null`, `onSeek` 0번. 드래그 중 보기 범위는 움직이지 않는다.
- **호버**: 누르지 않은 `pointermove` → `hover = { x: x / 폭, time: timeAtX(…) }`, `pointerleave` → `null`. onSeek 없어도 동작.
  말풍선 = `${시각(t)} · ${라벨 이름} · 음량 ${loudness[Math.floor(t)]}`. 라벨 이름 = `labelAt` 결과의 `SEGMENT_LEGEND[label].name`, 없으면 `미분류`.
  `Math.floor(t)`가 `[0, loudness.length)` 밖이면 `" · 음량 …"`을 뺀다. 음량은 원본 1초 값(집계 전)이다.
- **키보드**(slider일 때): `next = keyPreview(key, shiftKey, preview ?? currentTime ?? view.start, end)`가 null이 아니면 `preventDefault`, `preview = next`,
  `next`가 `[view.start, view.start + view.span]` 밖이면 `onViewChange(clamp(next − view.span / 2, 0, end − view.span), false)`.
  Enter·Space(`preview ≠ null`) → `preventDefault`, `onSeek(preview)` 한 번, `preview = null`. Escape → `preview = null`.
- `onSeek` 없음: role·tabIndex·aria-value* 없음, 드래그·키보드 무동작, 호버 말풍선만.

## 6. 조립 — `segment-timeline.tsx` (C)

props는 지금 그대로(0절). `loudness`가 `null`이면 082 경로(칸 막대·1·2·4·8배·"보기 위치"·안내 "막대를 누르면 그 시각으로 이동해요")를 **한 줄도 바꾸지 않는다**.
`loudness`가 배열이면 새 경로:

- 상태: `span`(기본 `defaultSpan(end)`), `start`(기본 0), `follow`(기본 `true`), `lastTime`(직전 `currentTime`).
- 따라가기: 렌더 중 `currentTime !== lastTime`이면 `lastTime`을 갱신하고, `follow`면 `start = followViewStart({start, span}, currentTime, end)`로 저장한다
  (React "렌더 중 상태 조정" 방식, effect 없음). 그래서 넘어간 뒤 다음 폴링까지 범위가 고정된다(연속 스크롤 아님).
- 머리 줄(082 확대/축소 자리): `축소`(다음 긴 폭, 마지막에서 disabled) · 폭 글자 `spanLabel(span, end)`(082 `{zoom}×` 클래스) · `확대`(다음 짧은 폭, 처음에서 disabled) ·
  onSeek 있을 때 `button BUTTON_OUTLINE_SM aria-pressed={follow} aria-label="현재 위치 따라가기"` `<LocateFixed aria-hidden className={ICON} />`.
  폭이 바뀌면 `{start, span} = recenterView({start, span}, 새 폭, end)`. `follow` 토글을 켜면 다음 렌더부터 따라간다.
- `onViewChange(nextStart, nextFollow)` → `start = nextStart`, `follow = nextFollow`.
- 본문: `WaveformOverview` → `WaveformDetail`. "보기 위치" 슬라이더·`{n}×` 없음.
- 안내 p(onSeek 있을 때): "파형을 누르거나 끌어서 놓으면 그 시각으로 이동해요".
- 범례·비율 칸·"분류된 시간 기준"은 그대로(098에서 바꾼다).

## 7. D 연동 계약 — 098로 넘김 (이 스펙에서 구현 안 함)

D 092 contract 6절 X2-BC를 C 쪽에서 이렇게 받는다. D가 `segments.ts`에 아래를 커밋한 뒤 098 spec-define에서 확정한다.

| 항목 | 규칙 |
|---|---|
| 우선순위 | `EXCLUSIVE_PRIORITY = ["singing", "humming", "bgm", "talk"]`(D). 막대 색 = 막대 가운데 시각의 `exclusiveLabelAt`, 없으면 `UNCLASSIFIED_FILL`. 097의 `labelAt`(배열 첫 구간)을 이것으로 바꾼다. C는 같은 함수를 만들지 않는다 |
| 분류 띠(band) | 새 파일 `segment-lanes.tsx`. 라벨마다 한 줄(우선순위 순), 그 라벨 구간을 `[view.start, view.start + span) ∩ [0, end)`로 잘라 그린다. 같은 라벨 겹침은 합쳐 보이고, 다른 라벨 겹침은 두 줄 모두 칠해진다. `aria-hidden` |
| 겹침(overlap) | 막대 색은 하나(배타), 말풍선은 `labelsAt` 전부를 우선순위 순 `" + "`로. 겹친 시간 따로 표시는 하지 않는다 |
| 결측 — 분류 | 덮는 라벨 없음 = "미분류"(색 `outline-variant`). 실패 청크도 여기 포함(092 5절) |
| 결측 — 음량 | 막대 없음(097 그대로). 말풍선에서 음량 부분 생략 |
| 결측 — 길이 D | 비율 칸 `—`, 색 띠만 |
| 비율 칸 | `percentOf(exclusiveSeconds[label], D)` + 미분류 N%(0초 초과일 때), 합 보정 없음, 하단 문구 "영상 길이 기준" |
| 범례 | 맨 뒤 "미분류" 항목, 점 `bg-outline-variant` |

## 8. 사용자 문구 (그대로 복사)

| 위치 | 문구 |
|---|---|
| 개요 svg | 전체 음량 파형 |
| 상세 svg | 상세 음량 파형 |
| 상세 슬라이더 이름 | 재생 위치 |
| 보기 폭 | 1분 / 2분 / 5분 / 10분 / 30분 / 전체 |
| 버튼 | 확대 / 축소 / 현재 위치 따라가기 |
| 말풍선 | {시각} · {라벨} · 음량 {n} / 미분류 |
| 안내 | 파형을 누르거나 끌어서 놓으면 그 시각으로 이동해요 |

## 9. 바꾸지 않는 것
`segments.ts`(D), `result-area.tsx`·`video-player.tsx`·`lib/player.ts`(B), 091 함수의 시그니처·동작, 백엔드·API·DB, `package.json`·락파일(아이콘 `LocateFixed`는 이미 의존성인 `lucide-react`).
