# 098 계약 — 겹친 구간 표시

> 값·이름·문구·클래스는 구현에서 **그대로 복사**한다. 줄번호는 HEAD `e3e7528` 기준. 시각은 초(실수), 구간은 `[startTime, endTime)`.
> `clamp(v, lo, hi) = Math.min(hi, Math.max(lo, v))`. 계산 함수는 `@/lib/segments`(D, 103)에서 import만 한다:
> `EXCLUSIVE_PRIORITY`·`labelsAt`·`exclusiveLabelAt`·`segmentCoverage`·`percentOf`·`SEGMENT_LEGEND`·`SEGMENT_FILL`·`UNCLASSIFIED_FILL`.
> `any`·`@ts-ignore`·응답 좁히기 외 `as` 금지, 새 의존성 없음.

## 0. 소유·불변

| 항목 | 규칙 |
|---|---|
| D 소유 | `frontend/src/lib/segments.ts`·`segments.test.ts` — 0줄 변경. 새 계산이 필요하면 멈추고 D에 요청 |
| B 소유 | `result-area.tsx`·`video-player.tsx`·`lib/player.ts`·`ui.ts` — 0줄 변경. `SegmentTimeline` props 그대로 |
| 원본 음량 | 막대 높이 `max(2, aggregateBars(...))`, 말풍선 음량 `loudness[Math.floor(t)]`(원본) — 097 그대로 |
| 플레이어 | `onSeek` 한 동작 최대 한 번(097 4·5절). 새 오디오·영상 요소 없음 |
| 결측 길이 | `segmentCoverage(segments, durationSeconds) === null` ⇔ D 결측(`null`·≤0·비유한). 타임라인 끝 `end`는 097 그대로 `timelineEnd` |

## 1. 순수 함수 — `frontend/src/lib/waveform.ts`에 추가 (C)

### 1.1 `laneIntervals`

```ts
export type Interval = { start: number; end: number };
export function laneIntervals(segments: Segment[], label: Segment["label"], from: number, to: number): Interval[];
```

1. `label`이 같은 구간마다 `a = Math.max(startTime, from)`, `b = Math.min(endTime, to)`. `b > a`일 때만 남긴다(`NaN`은 비교가 거짓이라 빠진다).
2. `a` 오름차순 정렬.
3. 앞에서부터 합친다: 다음 `a ≤ 현재 end`면(맞닿음 포함) `현재 end = Math.max(현재 end, b)`, 아니면 새 구간.

입력 배열을 바꾸지 않는다. 값(103 contract 4절 `F1_SEGMENTS`를 테스트 파일에 복사 — D 테스트 파일에서 import하지 않는다):

| 입력 | label | from, to | 결과 |
|---|---|---|---|
| F1 | singing | 0, 25.4 | `[{0,5},{8,25.4}]` |
| F1 | talk | 0, 25.4 | `[{6.5,7.5},{10,16}]` (10–15·14–16 합침) |
| F1 | bgm | 0, 25.4 | `[{6,7},{12,14}]` |
| F1 | humming | 0, 25.4 | `[]` (26–27 범위 밖) |
| F1 | singing · talk · bgm | 10, 13 | `[{10,13}]` · `[{10,13}]` · `[{12,13}]` |
| singing 0–5, singing 5–10 | singing | 0, 10 | `[{0,10}]` (맞닿음 합침) |
| singing 3–3, singing `NaN`–5, singing 2–4 | singing | 0, 10 | `[{2,4}]` |
| F1 뒤집은 순서 | talk | 0, 25.4 | F1 talk 결과와 `toEqual` |

### 1.2 `tooltipAnchor`·`TOOLTIP_ALIGN`·`TOOLTIP`

```ts
export type TooltipAlign = "start" | "center" | "end";
export function tooltipAnchor(ratio: number): { left: number; align: TooltipAlign };
export const TOOLTIP_ALIGN: Record<TooltipAlign, string> = { start: "translate-x-0", center: "-translate-x-1/2", end: "-translate-x-full" };
export const TOOLTIP = "pointer-events-none absolute -top-1 z-20 -translate-y-full w-max max-w-[66%] whitespace-normal break-keep rounded-md px-2 py-1 text-xs font-medium";
```

