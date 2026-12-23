# 091 후속 계약 — 파형 UI·탐색·분류 표시·Dev 비교 (2단계 이후)

> 이 문서는 091 1단계(집계 계산, [spec.md](spec.md))에서 **뺀** 최종 요구를 빠짐없이 보존한다. 이 문서의 어떤 항목도 지금 인계하지 않는다.
> 2단계를 시작할 때 Claude가 새 스펙(또는 091 개정)으로 옮겨 spec-define → spec-tasks 관문을 다시 통과시킨다.
> 원문은 1단계 확정 전 초안(커밋 `78a7beb`)이며, 아래 "확정된 결정"이 초안과 다르면 결정이 우선한다.

## 확정된 결정 (총괄, 2026-12-22)

| 항목 | 결정 |
|---|---|
| 기본 집계 | 1초 저장값 기준, 절대 척도(−60~0dBFS)에서 **RMS(에너지 평균) 잠정**. 클리핑(−60dBFS 이하 0)·0.6dB 양자화가 있는 재구성 값이므로 화면·문서에서 "원본 음성의 정확한 RMS"라고 표시하지 않는다. 중앙값·최댓값·P95·상대 정규화는 비교용 |
| 분석 1 원본 비교 | 배포·읽기 전용 조회 조율 뒤 **별도 검증**(초안 AC-20). 그 전에는 실제 Dev 조회를 하지 않는다 |
| 명칭 | 공용 표시는 **"미분류"**(082 말풍선 "분류 안 됨" 대체, 초안 Q3 해소) |
| D 접근자 | `exclusiveLabelAt`·`labelsAt`·`EXCLUSIVE_PRIORITY`·`segmentCoverage`·`percentOf`는 D가 `segments.ts`에 책임지고 넣는다. **C는 같은 접근자를 다시 만들지 않는다.** D 함수와 맞물리는 색·표시 변경(막대 색의 배타 라벨, 분류 띠, 겹친 라벨 말풍선, 비율 칸)은 D 커밋 뒤의 별도 후속으로 분리한다 |
| 플레이어 (첫 단계) | `currentTime: number \| null`·`onSeek(seconds)`만. 드래그 중 C 내부 미리보기만, 놓으면 `onSeek` 한 번, 취소하면 0번. `playbackStatus` prop은 받지 않는다(초안 Q4 해소) |
| 결측 음량 | 실패했거나 없는 1초 값은 `null`로 유지하고 0 대신 **표시상 결측**(막대 없음)으로 그린다. 집계 함수는 1단계에서 이미 `null`을 결측으로 다룬다 |

## 후속 묶음과 순서

1. **2단계 — 파형 UI (D 무관)**: 개요·상세 파형, 보기 폭·따라가기, 드래그·키보드 탐색, 재생 위치·지난 구간, 반응형 막대 수, 기존 칸 막대 회귀, e2e(한 동작 = `seekTo` 한 번), 스크린샷. 막대 색은 082 `labelAt` 그대로.
2. **3단계 — D 연동 표시**: 배타 라벨 막대 색, 분류 띠(겹침 보존), 말풍선의 겹친 라벨·원본 음량, "미분류" 범례·명칭, 비율 칸(영상 길이 분모, 결측 `—`). D의 `segments.ts` 커밋 뒤.
3. **별도 검증 — 분석 1 비교**: 총괄이 준 읽기 전용 1초 값 사본으로 `compareAggregations(값, 240)`을 돌려 인계 관측값(원본 49·71·84, 최댓값 74·83·88, 중앙값 60·72·82)과 대조하고 RMS·P95·상대 정규화 분포를 기록. A의 MLflow 리포트 아티팩트에 함께 남기는 안.
4. **0.1초 해상도** — [RESEARCH.md 4절](RESEARCH.md). 총괄 결정 사항.

## 초안 요구사항·수용 기준 (보존)

초안의 R·AC 번호는 1단계 spec.md와 겹치므로 여기서는 `D-` 접두사로 부른다(초안 R1~R3·AC-1~4는 1단계로 옮겼다).

