# 091 계약 — 음량 파형과 타임라인

> `[Draft]` 절은 B(090)·D(092)·총괄 합의 전이다. 표시 없는 절은 C 단독 확정안이다. 값·문구·클래스는 구현에서 그대로 복사한다.
> 공통 규칙 [docs/contracts/README.md](../../docs/contracts/README.md#공통-규칙). 색·모양은 075 `ui.ts`, 라벨 색은 079 `SEGMENT_LEGEND`·082 `SEGMENT_FILL`.
> 줄번호는 HEAD `9d066fb` 기준.

## 0. 공용 단위·결측·권한

| 항목 | 정의 |
|---|---|
| 시각 | 초(`number`, 실수), 영상 시작 0. 구간 `[start, end)` (D 092 1절과 같다) |
| 1초 값 | `loudness[k]` = 칸 `[k, k+1)`의 RMS, 0~100 정수, `L = round(clamp((dBFS+60)/60,0,1)×100)` (082). `L=0` = −60dBFS 이하(검열값). 값 1 = 0.6dB |
| 결측 | `loudness === null` → 파형 없음(079 칸 막대). 배열이 `ceil(D)`보다 짧으면 모자란 초는 **데이터 없음**(막대 `null`, 그리지 않음) — 0으로 채우지 않는다. 길면 `ceil(D)` 이후는 무시 |
| D | `timelineEnd(segments, durationSeconds)` (`segments.ts:59-61`). D 092는 `durationSeconds` 결측이면 비율을 `—`로 보이자고 제안 — 파형 축은 지금처럼 `timelineEnd`를 쓴다 |
| 플레이어 | `currentTime: number \| null`(null = 재생 전), `onSeek?: (seconds) => void`(없으면 보기 전용). B 090 1.5와 같은 의미. C는 오디오·영상 요소를 만들지 않는다 |
| 권한 | 화면 안 계산만. API·저장 없음. 공유 화면은 `SegmentTimeline`을 쓰지 않는다(범위 밖) |

## 1. 집계 — 새 파일 `frontend/src/lib/waveform.ts` (C 소유)

```ts
export type BarMethod = "max" | "median" | "rms" | "p95";

// 선형 보간 백분위수(numpy "linear", D 092 3절과 같다). 빈 배열이면 null. p는 0~100.
export function percentile(values: number[], p: number): number | null;

// 1초 값 → 막대 값. first = floor(from), last = ceil(to), count = last - first, n = min(bars, count). 막대 i = 인덱스 [first + floor(i*count/n), first + floor((i+1)*count/n)).
// 그 인덱스 중 loudness 범위 안(0 ≤ k < loudness.length)인 값만 쓴다. 하나도 없으면 null. 반올림하지 않는다.
export function aggregateBars(
  loudness: number[], from: number, to: number, bars: number, method: BarMethod,
): (number | null)[];

// 방송 전체 1초 값의 P5·P95로 표시 높이만 늘린다. hi - lo < 1이면 입력 그대로. null은 null.
// v → clamp((v - lo) / (hi - lo), 0, 1) * 100
export function normalizeRelative(values: (number | null)[], lo: number, hi: number): (number | null)[];

export type Distribution = { p5: number | null; p50: number | null; p95: number | null };
// 계산 증거: raw = loudness 전체, 나머지 = aggregateBars(loudness, 0, loudness.length, bars, method)의 null 아닌 값.
export function compareAggregations(
  loudness: number[], bars: number,
): Record<"raw" | BarMethod, Distribution>;
```

- `last`는 배열 길이로 자르지 않는다. 배열 밖 인덱스는 값으로 쓰지 않을 뿐 칸 수에는 들어간다(→ 결측 막대 `null`).
- **RMS**: 막대의 값마다 `db = v > 0 ? 0.6 * v - 60 : -60`, `p = 10 ** (db / 10)`, `m = mean(p)`,
  결과 = `clamp((10 * Math.log10(m) + 60) / 0.6, 0, 100)`. (1초 RMS의 제곱 평균 = 막대 전체 RMS. `L=0`을 −60dB로 두므로 조용한 칸은 약간 크게 나온다 — RESEARCH.md 2절.)
- **median** = `percentile(…, 50)`, **p95** = `percentile(…, 95)`, **max** = 최댓값.

고정 입력 `V = [0, 100, 50, 50, 10, 20, 30, 40]` (Python으로 검산, 2026-12-22):

| 호출 | 기대 |
|---|---|
| `aggregateBars(V, 0, 8, 4, "max")` | `[100, 50, 20, 40]` |
| `… "median"` | `[50, 50, 15, 35]` |
| `… "p95"` | `[95, 50, 19.5, 39.5]` |
| `… "rms"` | `[94.98284, 50, 16.60488, 36.60488]` (`toBeCloseTo(x, 4)`) |
| `aggregateBars(V.slice(0, 6), 0, 8, 4, "max")` | `[100, 50, 20, null]` |
| `aggregateBars(V, 2, 5, 10, "max")` | `[50, 50, 10]` (칸 3개) |
| `aggregateBars([0, 0], 0, 2, 1, "rms")` | `[0]` |
| `percentile(V, 5)` / `50` / `95` / `percentile([], 50)` | `3.5` / `35` / `82.5` / `null` |
| `compareAggregations(V, 4).raw` | `{ p5: 3.5, p50: 35, p95: 82.5 }` |
| `compareAggregations(V, 4).max` | `{ p5: 23, p50: 45, p95: 92.5 }` (막대 `[20,40,50,100]`) |
| `normalizeRelative([100, 50, 20, 40, null], 3.5, 82.5)` | `[100, 58.86076, 20.88608, 46.20253, null]` |
| `normalizeRelative([10], 50, 50.5)` | `[10]` |

부동소수 비교는 `toBeCloseTo(x, 4)`. 정수 기대는 `toEqual`.

## 2. 표시 기본값 `[Draft — Q1]`

```ts
export const DISPLAY_METHOD: BarMethod = "rms";        // Q1 권장. 확정 전 바꿀 수 있는 상수 하나
export const BAR_PITCH_PX = 4;                         // 막대 하나 + 간격
export const OVERVIEW_BARS = { min: 48, max: 360, fallback: 240 } as const;
export const DETAIL_MAX_BARS = 600;
export const DETAIL_SPANS = [60, 120, 300, 600, 1800] as const;   // 초. 1·2·5·10·30분
export const DEFAULT_DETAIL_SPAN = 600;
```

- 절대 척도: 막대 높이 = 막대 값(0~100) 그대로, 최소 2(082 `max(2, v)` 유지). 상대 정규화는 함수만 두고 화면에 쓰지 않는다(Q1).
- 개요 막대 수 = `clamp(floor(너비px / BAR_PITCH_PX), 48, 360)`, 너비를 모르면 240.
- 상세 막대 수 = `min(DETAIL_MAX_BARS, ceil(span))`. 즉 **1초 = 막대 하나**를 넘지 않는다(10분 보기 600막대, 30분 보기는 600막대에 3초씩).
  상세 너비가 600px보다 좁아도 SVG `preserveAspectRatio="none"`이라 막대가 얇아질 뿐이다 — 1px 미만이면 `min(ceil(span), floor(너비/2))`로 줄인다(AC-19).

## 3. 컴포넌트

### 3.1 `LoudnessBars` — 새 파일 `frontend/src/components/loudness-bars.tsx` (표현 전용)

```ts
type Props = {
  values: (number | null)[];            // 막대 높이 0~100, null = 데이터 없음
  labels: (Segment["label"] | null)[];  // 같은 길이. 막대 색
  from: number; to: number;             // 이 svg가 그리는 시간 범위(초)
  playedUntil: number | null;           // 이 시각보다 앞에서 끝나는 막대는 진하게
  name: string;                         // svg aria-label
  className?: string;
};
```

```
svg role="img" aria-label={name} viewBox="0 0 {N} 100" preserveAspectRatio="none" className={`h-full w-full ${className ?? ""}`}
  막대 i (values[i] !== null 일 때만):
    rect x={i + 0.15} width={0.7} height={h} y={(100 - h) / 2}, h = max(2, values[i])
      className = `${labels[i] === null ? UNCLASSIFIED_FILL : SEGMENT_FILL[labels[i]]}${dim ? " opacity-50" : ""}`
      dim = playedUntil !== null && 막대 끝 시각(from + (i+1)/N × (to-from)) > playedUntil
```

### 3.2 개요 — 새 파일 `frontend/src/components/waveform-overview.tsx`

props: `loudness: number[]`, `segments`, `tracks`, `end`, `currentTime`, `view: { start: number; span: number }`, `onViewChange(start)`, `onSeek?`, `bars: number`.

```
div data-testid="waveform-overview" relative h-12 w-full touch-none (onSeek 있으면 cursor-pointer)
├─ div absolute inset-0 overflow-hidden rounded-lg bg-surface-container
│   ├─ LoudnessBars name="전체 음량 파형" values=aggregateBars(loudness,0,end,bars,DISPLAY_METHOD) labels=막대 가운데 시각의 라벨 playedUntil=currentTime
│   ├─ 보기 창 div data-testid="overview-window" aria-hidden="true" absolute inset-y-0 rounded-md border-2 border-secondary bg-secondary/10 cursor-grab
│   │     style left = view.start/end×100%, width = view.span/end×100%
│   └─ 커서 span aria-hidden="true" absolute inset-y-0 w-0.5 -translate-x-1/2 bg-on-surface (currentTime ≠ null, 0..end로 자름)
└─ 트랙 마커 (082와 같은 button, 클래스·이름·stopPropagation·disabled 그대로, left = start/end×100%)
```
- 포인터: `pointerdown`이 보기 창 위면 **창 끌기** — 움직인 px × end/너비만큼 `onViewChange(clamp(start + Δ, 0, end − span))`, `onSeek` 없음.
  그 밖이면 **누르기** — `pointerup`까지 4px 넘게 움직이지 않았으면 `onSeek?.(t)`(t = x/너비 × end, 0..end) 그리고 `onViewChange(clamp(t − span/2, 0, end − span))`.
  `setPointerCapture`를 쓴다. `pointercancel`이면 아무것도 하지 않는다.

### 3.3 상세 — 새 파일 `frontend/src/components/waveform-detail.tsx`

props: `loudness`, `segments`, `end`, `currentTime`, `view`, `onViewChange`, `onSeek?`, `width: number | null`.

```
div flex flex-col gap-1
├─ div data-testid="waveform-detail" relative h-24 w-full touch-none
│     onSeek 있음: role="slider" tabIndex=0 aria-label="재생 위치" aria-valuemin=0 aria-valuemax={round(end)}
│                  aria-valuenow={round(preview ?? currentTime ?? view.start)} aria-valuetext={formatTimestamp(같은 값, useHours)} className에 FOCUS·cursor-ew-resize
│   ├─ div absolute inset-0 overflow-hidden rounded-lg bg-surface-container
│   │   ├─ LoudnessBars name="상세 음량 파형" (view.start ~ view.start+span)
│   │   ├─ 커서 (082 data-testid="segment-cursor" 그대로, 보이는 범위 안일 때만)
│   │   └─ 미리보기 커서 (preview ≠ null) span data-testid="preview-cursor" aria-hidden absolute inset-y-0 w-0.5 -translate-x-1/2 bg-secondary
│   ├─ 미리보기 시각 (preview ≠ null) div aria-hidden pointer-events-none absolute -top-1 z-20 -translate-x-1/2 -translate-y-full rounded-md bg-secondary px-2 py-1 text-xs font-medium tabular-nums text-on-secondary  "{시각}"
│   └─ 호버 말풍선 (5절, preview가 없을 때만)
├─ 분류 띠 (4절)
└─ 눈금 줄 (082 그대로, 값 = view.start + span×k/4)
```

- **드래그 탐색**: `pointerdown` → `setPointerCapture`, `preview = t(x)`. `pointermove` → `preview = t(x)`. `pointerup` → `onSeek(preview)` **한 번**, `preview = null`.
  `pointercancel`·`lostpointercapture`(up 없이) → `preview = null`, `onSeek` 없음. 클릭(움직임 없음)도 같은 경로로 한 번.
  `t(x) = clamp(view.start + (x / 너비) × span, 0, end)`. 드래그 중 보기 창은 움직이지 않는다(가장자리 자동 스크롤 없음).
- **키보드**(slider일 때): ←/→ = `preview = clamp((preview ?? currentTime ?? view.start) ∓ 5)`, Shift+←/→ = ∓60, Home = 0, End = end.
  미리보기가 보기 범위를 벗어나면 `onViewChange(clamp(preview − span/2))`. Enter·Space → `onSeek(preview)` 한 번, `preview = null`(`preventDefault`). Escape → `preview = null`.
- `onSeek`이 없으면: role·tabIndex·aria-value* 없음, 포인터·키보드 무동작(호버 말풍선은 있음).

### 3.4 확대/축소·따라가기 — `segment-timeline.tsx`가 소유하는 상태

상태: `span`(초), `viewStart`, `follow: boolean`(기본 true).
- 보기 폭 목록 `levels = [...DETAIL_SPANS.filter(s => s < end), end]` (마지막이 "전체"). 기본 = `levels.includes(600) ? 600 : end`.
- 머리 줄 버튼(082 자리 그대로): `축소`(더 긴 폭, 마지막에서 disabled) · 글자 `{폭}` · `확대`(더 짧은 폭, 첫째에서 disabled).
  폭 글자: 60→"1분", 120→"2분", 300→"5분", 600→"10분", 1800→"30분", `end` → "전체".
- 폭이 바뀌면 `viewStart = clamp(중심 − 새 span/2, 0, end − 새 span)`, 중심 = 지금 `viewStart + span/2`.
- **따라가기**: `follow && currentTime ≠ null`이고 `currentTime < viewStart` 또는 `currentTime > viewStart + 0.9 × span`이면
  `viewStart = clamp(currentTime − 0.1 × span, 0, end − span)` (렌더 중 계산 값, 별도 effect 없이). 
- 사용자가 보기 창을 직접 옮기면(개요 창 끌기·키보드로 범위 이동) `follow = false`. 개요 클릭 이동은 그 시각 중심으로 옮기고 `follow = true`.
- 머리 줄에 `button BUTTON_OUTLINE_SM aria-pressed={follow} aria-label="현재 위치 따라가기"` `<LocateFixed aria-hidden className={ICON}/>` — `onSeek`이 있을 때만.
- 082의 "보기 위치" 슬라이더와 배율 글자 `{n}×`는 **없앤다**(개요 보기 창이 대신한다).

AC-8 기대(span 600, end 3600, follow): `currentTime` 1000 → viewStart 940; 1700 → 1640; 창을 끈 뒤 `currentTime` 2500 → 그대로.

## 4. 분류 띠 `[Draft — D 092 6절]`

새 파일 `frontend/src/components/segment-lanes.tsx`. props `segments`, `from`, `to`.
```
div aria-hidden="true" className="flex flex-col gap-0.5"
  라벨마다(순서 EXCLUSIVE_PRIORITY: singing, humming, bgm, talk) div data-testid="lane-{label}" relative h-1.5 rounded-full bg-surface-container
    그 라벨 구간 중 [from, to)와 겹치는 것마다 span absolute inset-y-0 rounded-full {SEGMENT_LEGEND[label].color}
      style left/width = 겹친 부분의 비율
```
- 같은 라벨 구간이 겹치면 겹친 그대로 그린다(투명도 없음 — 같은 색이라 합쳐 보인다). 다른 라벨끼리는 줄이 달라 둘 다 보인다.
- 파형 막대 색(1·3.1절의 `labels`) = 막대 가운데 시각의 `exclusiveLabelAt(segments, t)`(D). D 함수가 들어오기 전에는 082 `labelAt` 그대로(Q2).
- 범례(`ul aria-label="범례"`)에 `미분류` 항목을 맨 뒤에 더한다: 점 `bg-outline-variant`(= `UNCLASSIFIED_FILL`의 bg 짝). `[Draft — Q3]`

## 5. 호버 말풍선 `[Draft — D 명칭]`

상세 위 `pointermove`(누르지 않은 상태)·`pointerleave`. 082 말풍선 클래스 그대로. 글자:
`{formatTimestamp(t, useHours)} · {라벨들} · 음량 {loudness[floor(t)]}`
- 라벨들 = `labelsAt(segments, t)`(D, 우선순위 순)의 `SEGMENT_LEGEND[label].name`을 `" + "`로 이음. 없으면 `미분류`.
- `floor(t)`가 배열 밖이면 `" · 음량 …"` 부분을 뺀다. 음량은 원본 1초 값(집계·정규화 전)이다.
- 개요에는 말풍선을 두지 않는다(좁고 마커와 겹친다).

## 6. 반응형 — 새 파일 `frontend/src/lib/use-element-width.ts`

```ts
export function useElementWidth<T extends HTMLElement>(): [ref: React.RefObject<T | null>, width: number | null];
```
`ResizeObserver`가 있으면 `contentRect.width`를 반올림해 상태로, 없으면 `null`. 언마운트 때 `disconnect`.

## 7. `SegmentTimeline` 조립 (`segment-timeline.tsx`, C 소유)

props는 지금 그대로(`segments`, `durationSeconds`, `currentTime`, `onSeek?`, `loudness?`, `tracks?`) — `result-area.tsx`(B) 변경 없음.
```
section aria-label="감지 구간" (079·082 그대로)
├─ 머리 줄: h2 · 범례(+미분류) · [loudness 있음] 축소 · 폭 글자 · 확대 · 따라가기
├─ loudness 있음 → WaveformOverview → WaveformDetail(분류 띠·눈금 포함)
├─ loudness 없음 → 082 칸 막대·커서·마커·말풍선·눈금 그대로 (배율 버튼 없음 — 082와 달리 확대/축소는 파형에서만)  [Q: 아래 메모]
├─ 안내 p: onSeek 있음 → "파형을 누르거나 끌어서 놓으면 그 시각으로 이동해요" (음량 없으면 079 문구 "막대를 누르면 그 시각으로 이동해요" 그대로)
└─ 비율 칸 (079 그대로. D 092 X2-BC 확정 뒤 T14에서 바꾼다)
```
메모: 음량 없는 작업의 칸 막대에서 082 배율(1·2·4·8)을 유지할지 — 권장: **유지**(회귀 최소, AC-16). 이 경우 082 코드 경로를 그대로 두고 음량이 있을 때만 새 경로로 간다.

## 8. 사용자 문구 (한국어, 그대로 복사)

| 위치 | 문구 |
|---|---|
| 개요 svg | 전체 음량 파형 |
| 상세 svg | 상세 음량 파형 |
| 상세 슬라이더 | 재생 위치 (이름), 값 글자 = 시각 |
| 보기 폭 | 1분 / 2분 / 5분 / 10분 / 30분 / 전체 |
| 버튼 | 확대 / 축소 / 현재 위치 따라가기 |
| 말풍선 | {시각} · {라벨 + 라벨} · 음량 {n} / 미분류 |
| 범례 | 미분류 (추가) |
| 안내 | 파형을 누르거나 끌어서 놓으면 그 시각으로 이동해요 |

## 9. 공용 계약 제안 (총괄·B·D 조율, 이번 단계 편집 안 함)

| 항목 | 제안 | 단위·분모·결측·권한 | 소유 |
|---|---|---|---|
| 재생 props | `currentTime`·`onSeek(seconds)` 유지. 드래그는 C 내부 미리보기, 놓을 때 `onSeek` 한 번. 090 `seek play:false`·`allowSeekAhead`는 C에 불필요 | 초, null=재생 전 | B 정의, C 소비 |
| 재생 상태 | 1단계는 받지 않음(Q4). 필요 시 `playbackStatus?: Playback["status"]`를 `lib/player.ts`(B)에서 import | — | B(`result-area.tsx` 한 줄) |
| 배타 라벨·겹침 | `exclusiveLabelAt`·`labelsAt`·`EXCLUSIVE_PRIORITY`를 `segments.ts`(D)에서 import. C가 같은 함수를 만들지 않음 | 시각 t, `[start,end)` | D |
| 미분류 이름·색 | "미분류" 하나로 통일(082 "분류 안 됨" 대체), 색 `outline-variant`. D가 `UNCLASSIFIED_LEGEND = { name: "미분류", color: "bg-outline-variant" }`를 `SEGMENT_LEGEND` 옆에 두는 안 | — | D(`segments.ts`), Q3 |
| 비율 칸 | D 6절 `percentOf(exclusive, D)` + `미분류 N%`, D 결측 `—`, 하단 문구 "분류된 시간 기준" → "영상 길이 기준" | 분모 D, 반올림만·합 보정 없음 | D 정의, C 표시(T14) |
| 음량 길이 | `loudness.length` vs `ceil(D)` 차이는 D `loudness_alignment`로 기록. C는 모자란 초를 결측으로 그림(0 아님) | 초 칸 | D·A(기록) |
| 계산 증거 | AC-20: `compareAggregations(값, 240)` 결과를 A의 MLflow 리포트 아티팩트(음량 데이터 옆)에도 남기는 안 | 0~100 척도, 막대 수 명시 | A(기록), C(정의) |
| 0.1초 | 후속 스펙. `ingest/loudness.py`(C 후보)·DB(총괄)·API(총괄)·`pipeline.py`(A) | 값 10배 | 총괄 결정 |
| 의존성 | 없음(외부 파형 라이브러리 도입 안 함). `package.json`·락파일 변경 없음 | — | — |
