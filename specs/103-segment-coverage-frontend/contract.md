# 103 계약 — 구간 겹침·배타 시간 프런트 함수

파일 하나: `frontend/src/lib/segments.ts`(D 소유)에 **추가만** 한다. 테스트는 `frontend/src/lib/segments.test.ts`에 새 `it`를 덧붙인다.
정의는 D 092 contract 1~2절(`feature/segmentation-evaluation` `6dd9b61`)과 같다. 이 문서의 값·이름은 Codex가 그대로 복사한다.

## 1. 시간 규약 (092 1절과 같음)

- 시간은 영상 기준 초(`number`). 구간은 `[startTime, endTime)` — 시작 포함, 끝 제외.
- D = `durationSeconds`. `null`, 0 이하, `Number.isFinite`가 아닌 값(`NaN`·`±Infinity`)이면 **결측**이다.
- 범위 `[0, D)`. 구간을 자른 길이 = `max(0, min(endTime, D) − max(startTime, 0))`. 길이 0 이하인 구간(끝 ≤ 시작, 범위 밖, `NaN` 시각)은 이벤트를 만들지 않는다
  (`b > a` 비교가 `NaN`에서 거짓이므로 따로 분기하지 않는다).
- 프런트 계산은 반올림하지 않는다. 반올림은 `percentOf` 한 곳에서만 한다.
- 백엔드는 `math.fsum`, 프런트는 일반 덧셈이다. 고정 입력에서 차이는 1e-12 수준이므로 테스트는 `toBeCloseTo(x, 9)`로 비교한다.

## 2. 추가 export

```ts
export const EXCLUSIVE_PRIORITY = ["singing", "humming", "bgm", "talk"] as const satisfies readonly Segment["label"][];

export type SegmentCoverage = {
  durationSeconds: number;                              // 검증을 통과한 D
  exclusiveSeconds: Record<Segment["label"], number>;   // 네 라벨 모두 있음, 없으면 0
  unionSeconds: Record<Segment["label"], number>;       // 네 라벨 모두 있음, 없으면 0
  unclassifiedSeconds: number;                          // D − 덮인 시간
  multiLabelSeconds: number;                            // 서로 다른 라벨 2개 이상이 덮는 시간
};

export function segmentCoverage(segments: Segment[], durationSeconds: number | null): SegmentCoverage | null;
export function labelsAt(segments: Segment[], time: number): Segment["label"][];
export function exclusiveLabelAt(segments: Segment[], time: number): Segment["label"] | null;
export function percentOf(seconds: number, durationSeconds: number): number;
```

- 이름·필드·순서는 092 contract 6절과 같다. 다른 export(예: 칸 목록, `coveredSeconds`)를 더 만들지 않는다.
- `EXCLUSIVE_PRIORITY`는 백엔드 `EXCLUSIVE_PRIORITY`·`labels_from_audioset` 규칙 순서와 같다(2026-12-22 총괄 결정). 기존 `SEGMENT_LABELS`
  (`singing, humming, talk, bgm` — 범례 순서)와 순서가 다르다. 기존 상수·`SEGMENT_LEGEND` 키 순서는 바꾸지 않는다.
- `any`·`as`(응답 좁히기 외)·`@ts-ignore` 금지. 새 의존성 없음.

### 2.1 `labelsAt(segments, time)`

`startTime ≤ time < endTime`인 구간이 하나라도 있는 라벨을 `EXCLUSIVE_PRIORITY` 순서로, 라벨마다 한 번만 돌려준다.
D를 받지 않으므로 범위로 자르지 않는다 — 호출자는 `[0, D)` 안의 시각만 묻는다. 구현 예: `EXCLUSIVE_PRIORITY.filter((label) => segments.some(...))`.

### 2.2 `exclusiveLabelAt(segments, time)`

`labelsAt(segments, time)[0] ?? null`. Python `second_labels`의 칸 k 라벨은 `exclusiveLabelAt(segments, (k + min(k + 1, D)) / 2)`와 같다(칸 중앙이 `[0, D)` 안이므로).
기존 `labelAt`(배열 순서 첫 구간)과는 겹친 시각에서만 다르다.

### 2.3 `segmentCoverage(segments, durationSeconds)` — 경계 이벤트 스윕 (092 3절)