### 초안 요구사항

- D-R1. **집계 함수.** 1초 값 배열과 보이는 범위·막대 수로 막대 값을 계산한다: 최댓값·중앙값·RMS(에너지 평균)·P95. 데이터 없는 막대는 `null`이다(0과 구분). (FR-26, NFR-10)
- D-R2. **계산 증거.** 같은 1초 배열·막대 수로 원본과 각 방식 막대 값의 P5·P50·P95를 내는 비교 함수가 있다. 화면에는 보이지 않는다. (FR-26)
- D-R3. **상대 정규화.** 표시 높이만 방송 전체 1초 값 P5~P95로 늘리는 변환이 있다. 원본 값은 바뀌지 않는다. 기본값은 미결 Q1. (FR-26)
- D-R4. **개요 파형.** 방송 전체를 화면 폭에 맞는 막대 수로 그리고, 상세 파형이 보이는 범위를 사각형(보기 창)으로 표시한다. 곡명 있는 트랙 마커는 개요에 둔다. (FR-14, FR-20)
- D-R5. **상세 파형.** 현재 위치 주변을 보기 폭 1·2·5·10·30분 중 하나로 그린다. 재생 중에는 커서를 따라간다(따라가기). 사용자가 보기 창을 직접 옮기면 따라가기가 꺼지고, 버튼으로 다시 켠다. (FR-20)
- D-R6. **탐색.** 개요·상세를 누르면 그 시각으로 한 번 이동한다. 상세를 끌면 미리보기 커서만 움직이고 놓을 때 한 번 이동한다. 개요의 보기 창을 끌면 상세 범위만 바뀐다(이동 안 함). 플레이어가 없으면(업로드) 이동하지 않는다. (FR-20)
- D-R7. **키보드.** 상세 파형은 슬라이더로 ←/→ 5초, Shift+←/→ 60초, Home/End로 미리보기를 옮기고 Enter·Space로 이동한다. (FR-20, 접근성)
- D-R8. **재생 위치·지난 구간.** 커서는 현재 시각에 있고, 현재 시각보다 앞의 막대는 진하게, 뒤의 막대는 흐리게 그린다. 재생 전(`null`)이면 모두 진하다. (FR-20)
- D-R9. **분류 표시.** 막대 높이는 음량, 색은 막대 가운데 시각의 배타 라벨(D 092 우선순위). 상세 아래에 라벨마다 한 줄인 분류 띠를 두어 겹침을 보존한다. (FR-14) `[Draft — D]`
- D-R10. **호버.** 말풍선에 시각, 그 시각을 덮는 모든 라벨(우선순위 순), 그 초의 원본 음량을 보인다. (FR-14) `[Draft — D 명칭]`
- D-R11. **반응형 해상도.** 막대 수는 실제 너비에서 계산한다(막대 간격 4px, 개요 48~360개, 상세는 보이는 초 수와 600 중 작은 값). (FR-14)
- D-R12. **플레이어 재사용.** 화면에 오디오·영상 요소를 새로 만들지 않고 B의 `VideoPlayer` 하나를 `currentTime`·`onSeek`으로만 쓴다. (FR-20, NFR-08)
- D-R13. **회귀.** 음량이 없는 작업은 079/082 칸 막대, 범례·비율 칸·마커 이름, 업로드 보기 전용 동작이 그대로다. (NFR-08)

### 초안 수용 기준