- `r = clamp(ratio, 0, 1)`, `left = r × 100`(%), `align = r < 1/3 ? "start" : r > 2/3 ? "end" : "center"`.
- 값: −0.1 → `{0, "start"}`, 0.25 → `{25, "start"}`, 1/3 → `{100/3, "center"}`, 0.5 → `{50, "center"}`, 0.75 → `{75, "end"}`, 1.2 → `{100, "end"}`.
- 넘침 없음 근거: 폭 W(%)의 말풍선이 왼쪽 맞춤이면 `r < 1/3`이라 오른쪽 여유 `1 − r > 2/3 > 0.66`, 오른쪽 맞춤은 대칭, 가운데는 양쪽 여유 `≥ 1/3 > 0.33`. 최대 폭 66%면 항상 파형 안이다.
  `w-max`는 `left`가 클 때 자동 폭이 남은 폭으로 줄어 한 글자씩 꺾이는 것을 막는다. `break-keep`은 한글을 단어 단위로 줄바꿈한다.
- 색은 호출부가 덧붙인다: 호버 `bg-surface-container-highest text-on-surface`, 미리보기 `bg-secondary tabular-nums text-on-secondary`.

### 1.3 `describeLabels`

```ts
export function describeLabels(labels: readonly Segment["label"][]): string;
```

`labels.length === 0`이면 `"미분류"`, 아니면 `labels.map((l) => SEGMENT_LEGEND[l].name).join(" + ")`. 순서를 바꾸지 않는다(호출부가 `labelsAt` 결과를 넘긴다).
값: `[]` → "미분류", `["singing"]` → "완곡 가창", `["singing", "bgm", "talk"]` → "완곡 가창 + BGM + 대화/소통".

## 2. 분류 띠 — 새 파일 `frontend/src/components/segment-lanes.tsx` (표현 전용)

props: `segments: Segment[]`, `from: number`, `to: number`(상세 보기 `view.start`, `view.start + view.span`).

```
div data-testid="segment-lanes" aria-hidden="true" className="flex flex-col gap-px"
└─ EXCLUSIVE_PRIORITY 중 segments.some(s => s.label === label)인 label마다
   div data-lane={label} className="relative h-1 overflow-hidden rounded-full sm:h-1.5"
   └─ laneIntervals(segments, label, from, to)마다
      span className={`absolute inset-y-0 ${SEGMENT_LEGEND[label].color}`}
           style left = `${(start − from) / (to − from) × 100}%`, width = `${(end − start) / (to − from) × 100}%`
```

- 줄 목록은 보기 범위와 무관하게 전체 구간 기준(이동해도 줄 수가 바뀌지 않음). 빈 줄은 카드 바탕만 보인다(줄 바탕 색 없음 — BGM `surface-container-highest`가 보이게).
- 계산은 `useMemo(() => …, [segments, from, to])` 하나. 높이: 줄 4개면 4px×4 + 1px×3 = 19px(< 640px), 6px×4 + 3 = 27px.

F1·`from` 0·`to` 25.4 기대(left·width, `parseFloat` 뒤 `toBeCloseTo(x, 3)`):

| 줄 | span |
|---|---|
| singing | (0, 19.685) · (31.496, 68.504) |
| humming | 없음 |
| bgm | (23.622, 3.937) · (47.244, 7.874) |
| talk | (25.591, 3.937) · (39.370, 23.622) |

## 3. 개요·상세

### 3.1 `waveform-overview.tsx`

- `labelAt` import 제거. `const { values, labels } = useMemo(() => { const values = aggregateBars(loudness, 0, end, bars, DISPLAY_METHOD);
  return { values, labels: values.map((_, i) => exclusiveLabelAt(segments, ((i + 0.5) / values.length) * end)) }; }, [loudness, segments, end, bars])`.
- **분모 = `values.length`**(`bars` 아님). `aggregateBars`는 `n = Math.min(bars, Math.ceil(to) − Math.floor(from))`개를 돌려주고, `LoudnessBars`는 막대 `i`를
  `viewBox 0 0 values.length` 안 `x = i + 0.15`에 그리며 `playedUntil`도 `from + ((i + 1) / values.length) × (to − from)`로 잰다. 라벨 시각도 같은 분모여야 그려진 막대 가운데와 맞는다.
  끝 240초 이상(폭 `null`·막대 240)이면 `values.length === bars`라 값이 같고, 끝 100초면 막대 100개·막대 `i` 가운데 `i + 0.5`초다(`bars` 분모면 마지막 막대 가운데가 99.5/240×100 ≈ 41.46초로 어긋남).
- `onPointerDown` 맨 앞: `if (event.pointerType === "mouse" && event.button !== 0) return;` (캡처·gesture 없음).
- 나머지(창 끌기·누르기 4px·마커·커서)는 097 4절 그대로.