1. D가 결측이면 `null`.
2. 구간마다 `a = max(startTime, 0)`, `b = min(endTime, D)`. `b > a`일 때만 이벤트 `{ time: a, delta: 1, label }`, `{ time: b, delta: -1, label }`.
3. 이벤트를 `time`으로만 정렬한다(`(x, y) => x.time - y.time`).
4. 라벨별 활성 수(`Record<label, number>`, 0으로 시작)와 `prev = 0`. 정렬된 이벤트를 시각별로 묶어 방문한다: 시각 t가 `prev`보다 크면 먼저 칸 `[prev, t)`의
   폭 `w = t − prev`를 잰다 — 활성 라벨 = `EXCLUSIVE_PRIORITY.filter(활성 수 > 0)`; 하나 이상이면 덮인 시간 `+= w`, 각 활성 라벨 `unionSeconds += w`,
   첫 활성 라벨 `exclusiveSeconds += w`; 둘 이상이면 `multiLabelSeconds += w`. 그다음 **같은 시각의 이벤트를 모두** 적용하고 `prev = t`.
5. 마지막 이벤트 뒤 `[prev, D)`는 덮이지 않는다. `unclassifiedSeconds = D − 덮인 시간`.

- 구간마다 모든 구간을 다시 훑는 방식(O(n²))은 쓰지 않는다. 라벨이 넷으로 고정이라 스윕은 정렬 뒤 O(n)이다.
- 결과는 입력 순서와 무관하다: 칸 폭은 서로 다른 이벤트 시각만으로 정해지고 칸을 시각 순으로 더하므로, 순서를 섞어도 같은 수를 같은 순서로 더한다(E6에서 `toEqual`).
- 맞닿은 구간(`[0,5)`와 `[5,10)`)은 겹침도 빈틈도 없다.

### 2.4 `percentOf(seconds, durationSeconds)`

`Math.round(seconds / durationSeconds * 100)` — 식의 연산 순서를 바꾸지 않는다(`seconds * 100 / D`는 .5 경계에서 다른 값을 낼 수 있다).
전제: `durationSeconds`는 `segmentCoverage(...).durationSeconds`(검증된 D). 결측 D에는 호출하지 않으므로 분기를 두지 않는다.
보정 없음: 항목별 합이 99·101이어도 그대로, 0보다 큰 작은 값이 0%여도 그대로다. 백엔드는 반올림하지 않으므로(092 1절) 반올림 규칙 차이(Python `round`의 짝수 반올림)는 생기지 않는다.

## 3. 바꾸지 않는 것

`Segment`·`SEGMENT_LABELS`(비공개)·`SEGMENT_LEGEND`·`SEGMENT_FILL`·`UNCLASSIFIED_FILL`·`isLoudness`·`downsampleMax`·`labelAt`·`SegmentShares`·`segmentShares`·`timelineEnd`·
`isSegment`·`isSegmentList`의 본문과 `segments.test.ts`의 기존 `it`/`describe` 블록. 호출부(`segment-timeline.tsx`·`waveform-detail.tsx`·`waveform-overview.tsx`·
`loudness-bars.tsx`·`job-view.tsx`·`result-area.tsx`)와 그 테스트, e2e, 백엔드, `package.json`·락파일.

## 4. 고정 입력 — 백엔드와 같은 값 (교차 언어 동등성)

출처: 092 contract 4절과 `tests/test_segment_coverage.py`(`feature/segmentation-evaluation` `6dd9b61`, 읽기 전용). 092는 F1·E1~E5를 `Fraction`으로 칸 중앙 전수 계산과
스윕 두 방법으로 검산했다. C1은 이 스펙이 더한 자르기·빈틈 입력이며 1절 정의로 손계산했다(앞쪽 −5~0 잘림, 5~8 빈틈, 10~12 잘림).

테스트 픽스처(`confidence: null`). 라벨, startTime, endTime 순서 그대로:

```ts
const F1_SEGMENTS: Segment[] = [
  { label: "singing", startTime: 0, endTime: 5, confidence: null },
  { label: "singing", startTime: 8, endTime: 30, confidence: null },
  { label: "talk", startTime: 10, endTime: 15, confidence: null },
  { label: "bgm", startTime: 12, endTime: 14, confidence: null },
  { label: "talk", startTime: 14, endTime: 16, confidence: null },
  { label: "humming", startTime: 26, endTime: 27, confidence: null },
  { label: "bgm", startTime: 6, endTime: 7, confidence: null },
  { label: "talk", startTime: 6.5, endTime: 7.5, confidence: null },
]; // D = 25.4
```

