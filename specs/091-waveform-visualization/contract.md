# 091 계약 — 1초 음량 집계 계산

> 1단계 계약. UI·탐색·분류 표시·Dev 비교 계약은 [FOLLOWUP.md](FOLLOWUP.md). 값·이름은 구현에서 그대로 복사한다. 줄번호는 HEAD `9d066fb` 기준.

## 0. 단위·결측

| 항목 | 정의 |
|---|---|
| 시각 | 초(실수), 영상 시작 0. 칸 k = `[k, k+1)` (D 092 1절과 같다) |
| 1초 값 | `loudness[k]` 0~100, 082 저장값 `round(clamp((dBFS+60)/60,0,1)×100)` (`src/setlister/ingest/loudness.py:17-36`). 0 = −60dBFS 이하로 잘린 값, 1 = 0.6dB |
| 결측 | 배열 밖 인덱스, 또는 값이 `null`. 0으로 바꾸지 않는다. 결측만 있는 막대는 `null` |
| 재구성 값 | 아래 RMS는 잘리고 반올림된 저장값에서 다시 만든 값이다. 주석·이름에 "정확한(원본) RMS"라고 쓰지 않는다 |
| 반올림 | 함수는 반올림하지 않는다 |

## 1. 새 파일 `frontend/src/lib/waveform.ts` (C 소유, 의존성 없음)

```ts
export type BarMethod = "max" | "median" | "rms" | "p95";
export type Loudness = readonly (number | null)[];

// 선형 보간 백분위수(numpy "linear", D 092 3절과 같다): 오름차순 정렬 뒤 위치 p/100 × (n − 1). 빈 입력이면 null. p는 0~100.
export function percentile(values: readonly number[], p: number): number | null;

// first = Math.floor(from), last = Math.ceil(to), count = last − first, n = Math.min(bars, count)(count ≤ 0이면 []).
// 막대 i = 인덱스 [first + Math.floor(i * count / n), first + Math.floor((i + 1) * count / n)).
// 그중 0 ≤ k < loudness.length 이고 loudness[k] !== null 인 값만 쓴다. 하나도 없으면 null.
export function aggregateBars(loudness: Loudness, from: number, to: number, bars: number, method: BarMethod): (number | null)[];

export type Distribution = { p5: number | null; p50: number | null; p95: number | null };

// raw = loudness의 null 아닌 값 전체. 방식별 = aggregateBars(loudness, 0, loudness.length, bars, method)의 null 아닌 값.
export function compareAggregations(loudness: Loudness, bars: number): Record<"raw" | BarMethod, Distribution>;

// hi − lo < 1이면 입력과 같은 값의 새 배열. 아니면 v → Math.min(1, Math.max(0, (v − lo) / (hi − lo))) * 100. null은 null.
export function normalizeRelative(values: readonly (number | null)[], lo: number, hi: number): (number | null)[];
```

방식:
- **max** = 최댓값(반복문으로 — `Math.max(...arr)`는 수천 개에서 인자 한도 위험).
- **median** = `percentile(값, 50)`, **p95** = `percentile(값, 95)`.
- **rms** (저장값 기준 에너지 평균) = 값 v마다 `db = v > 0 ? 0.6 * v - 60 : -60`, `p = 10 ** (db / 10)`, `m = 평균(p)`,
  결과 `Math.min(100, Math.max(0, (10 * Math.log10(m) + 60) / 0.6))`.

## 2. 고정 입력과 기대값 (Python으로 검산, 2026-12-22)

`V = [0, 100, 50, 50, 10, 20, 30, 40]`

| 호출 | 기대 |
|---|---|
| `aggregateBars(V, 0, 8, 4, "max")` | `[100, 50, 20, 40]` |
| `aggregateBars(V, 0, 8, 4, "median")` | `[50, 50, 15, 35]` |
| `aggregateBars(V, 0, 8, 4, "p95")` | `[95, 50, 19.5, 39.5]` |
| `aggregateBars(V, 0, 8, 4, "rms")` | `[94.98284, 50, 16.60488, 36.60488]` |
| `aggregateBars(V.slice(0, 6), 0, 8, 4, "max")` | `[100, 50, 20, null]` |
| `aggregateBars([0, null, 50, 50], 0, 4, 2, "max")` | `[0, 50]` |
| `aggregateBars([null, null, 50, 50], 0, 4, 2, "rms")` | `[null, 50]` |
| `aggregateBars(V, 2, 5, 10, "max")` | `[50, 50, 10]` |
| `aggregateBars([0, 0], 0, 2, 1, "rms")` | `[0]` |
| `aggregateBars(V, 3, 3, 4, "max")` | `[]` |
| `percentile(V, 5)` / `percentile(V, 50)` / `percentile(V, 95)` / `percentile([], 50)` | `3.5` / `35` / `82.5` / `null` |
| `compareAggregations(V, 4).raw` | `{ p5: 3.5, p50: 35, p95: 82.5 }` |
| `compareAggregations(V, 4).max` | `{ p5: 23, p50: 45, p95: 92.5 }` (막대 `[20, 40, 50, 100]`) |
| `Object.keys(compareAggregations(V, 4)).sort()` | `["max", "median", "p95", "raw", "rms"]` |
| `compareAggregations([null, 0, 100], 3).raw` / `.max` | 둘 다 `{ p5: 5, p50: 50, p95: 95 }` |
| `compareAggregations([], 4).rms` | `{ p5: null, p50: null, p95: null }` |
| `normalizeRelative([100, 50, 20, 40, null], 3.5, 82.5)` | `[100, 58.86076, 20.88608, 46.20253, null]` |
| `normalizeRelative([10], 50, 50.5)` | `[10]` |

부동소수 기대는 `toBeCloseTo(x, 4)`(`Distribution`은 필드마다 — `percentile(V, 5)`는 부동소수로 `3.5000000000000004`), 정수·`null`·빈 배열은 `toEqual`. `normalizeRelative` 뒤 입력 배열이 그대로인지 `toEqual`로 확인한다.

## 3. 바꾸지 않는 것
`segments.ts`(D 소유)의 `downsampleMax`·`labelAt`·`SEGMENT_FILL` 등, `segment-timeline.tsx`, 백엔드·API·DB, `package.json`·락파일.