| ID | 수용 기준 (Given / When / Then) | 요구사항 | 티어 |
|---|---|---|---|
| D-AC-1 | Given `[0,100,50,50,10,20,30,40]`, 범위 0~8초, 막대 4개, When `aggregateBars`, Then max `[100,50,20,40]`, median `[50,50,15,35]`, p95 `[95,50,19.5,39.5]`, rms ≈ `[94.983,50,16.605,36.605]`(소수 3자리) | R1 | unit |
| D-AC-2 | Given 길이 6 배열·범위 0~8초·막대 4개, Then 마지막 막대가 `null`; 범위 안 초가 3개뿐이고 막대 10개면 결과 길이 3; 모두 0인 막대의 rms는 0 | R1 | unit |
| D-AC-3 | Given AC-1 배열·막대 4개, When `compareAggregations`, Then raw P5·P50·P95 = `3.5·35·82.5`, max 막대 분포 = `[20,40,50,100]`의 P5·P50·P95, 다섯 방식 키(raw·max·median·rms·p95)가 모두 있다 | R2 | unit |
| D-AC-4 | Given 방송 1초 값 P5=3.5·P95=82.5, When `normalizeRelative([100,50,20,40], 3.5, 82.5)`, Then ≈ `[100, 58.861, 20.886, 46.203]`; P95−P5 < 1이면 입력 그대로; `null`은 `null` | R3 | unit |
| D-AC-5 | Given 값 `[60, null, 30]`·라벨 `[singing, null, talk]`·재생 시각이 첫 막대 끝 뒤, When `LoudnessBars` 렌더, Then `rect` 2개(가운데 없음), 첫째 `fill-secondary` 진함, 셋째 `fill-outline` + `opacity-50` | R1, R8, R9 | unit |
| D-AC-6 | Given 길이 3600·막대 너비 360px, When 개요 렌더, Then 막대 90개(4px 간격), 보기 창 사각형이 상세 범위(예: 1200~1800초 → left 33.333%, width 16.667%), 트랙 마커 버튼 `"{곡명} {시각}"` | R4, R11 | unit |
| D-AC-7 | Given 개요 x=180/360 클릭(길이 3600), Then `onSeek(1800)` 한 번 그리고 상세 중심이 1800; Given 보기 창을 +36px 끌면 Then 상세 시작이 +360초, `onSeek` 0번 | R4, R6 | unit |
| D-AC-8 | Given 기본 보기 폭 10분·재생 시각 1000→1700초(따라가기 켬), Then 상세 범위가 커서를 담도록 넘어간다; When 개요 보기 창을 끌면 Then "현재 위치 따라가기" `aria-pressed=false`이고 재생이 진행돼도 범위 고정; 버튼을 누르면 다시 따라간다 | R5 | unit |
| D-AC-9 | Given 상세 "확대"·"축소" 버튼, Then 보기 폭 1·2·5·10·30분을 오가며 영상보다 긴 폭은 건너뛰고(길이 900초면 1·2·5분과 "전체") 양 끝에서 버튼이 비활성 | R5 | unit |
| D-AC-10 | Given 상세(600초 보기, 시작 1200초, 너비 600px), When 포인터 x=100에서 눌러 x=400까지 끈 뒤 놓으면, Then x=300을 지날 때 미리보기 커서·시각 글자가 1500초("25:00")이고 `onSeek`은 놓을 때 `onSeek(1600)` 한 번; `pointercancel`이면 0번; 움직임 없이 누르고 떼면 그 시각으로 한 번 | R6 | unit |
| D-AC-11 | Given 상세 슬라이더 포커스, When → 2번·Shift+→ 1번·Enter, Then `onSeek(현재 + 70)` 한 번, `aria-valuetext`가 미리보기 시각; `onSeek` 없음(업로드)이면 슬라이더 역할 없음·드래그·클릭 무동작 | R6, R7 | unit |
| D-AC-12 | Given 재생 시각 null, Then 막대에 `opacity-50` 없음·커서 없음; 재생 시각 있음이면 커서가 개요·상세 둘 다에 그 위치 | R8 | unit |
| D-AC-13 | Given singing 0~600·talk 300~700, Then 분류 띠의 "완곡 가창" 줄과 "대화/소통" 줄에 각각 막대가 있고 300~600초는 두 줄 모두 칠해진다; 파형 막대 색은 그 구간에서 singing | R9 | unit `[Draft — D]` |
| D-AC-14 | Given AC-13 구간·음량, When x가 450초 위로 호버, Then 말풍선 `"07:30 · 완곡 가창 + 대화/소통 · 음량 72"`; 덮는 라벨 없으면 `"· 미분류"`; 음량 없는 초면 `"· 음량"` 부분 없음 | R10 | unit `[Draft — D 명칭]` |
| D-AC-15 | Given `ResizeObserver` 흉내로 너비 375→1440, Then 개요 막대 수가 93→360으로 바뀐다; `ResizeObserver`가 없으면 240 | R11 | unit |
| D-AC-16 | Given 음량 없는 작업, Then 079/082 칸 막대(`h-14`·`border-r`·점수 진하기)·범례·비율·업로드 안내가 그대로이고 개요·상세 파형은 없다 | R13 | unit |
| D-AC-17 | Given 실제 프런트·백엔드, 업로드로 끝난 작업에 `/timeline` 응답(유튜브 흉내·구간·음량 3600개) 가로채기, When 상세를 끌어 놓고 개요를 누르고 마커를 누르면, Then 플레이어 `seekTo` 호출이 정확히 세 번(놓을 때·개요·마커)이고 드래그 중에는 없다. 화면에 `audio`·`video` 요소가 없다 | R6, R12 | e2e |
| D-AC-18 | Given 기존 pytest·Playwright 전체, Then 통과한다 | R13 | e2e |
| D-AC-19 | Given 결과 화면(음량 있음·없음)을 라이트·다크 × 320·375·768·1440·1920px로 봄, Then 가로 넘침 0px, 콘솔 오류 0, 막대가 1px보다 가늘지 않다 | R11 | 문서 (설계 대조 점검·spec-verify 스크린샷) |
| D-AC-20 | Given 분석 ID 1의 1초 값(총괄이 읽기 전용으로 준 사본), When `compareAggregations(값, 240)`, Then 원본·max·median이 인계 관측값(49·71·84 / 74·83·88 / 60·72·82)과 같거나 차이를 기록하고 rms·p95·상대 정규화 분포를 함께 기록한다 | R2 | 문서 (spec-verify 증거) `[Draft — 총괄 데이터 제공]` |