| 입력 | D | union s·h·b·t | exclusive s·h·b·t | unclassified | multi |
|---|---|---|---|---|---|
| F1 위 8개 | 25.4 | 22.4 · 0 · 3 · 7 | 22.4 · 0 · 1 · 0.5 | 1.5 | 6.5 |
| E1 맞닿음: singing 0–5, talk 5–10 | 10 | 5 · 0 · 0 · 5 | 5 · 0 · 0 · 5 | 0 | 0 |
| E2 같은 라벨 3중: singing 0–4, 1–5, 2–6 | 10 | 6 · 0 · 0 · 0 | 6 · 0 · 0 · 0 | 4 | 0 |
| E3 세 라벨 같은 1초: singing 0–1, talk 0–1, bgm 0–1 | 1 | 1 · 0 · 1 · 1 | 1 · 0 · 0 · 0 | 0 | 1 |
| E4 범위 밖만: talk 12–15 | 10 | 0 · 0 · 0 · 0 | 0 · 0 · 0 · 0 | 10 | 0 |
| E5 빈 목록 | 10 | 0 · 0 · 0 · 0 | 0 · 0 · 0 · 0 | 10 | 0 |
| C1 자르기·빈틈: singing −5–5, talk 8–12 | 10 | 5 · 0 · 0 · 2 | 5 · 0 · 0 · 2 | 3 | 0 |
| E6 F1 뒤집은 순서·인덱스 (4,0,6,2,7,5,3,1) 순서 | 25.4 | F1 결과와 `toEqual` | | | |
| 결측: F1 구간 + D `null`·0·−1·`NaN`·`Infinity` | — | `segmentCoverage` = `null` | | | |

(s = singing, h = humming, b = bgm, t = talk.) 표의 `durationSeconds`는 D 열 값 그대로다.

F1 해설(092 4절): talk 6.5–7.5는 bgm 6–7과 0.5초 겹쳐 7–7.5만 talk 배타다. talk 10–15와 14–16의 14–15는 같은 라벨 중복이라 union에 한 번만 든다.
bgm 12–14의 끝과 talk 14–16의 시작이 같은 14초(겹침 아님). humming 26–27은 전부 범위 밖. singing 8–30은 25.4에서 잘린다.
다른 라벨이 겹친 시간(multi) = 6.5–7(0.5) + 10–16(6) = 6.5.

### 4.1 한 시각의 라벨 (F1)

| t | `labelsAt` | `exclusiveLabelAt` | 근거 |
|---|---|---|---|
| 0 | `["singing"]` | `"singing"` | 시작 포함 |
| 4.5 | `["singing"]` | `"singing"` | `second_labels[4]` |
| 5 | `[]` | `null` | 끝 제외 |
| 5.5 | `[]` | `null` | `second_labels[5]` |
| 6.5 | `["bgm", "talk"]` | `"bgm"` | `second_labels[6]`, bgm이 talk보다 앞 |
| 7 | `["talk"]` | `"talk"` | bgm 끝 제외 |
| 7.5 | `[]` | `null` | `second_labels[7]`, talk 끝 제외 |
| 8.5 | `["singing"]` | `"singing"` | `second_labels[8]` |
| 12.5 | `["singing", "bgm", "talk"]` | `"singing"` | 세 라벨 |
| 14 | `["singing", "talk"]` | `"singing"` | talk 두 구간은 한 번, bgm 끝 제외 |
| 25.2 | `["singing"]` | `"singing"` | `second_labels[25]` 칸 중앙 (25 + 25.4) / 2 |
| 26.5 | `["singing", "humming"]` | `"singing"` | D를 모르므로 자르지 않음 |
| −1 | `[]` | `null` | |

빈 목록은 어느 시각이든 `[]`·`null`. 배열 순서 검사: `[talk 0–10, singing 0–10]`에서 `exclusiveLabelAt(…, 5)` = `"singing"`, 기존 `labelAt(…, 5)` = `"talk"`(바뀌지 않음).

### 4.2 `percentOf`

| 입력 | 결과 | 의미 |
|---|---|---|
| (22.4, 25.4) · (0, 25.4) · (1, 25.4) · (0.5, 25.4) · (1.5, 25.4) | 88 · 0 · 4 · 2 · 6 | F1 배타 singing·humming·bgm·talk·미분류 |
| (1, 3) | 33 | 세 등분 합 99 — 보정 없음 |
| (1, 8) · (6, 8) | 13 · 75 | 13 + 13 + 75 = 101 — 보정 없음 |
| (0.1, 3600) | 0 | 1%로 올리지 않음 |

## 5. 성능

- `segmentCoverage`는 렌더마다 한 번(구간 수 n, Dev 분석 1 기준 863개) — O(n log n).
- `exclusiveLabelAt`·`labelsAt`은 호출마다 O(n). 098이 막대마다 부르면 렌더당 (개요 ≤ 360 + 상세 ≤ 600) × n ≈ 83만 번 비교다. 103은 칸 목록 캐시를 만들지 않는다
  (구현 하나뿐인 추상화 금지). 098 화면 점검에서 느리면 `useMemo` 또는 칸 목록 export를 그때 D에 요청한다.