### 3.2 `waveform-detail.tsx`

- `labelAt` import 제거. 막대 `values`·`labels`를 3.1과 같은 방식으로 `useMemo(…, [loudness, segments, start, span, bars])`, 라벨 시각 = `start + ((i + 0.5) / values.length) * span`
  (분모 `values.length` — 3.1절 근거. 지금 `detailBarCount ≤ Math.ceil(span)`이라 `values.length === bars`이지만 개요와 같은 식으로 둔다. `start`를 빼먹으면 0이 아닌 시작 보기에서 색이 밀린다).
- `const describe = (t: number) => describeLabels(labelsAt(segments, t))`.
- **호버 말풍선**: 글자 `${시각(hover.time)} · ${describe(hover.time)}` + (음량 있으면) `` ` · 음량 ${sample}` ``. `anchor = tooltipAnchor(hover.x)`,
  `className = `${TOOLTIP} ${TOOLTIP_ALIGN[anchor.align]} bg-surface-container-highest text-on-surface``, `style.left = `${anchor.left}%``.
- **미리보기 말풍선**: 글자 `${시각(preview)} · ${describe(preview)}`(음량 없음). `anchor = tooltipAnchor((preview − start) / span)`,
  `className = `${TOOLTIP} ${TOOLTIP_ALIGN[anchor.align]} bg-secondary tabular-nums text-on-secondary``, `style.left = `${anchor.left}%``. `preview-cursor`는 그대로 `pct(preview)`.
- **`aria-valuetext`** = `${시각(value)} · ${describe(value)}`(`value = preview ?? currentTime ?? start`, 097 그대로).
- `onPointerDown`: `setHover(null)` 다음, 캡처 전에 `if (event.pointerType === "mouse" && event.button !== 0) return;`.
- 루트 className에 `[-webkit-touch-callout:none]`를 `select-none` 바로 뒤에 더한다(onSeek 유무와 무관). `contextmenu` 핸들러는 두지 않는다.

### 3.3 터치·펜 길게 누르기 (T16·T17, 재개 — spec R8·AC-13·AC-15)

- `frontend/src/lib/waveform.ts`에 상수 두 개를 export한다: `export const LONG_PRESS_MS = 500;` `export const TAP_SLOP_PX = 4;`
  (`TAP_SLOP_PX`는 개요가 이미 쓰는 4px 탭 허용 폭 — 097 4절 — 에 이름을 붙인 것, 값 그대로).
- **판정**: 누름이 길게 누르기 ⇔ `pointerdown.pointerType`이 `"touch"` 또는 `"pen"` ∧ 누른 뒤 `LONG_PRESS_MS`가 지남(아래 타이머가 돎) ∧ 누른 뒤 한 번도
  `|clientX − 누른 clientX| > TAP_SLOP_PX`인 `pointermove`가 없었음(`moved`는 한 번 참이 되면 놓을 때까지 참 — 제자리로 돌아와도 끌기).
  마우스와 `pointerType`이 빈 문자열인 이벤트는 타이머를 두지 않는다(마우스 동작·기존 테스트 불변).
- **시간 재기 = 타이머**: 누를 때 `setTimeout(() => { active.held = true; }, LONG_PRESS_MS)`, 타이머 id를 gesture 객체에 둔다. `finish`(up·cancel·lostcapture)에서 늘 `clearTimeout`.
  타이머는 gesture 객체 필드만 바꾸고 `setState`를 하지 않는다 — 언마운트 뒤 남아도 버려진 객체만 바꿔 경고·누수 없음(`useEffect` 정리 없음).
  `event.timeStamp`를 쓰지 않는 이유: jsdom·CDP에서 결정적으로 정하기 어렵고, 타이머는 `vi.useFakeTimers`(저장소 관례, `copy-button.test.tsx` 등)로 정확히 경계를 시험할 수 있다.
  동기 `fireEvent` 연속은 타이머가 끼어들 수 없어 기존 터치 테스트(타이머 안 흘림)는 그대로 짧은 탭이다.