## 초안 계약 (UI, 보존)

### 2. 표시 기본값 `[Draft — Q1]`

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

### 3. 컴포넌트

#### 3.1 `LoudnessBars` — 새 파일 `frontend/src/components/loudness-bars.tsx` (표현 전용)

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

#### 3.2 개요 — 새 파일 `frontend/src/components/waveform-overview.tsx`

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

#### 3.3 상세 — 새 파일 `frontend/src/components/waveform-detail.tsx`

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

#### 3.4 확대/축소·따라가기 — `segment-timeline.tsx`가 소유하는 상태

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

### 4. 분류 띠 `[Draft — D 092 6절]`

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

### 5. 호버 말풍선 `[Draft — D 명칭]`

상세 위 `pointermove`(누르지 않은 상태)·`pointerleave`. 082 말풍선 클래스 그대로. 글자:
`{formatTimestamp(t, useHours)} · {라벨들} · 음량 {loudness[floor(t)]}`
- 라벨들 = `labelsAt(segments, t)`(D, 우선순위 순)의 `SEGMENT_LEGEND[label].name`을 `" + "`로 이음. 없으면 `미분류`.
- `floor(t)`가 배열 밖이면 `" · 음량 …"` 부분을 뺀다. 음량은 원본 1초 값(집계·정규화 전)이다.
- 개요에는 말풍선을 두지 않는다(좁고 마커와 겹친다).

### 6. 반응형 — 새 파일 `frontend/src/lib/use-element-width.ts`

```ts
export function useElementWidth<T extends HTMLElement>(): [ref: React.RefObject<T | null>, width: number | null];
```
`ResizeObserver`가 있으면 `contentRect.width`를 반올림해 상태로, 없으면 `null`. 언마운트 때 `disconnect`.

### 7. `SegmentTimeline` 조립 (`segment-timeline.tsx`, C 소유)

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

### 8. 사용자 문구 (한국어, 그대로 복사)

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

### 9. 공용 계약 제안 (총괄·B·D 조율, 이번 단계 편집 안 함)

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

## 초안 태스크 (보존, 번호는 2단계에서 다시 매긴다)