## 6. 098 전환 인계 (구현하지 않음)

097 contract 7절의 표를 그대로 따르며, 103이 제공하는 함수와 바꿀 자리는 다음과 같다.

| 지금(파일:줄, `663b032`) | 098에서 |
|---|---|
| `waveform-overview.tsx:25` `labelAt(segments, ((i + 0.5) / bars) * end)` | `exclusiveLabelAt` — 막대 가운데 시각, 없으면 `UNCLASSIFIED_FILL`(지금과 같음) |
| `waveform-detail.tsx:29` 막대 색 `labelAt(...)` | `exclusiveLabelAt` |
| `waveform-detail.tsx:23` 말풍선 `labelAt(segments, hover.time)` | `labelsAt` 전부를 `" + "`로(이름은 `SEGMENT_LEGEND[label].name`), 빈 배열이면 "미분류" |
| `segment-timeline.tsx:88` 082 칸 막대 말풍선 `labelAt` | `labelsAt` 같은 규칙 |
| `segment-timeline.tsx:177` `segmentShares(segments)`(분모 Σ구간 길이) | `segmentCoverage(segments, durationSeconds)` → `percentOf(exclusiveSeconds[label], D)` + 미분류, 결과 `null`이면 비율 칸 `—`, 문구 "영상 길이 기준" |
| 082 칸 막대(음량 없음 경로) 구간 그리기 | 겹친 구간을 배열 순서로 덧칠한다 — 098이 배타 색 또는 분류 띠(097 7절 `segment-lanes.tsx`)로 정한다 |

- 098이 기존 단위·e2e 테스트의 비율 기대를 바꾼다. 예: `segment-timeline.test.tsx`·`frontend/e2e/segment-timeline.spec.ts`의 "measured shares"는 구간이 겹치지 않고
  D = 1200이면 값이 같을 수 있지만, D가 구간 끝보다 길면 미분류가 생겨 달라진다. 098 spec-tasks에서 `grep segmentShares\|labelAt`으로 찾아 적는다.
- `labelAt`·`segmentShares` 삭제는 098이 마지막 호출부를 옮긴 태스크 뒤 별도 태스크로 한다(D 승인). 103은 지우지 않는다.
- "미분류가 0초보다 크면 미분류 N%"(097 7절): 부동소수 뺄셈으로 미분류가 1e-12 같은 작은 양수가 될 수 있다. 098은 `percentOf(unclassifiedSeconds, D) > 0` 또는
  1e-9 초과로 판단 기준을 정한다(0%를 보일지 숨길지는 098 결정).

### 6.1 098 설계 점검으로 넘기는 관찰 (097 T15, 구현하지 않음)

- **마우스 오른쪽 버튼.** 상세에서 오른쪽(또는 가운데) 버튼 누르고 떼기도 한 번 이동한다(097 tasks T10 메모 ①, `waveform-detail.tsx`에 `event.button` 검사 없음). 개요도 같다.
  098 권장: `pointerdown`에서 `event.pointerType === "mouse" && event.button !== 0`이면 무시하는 규칙을 계약에 넣고, 기존 097 단위 테스트에 오른쪽 버튼 0번 이동 기대를 더한다.
  브라우저 메뉴(`contextmenu`)는 막지 않는다.
- **모바일 위험.**
  - 말풍선은 호버로만 열린다. 터치에서는 `labelsAt` 겹친 라벨을 볼 길이 없다 — 끌기 미리보기 중 말풍선 표시 또는 범례·분류 띠로 대신할지 098이 정한다.
  - 길게 누르기는 터치에서 `contextmenu`·글자 선택을 띄울 수 있다. 위 오른쪽 버튼 규칙이 `pointerType === "touch"`를 막지 않게 한다(097 R9 `touch-pan-y`·터치 끌기 1번 이동 유지).
  - 분류 띠 4줄과 "미분류" 범례 항목이 320·375px에서 카드 높이와 범례 줄바꿈을 늘린다. 097 T15와 같은 320~1920 행렬로 가로 넘침 0px를 다시 잰다.
  - 막대마다 `exclusiveLabelAt`(5절)를 부르는 비용은 저사양 모바일에서 가장 크다. 따라가기 중 리렌더가 잦으므로 실측 뒤 필요하면 메모이즈한다.
  - 375px 위쪽 탭 줄 잘림(097 관찰 ③)은 B 셸 소유라 098 범위가 아니다.