- **상세(`waveform-detail.tsx`, T16)**: `pointer` ref(`number | null`)를 `useRef<{ id: number; x: number; moved: boolean; held: boolean; timer: ReturnType<typeof setTimeout> | null } | null>(null)`로 바꾼다
  (`x` = 누른 `clientX`). 기존 `pointer.current === …` 비교는 `?.id`로. `onPointerMove`에서 같은 포인터면 `moved ||= |Δx| > TAP_SLOP_PX` 뒤 미리보기 갱신(지금 그대로 — 누르는 동안 미리보기 말풍선이 보여 라벨을 확인할 수 있다).
  `finish`: 지금 순서(ref 비움·미리보기 지움·캡처 해제) + `clearTimeout`, 이동 조건을 `event.type === "pointerup" && !(active.held && !active.moved)`로.
- **개요(`waveform-overview.tsx`, T17)**: gesture 객체에 `held: boolean`·`timer` 필드. 타이머는 touch·pen이고 **창 밖 누름**(`start === null`)일 때만(창 끌기는 원래 이동하지 않음).
  `onPointerMove`·`finish`의 리터럴 `4` 두 곳을 `TAP_SLOP_PX`로. `finish`: `clearTimeout` 뒤, 이동 안 함 조건에 `|| active.held`를 더한다. 그 밖(창 끌기·마커·`onViewChange(…, true)`) 그대로.
- 근거(500ms): iOS `UILongPressGestureRecognizer` 기본 0.5초, Chromium·Android가 오래 써 온 길게 누르기 기본 500ms와 같은 관례값. 보통 탭은 수백 ms보다 훨씬 짧아 짧은 탭을 잘못 막을 위험이 낮다.
  플랫폼이 더 일찍 메뉴를 띄워 `pointercancel`을 내면 기존 `finish`가 이미 0번이다. 값은 상수 하나라 바꾸려면 이 절과 테스트 경계만 고친다.
- 접근성: 길게 누르기는 "이동 없이 그 시각의 라벨 보기"가 된다. 키보드(←/→ 미리보기·Enter)와 마우스는 바뀌지 않는다.

## 4. 조립 — `segment-timeline.tsx`

- import: `labelAt`·`segmentShares` 제거, `EXCLUSIVE_PRIORITY`·`labelsAt`·`percentOf`·`segmentCoverage` 추가. `TimelineProps`에 `durationSeconds: number | null`을 더해 두 경로에 넘긴다(외부 props 불변).

### 4.1 음량 경로 `SegmentWaveforms`

- 본문 순서: `WaveformOverview` → `<SegmentLanes segments={segments} from={view.start} to={view.start + view.span} />` → `WaveformDetail` → 안내 p.
- `SegmentCard`에 `unclassifiedLegend` 전달 → 범례 맨 뒤 `li` "미분류", 점 `size-2.5 shrink-0 rounded-full bg-outline-variant`(다른 항목과 같은 클래스).

`SEGMENTS`(테스트 파일 상수 4개)·길이 3600·음량 3600개·`onSeek`·`ResizeObserver` 없음 기대:

| 상태 | `data-lane` 순서 | span (left, width) |
|---|---|---|
| 처음(보기 0–600) | singing, humming, bgm, talk | singing (0, 100), 나머지 줄 span 없음 |
| `currentTime` 1000 → 보기 940–1540 | 같음 | humming (0, 10), bgm (10, 33.333), singing·talk 없음 |

### 4.2 비율 칸 `SegmentCard`

props: `segments`, `durationSeconds`, `unclassifiedLegend: boolean`, `controls`, `children`.

```
const coverage = useMemo(() => segmentCoverage(segments, durationSeconds), [segments, durationSeconds]);
const unclassified = coverage !== null && coverage.unclassifiedSeconds > 1e-9;
dl className = `grid grid-cols-2 gap-2 ${unclassified ? "sm:grid-cols-5" : "sm:grid-cols-4"}`
  칸 4개(지금 순서 singing, humming, talk, bgm, 클래스 지금 그대로)
    dd = coverage === null ? "—" : `${percentOf(coverage.exclusiveSeconds[label], coverage.durationSeconds)}%`
  unclassified면 다섯째 칸: dt 점 `size-2 shrink-0 rounded-full bg-outline-variant` + "미분류", dd `${percentOf(coverage.unclassifiedSeconds, coverage.durationSeconds)}%`
p = coverage === null ? "영상 길이를 몰라 비율을 계산하지 않았어요" : "영상 길이 기준"   (클래스 지금 그대로)
```

| 입력 | 칸 글자(공백 제거) | 열 | 문구 |
|---|---|---|---|
| SEGMENTS, D 1200 | 완곡가창50% 짧은허밍/후렴8% 대화/소통25% BGM17% | `sm:grid-cols-4` | 영상 길이 기준 |
| SEGMENTS, D 2400 | 완곡가창25% 짧은허밍/후렴4% 대화/소통13% BGM8% 미분류50% | `sm:grid-cols-5` | 영상 길이 기준 |
| F1(103 4절), D 25.4 | 완곡가창88% 짧은허밍/후렴0% 대화/소통2% BGM4% 미분류6% | `sm:grid-cols-5` | 영상 길이 기준 |
| singing 0–3599.9, D 3600 | 완곡가창100% 짧은허밍/후렴0% 대화/소통0% BGM0% 미분류0% | `sm:grid-cols-5` | 영상 길이 기준 |
| SEGMENTS, D `null` | 완곡가창— 짧은허밍/후렴— 대화/소통— BGM— | `sm:grid-cols-4` | 영상 길이를 몰라 비율을 계산하지 않았어요 |

(D 2400: 대화 300/2400 = 12.5 → `Math.round` 13. 합 100·99·101이어도 보정 없음.)

### 4.3 칸 막대 경로 `SegmentBlocks` (음량 없음)

- 구간 span `style`에 `zIndex: EXCLUSIVE_PRIORITY.length − EXCLUSIVE_PRIORITY.indexOf(segment.label)`(singing 4, humming 3, bgm 2, talk 1)를 더한다. DOM 순서·left·width·opacity·클래스는 그대로.
- `segment-cursor` className에 `z-[5]`를 더한다(구간 위). 트랙 마커 `z-10`·말풍선 `z-20` 그대로.
- 말풍선: 글자 `${시각(hover.time)} · ${describeLabels(labelsAt(segments, hover.time))}`, `anchor = tooltipAnchor(hover.x)`,
  className·left는 3.2절 호버와 같다. "분류 안 됨" 문구는 없어진다.
- 클릭은 `onClick`(주 버튼만 발생)이라 버튼 규칙을 따로 두지 않는다. 범례는 4개 그대로(`unclassifiedLegend={false}`).

## 5. 사용자 문구 (그대로 복사)

| 위치 | 문구 |
|---|---|
| 라벨 없음(말풍선·`aria-valuetext`·범례·비율 칸) | 미분류 |
| 겹친 라벨 구분 | ` + ` (앞뒤 공백) |
| 비율 하단 | 영상 길이 기준 |
| 길이 결측 | 영상 길이를 몰라 비율을 계산하지 않았어요 |
| 비율 결측 칸 | — (U+2014) |

## 6. 기존 테스트 기대 변경 (이 표 밖의 기존 테스트는 바꾸지 않는다)

| 파일 · 테스트 | 바뀌는 기대 | 태스크 |
|---|---|---|
| `segment-timeline.test.tsx` `shows a time and label tooltip on hover`(`:33`) | "분류 안 됨" → "미분류"(4곳); 클래스 목록 = `TOOLTIP`·정렬·색 클래스(`-translate-x-1/2`·`whitespace-nowrap` 빠짐); left `25%`(start)·`75%`(end, `-translate-x-full`)·마우스 −10 → `0%`(start)·410 → `100%`(end)·확대 뒤 `50%`(center) | T13 |
| `segment-timeline.test.tsx` `shows the measured shares`(`:203`) | 문구 "분류된 시간 기준" → "영상 길이 기준"; D 2400 재렌더 기대 → 4.2절 표 둘째 줄(5칸) | T12 |
| `waveform-detail.test.tsx` `previews while dragging and seeks once on release`(`:46`) | `aria-valuetext` "25:00" → "25:00 · 미분류" | T9 |
| `waveform-detail.test.tsx` `moves the preview with keys and seeks on enter`(`:98`) | `aria-valuetext` "17:50" → "17:50 · 미분류" | T9 |

기대가 바뀌지 않아야 하는 것(실패하면 구현을 의심하고 멈춘다): `segment-timeline.test.tsx`의 나머지(`draws a loudness waveform coloured by segment`·`shows the legend and five ticks…`·
`assembles overview and detail…` 등 — 구간이 겹치지 않아 배타 색 = 지금 색, 082 범례 4개), `waveform-overview.test.tsx`·`loudness-bars.test.tsx` 전부,
`waveform-detail.test.tsx` `shows the time, label and raw loudness on hover`(0.25 → left 25 그대로), e2e `segment-timeline.spec.ts`·`segment-waveform.spec.ts`·`result-layout-widths.spec.ts`
(D 1200·겹침 없음 → 50·8·25·17% 그대로, 비율 문구는 e2e가 검사하지 않음).

## 7. 변경 파일

| 파일 | 태스크 |
|---|---|
| `frontend/src/lib/waveform.ts`·`waveform.test.ts` | T1~T3 |
| `frontend/src/components/segment-lanes.tsx`(새)·`segment-lanes.test.tsx`(새) | T4 |
| `frontend/src/components/waveform-overview.tsx`·`.test.tsx` | T5·T6 |
| `frontend/src/components/waveform-detail.tsx`·`.test.tsx` | T7~T10 |
| `frontend/src/components/segment-timeline.tsx`·`.test.tsx` | T11~T13 |
| `frontend/e2e/segment-overlap.spec.ts`(새) | T14·T18 |
| (재개) `waveform.ts`(상수 두 개만)·`waveform-detail.tsx`·`waveform-detail.test.tsx` | T16 |
| (재개) `waveform-overview.tsx`·`waveform-overview.test.tsx` | T17 |

그 밖(`segments.ts`·`segments.test.ts`·`loudness-bars.tsx`·`result-area.tsx`·`ui.ts`·`globals.css`·백엔드·`package.json`·락파일·기존 e2e)은 0줄.

## 8. E2E 고정 입력 (T14)

`segment-waveform.spec.ts`와 같은 방식(완료 작업 + `/timeline/{id}` 응답 가로채기, YouTube 흉내 `window.__ytCalls`, 외부 네트워크 없음).

```ts
durationSeconds: 1200,
loudness: Array.from({ length: 1200 }, (_, i) => (i * 7) % 100),
segments: [
  { startTime: 0, endTime: 600, label: "singing", confidence: null },
  { startTime: 300, endTime: 700, label: "talk", confidence: null },
  { startTime: 650, endTime: 800, label: "bgm", confidence: null },
  { startTime: 900, endTime: 950, label: "humming", confidence: null },
],
```

손계산: 배타 singing 600(50%)·talk 600–650 = 50(4%)·bgm 650–800 = 150(12.5 → 13%)·humming 50(4.17 → 4%), 덮인 850, 미분류 350(29.17 → 29%).
칸 순서 → `/완곡 가창\s*50%/, /짧은 허밍\/후렴\s*4%/, /대화\/소통\s*4%/, /BGM\s*13%/, /미분류\s*29%/`. 띠 `[data-lane]` 4개.
겹친 시각 호버(상세 기본 보기 0–600, 450초 = 폭의 75%) → 말풍선에 "완곡 가창 + 대화/소통". 길이 결측 변형: 같은 구간·`durationSeconds: null`.

## 9. 화면 대조 (T15, Claude)

- 폭 320·375·390·768·1024·1280·1440·1920 × 라이트·다크 = 16조합, 기준(`e3e7528` 빌드)과 이후 빌드 스크린샷 쌍. 입력: 8절 고정 입력, 길이 결측 변형, 합성 Dev 규모
  (구간 863개·음량 21,846개를 고정 시드로 생성 — 실데이터 아님).
- 잰다: 문서 가로 넘침(px), "감지 구간" 카드 높이 전후 차이, 범례·비율 칸 줄 수, 말풍선 경계(x = 2%·50%·98%)가 카드 안인지, BGM 띠 식별.
- 비용: 재생 흉내 30초(`currentTime` 500ms 갱신) 동안 `PerformanceObserver("longtask")` 수와 리렌더 커밋 시간. 긴 작업이 라벨 계산 때문이면 D에 칸 목록 export를 요청(098 밖).
- 상호작용: Tab → 슬라이더 → ←/→ 미리보기 말풍선 라벨 → Enter `seekTo` 1번; 마우스 오른쪽 `seekTo` 0번; 터치 흉내 끌기 말풍선 라벨·놓으면 1번, 길게 누르기 0번.
- 재개(T19): 고친 빌드에서 터치 흉내 375px 전부(끌기·짧은 탭 1번·상세 길게 누르기 원시 터치 900ms와 `Input.synthesizeTapGesture` 900ms 각 0번·개요 길게 누르기 0번·700ms 누른 뒤 끌기 1번·누르는 동안 말풍선 라벨),
  마우스(1440·375)·키보드 행을 다시 잰다(각 1.5초 기다린 수). 렌더·레이아웃 경로는 바뀌지 않으므로(gesture ref만) 폭 행렬·비용 측정은 다시 하지 않고, 바뀌었으면 그때 다시 잰다.