#### T4 막대 값·라벨·재생 위치로 SVG 막대를 그린다
- 담당: Codex
- AC: AC-5
- 테스트: unit — `frontend/src/components/loudness-bars.test.tsx` `it("draws bars, skips missing ones and dims the unplayed part")`
- 수정 파일: `frontend/src/components/loudness-bars.tsx` (새 파일)
- 메모: contract 3.1. `SEGMENT_FILL`·`UNCLASSIFIED_FILL`은 `@/lib/segments`에서 import(D 소유 파일, 고치지 않음). 082 `segment-timeline.tsx:81-86`의 `rect` 좌표 규칙 그대로.
- 커밋: `feat(frontend): render loudness bars`
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT

#### T5 개요 파형이 전체 방송·보기 창·커서·트랙 마커를 그린다
- 담당: Codex · AC: AC-6, AC-12 · 테스트: `frontend/src/components/waveform-overview.test.tsx` `it("draws the whole broadcast with the detail window and markers")`
- 수정 파일: `frontend/src/components/waveform-overview.tsx` (새 파일)
- 메모: contract 3.2 트리. 마커 button은 082 클래스·이름·`stopPropagation`·`disabled` 그대로(`segment-timeline.tsx:109-119`). 포인터 동작은 T6.
- 커밋: `feat(frontend): add the overview waveform`
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT

#### T6 개요를 누르면 한 번 이동하고 보기 창을 끌면 상세 범위만 옮긴다
- 담당: Codex · AC: AC-7 · 테스트: `frontend/src/components/waveform-overview.test.tsx` `it("seeks once on a press and only moves the window on a drag")`
- 수정 파일: `frontend/src/components/waveform-overview.tsx`
- 메모: contract 3.2 포인터 규칙(4px 문턱, `pointercancel` 무동작). 기대값 AC-7.
- 커밋: `feat(frontend): seek and pan from the overview waveform`
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT

#### T7 상세 파형을 끄는 동안 미리보기만 움직이고 놓을 때 한 번 이동한다
- 담당: Codex · AC: AC-10, AC-12 · 테스트: `frontend/src/components/waveform-detail.test.tsx` `it("previews while dragging and seeks once on release")`, `it("drops the preview on pointer cancel")`
- 수정 파일: `frontend/src/components/waveform-detail.tsx` (새 파일)
- 메모: contract 3.3 트리·드래그 규칙. 커서 `data-testid="segment-cursor"`는 082 이름 유지. 분류 띠·말풍선은 T10·T11에서 붙인다(이 태스크는 자리만 없음).
- 커밋: `feat(frontend): scrub the detail waveform before seeking`
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT

#### T8 상세 파형 슬라이더를 키보드로 옮기고 Enter로 이동한다
- 담당: Codex · AC: AC-11 · 테스트: `frontend/src/components/waveform-detail.test.tsx` `it("moves the preview with keys and seeks on enter")`, `it("is read only without a player")`
- 수정 파일: `frontend/src/components/waveform-detail.tsx`
- 커밋: `feat(frontend): keyboard seeking on the detail waveform`
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT

#### T9 보기 폭 확대/축소와 현재 위치 따라가기
- 담당: Codex · AC: AC-8, AC-9 · 테스트: `frontend/src/lib/waveform.test.ts` `it("lists the detail spans and follows the playhead")` (순수 함수 `detailSpans(end)`·`followViewStart(view, currentTime, end)`·`spanLabel(span, end)`)
- 수정 파일: `frontend/src/lib/waveform.ts`
- 메모: contract 3.4. 상태 보관·버튼 연결은 T12(조립)에서. 기대: `detailSpans(900)` = `[60,120,300,900]`, `spanLabel(900, 900)` = "전체", `followViewStart({start:0,span:600}, 1000, 3600)` = 940, `({start:940,…}, 1700, …)` = 1640, `({start:940,…}, 1200, …)` = 940.
- 커밋: `feat(frontend): detail spans and playhead following`
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT

#### T10 분류 띠가 라벨마다 한 줄로 겹침을 보존한다 `[Draft — D 092 X2-BC]`
- 담당: Codex · AC: AC-13 · 테스트: `frontend/src/components/segment-lanes.test.tsx` `it("keeps overlapping labels on their own lanes")`
- 수정 파일: `frontend/src/components/segment-lanes.tsx` (새 파일)
- 메모: contract 4절. `EXCLUSIVE_PRIORITY`는 D가 `segments.ts`에 넣은 뒤 import. 인계 전 D 커밋 확인.
- 커밋: `feat(frontend): segment lanes under the detail waveform`
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT

#### T11 상세 호버 말풍선이 겹친 라벨과 원본 음량을 보인다 `[Draft — D 명칭]`
- 담당: Codex · AC: AC-14 · 테스트: `frontend/src/components/waveform-detail.test.tsx` `it("shows every covering label and the raw loudness on hover")`
- 수정 파일: `frontend/src/components/waveform-detail.tsx`
- 메모: contract 5절. `labelsAt`(D). 글자 예 `"07:30 · 완곡 가창 + 대화/소통 · 음량 72"`.
- 커밋: `feat(frontend): detail tooltip with labels and loudness`
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT

#### T12 감지 구간 카드가 음량이 있으면 개요·상세 파형을 조립한다
- 담당: Codex · AC: AC-15, AC-16 · 테스트: `frontend/src/components/segment-timeline.test.tsx` `it("assembles overview and detail waveforms when loudness exists")`, `frontend/src/lib/use-element-width.test.tsx` `it("reports the observed width or null")` + "기존 테스트 변경"의 T12 항목
- 수정 파일: `frontend/src/components/segment-timeline.tsx`, `frontend/src/lib/use-element-width.ts` (새 파일)
- 메모: contract 3.4·6·7. 소스 2개(조립 + 너비 훅). 음량 없는 경로는 082 코드를 그대로 둔다. `LocateFixed`는 `lucide-react`(이미 의존성). `result-area.tsx`는 B 소유 — 고치지 않는다(props 변경 없음).
- 커밋: `feat(frontend): overview and detail waveforms in the segment card`
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT

#### T13 미분류 명칭과 범례 항목 `[Draft — Q3]`
- 담당: Codex · AC: AC-14 · 테스트: `frontend/src/components/segment-timeline.test.tsx` `it("names unclassified time the same everywhere")` + `:33` 말풍선 기대 "분류 안 됨" → "미분류"
- 수정 파일: `frontend/src/components/segment-timeline.tsx`
- 커밋: `feat(frontend): call unclassified time 미분류`
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT

#### T14 비율 칸을 영상 길이 기준 배타 비율로 바꾼다 `[Draft — D 092 X2-BC, 이 스펙 AC 추가 필요]`
- D 계약 확정 뒤 spec.md에 AC를 더하고 채운다. 지금은 자리만 둔다.

#### T15 문서·화면 대조 (Claude)
- 담당: Claude · AC: AC-19 · DESIGN.md 11장 결과 화면 행, `docs/contracts/domains/segmentation.md` 파형 표시 — 총괄 조율 뒤. 스크린샷 320·375·768·1440·1920 × 라이트·다크.
- 커밋: `docs(spec): record 091 waveform design`

#### T16 e2e: 끌어 놓기·개요·마커가 각각 한 번씩만 이동한다
- 담당: Codex · AC: AC-17, AC-18 · 테스트: `frontend/e2e/segment-waveform.spec.ts` `test("scrubs, seeks from the overview and markers without extra player calls")` + "기존 테스트 변경" T16
- 수정 파일: 없음(테스트만). 유형: 확인 테스트 — T12 이후 통과. 가드: `seekTo` 기대 횟수를 4로 바꾸면 실패해야 한다.
- 메모: 082 e2e의 `window.YT` 흉내·`/timeline` 가로채기를 그대로 쓰고 음량 3600개(`Array.from({length:3600},(_,i)=>i%100)`)를 넣는다. `page.locator("audio, video")` 개수 0.
- 커밋: `test(e2e): one seek per waveform gesture`
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT
