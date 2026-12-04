# 079 계약 — 감지 구간 타임라인

공통 규칙은 [docs/contracts/README.md](../../docs/contracts/README.md#공통-규칙). 색·모양은 [075 계약](../075-service-theme/contract.md)·`ui.ts`, 아이콘은
[077 계약](../077-home-extras/contract.md#아이콘-lucide-react) 규칙. hex·임의 색 금지. API 변경 없음.
**배치 규칙**: 가장 긴 값(4시간 영상의 눈금 `04:12:38`)과 375px에서 넘치지 않게 — 눈금 줄은 `justify-between`, 비율 칸은 375px에서 2열.

## 라벨 표 (이 스펙의 단일 기준)

```ts
// frontend/src/lib/segments.ts
export const SEGMENT_LEGEND: Record<Segment["label"], { name: string; color: string }> = {
  singing: { name: "완곡 가창", color: "bg-secondary" },
  humming: { name: "짧은 허밍/후렴", color: "bg-secondary/45" },
  talk: { name: "대화/소통", color: "bg-outline" },
  bgm: { name: "BGM", color: "bg-surface-container-highest" },
};
```
순서(범례·비율 칸): singing → humming → talk → bgm. 상태 색(`tertiary`·`warning`·`error`)은 쓰지 않는다.
허밍은 가창의 옅은 색이다: 다크 테마에서 `primary-container`와 `secondary`가 같은 #b3b9f4라 처음 계약(`bg-primary-container`)으로는 두 라벨이 구분되지 않았다(2026-12-04 설계 대조 점검).

## `lib/segments.ts` 추가 함수

```ts
export type SegmentShares = Record<Segment["label"], number>;
export function segmentShares(segments: Segment[]): SegmentShares
export function timelineEnd(segments: Segment[], durationSeconds: number | null): number
```
- `segmentShares`: 라벨별 `endTime - startTime` 합 / 전체 합 × 100을 `Math.round`. 전체 합이 0이면 네 값 모두 0. 합이 100이 아닐 수 있다(반올림).
- `timelineEnd`: `durationSeconds`가 null이 아니면 그 값, 아니면 `Math.max(0, ...segments.map(s => s.endTime))`(빈 목록 0).

## `SegmentTimeline` (`frontend/src/components/segment-timeline.tsx`, 새, client)

```tsx
type Props = {
  segments: Segment[];
  durationSeconds: number | null;
  currentTime: number | null;          // 재생 중 위치(초), null = 표시 없음
  onSeek?: (seconds: number) => void;  // 플레이어가 있을 때만
};
export function SegmentTimeline(props: Props): JSX.Element | null
```
- `segments.length === 0` 또는 `timelineEnd(...) <= 0`이면 `null`.
- `end = timelineEnd(segments, durationSeconds)`, `useHours = end >= 3600`, `pct = (t) => `${(t / end) * 100}%``.

```
section aria-label="감지 구간"  CARD flex flex-col gap-4 p-4 md:p-6
├─ div flex flex-wrap items-center justify-between gap-x-4 gap-y-2
│   ├─ h2 flex items-center gap-2 text-lg font-semibold text-on-surface   <AudioWaveform className="size-5 shrink-0 text-secondary"/> "감지 구간"
│   └─ ul aria-label="범례"  flex flex-wrap gap-x-3 gap-y-1 text-xs text-on-surface-variant
│        li inline-flex items-center gap-1.5 ×4   <span aria-hidden class="size-2.5 shrink-0 rounded-full {color}"/> {name}
├─ div flex flex-col gap-1
│   ├─ div data-testid="segment-bar"  relative h-10 w-full overflow-hidden rounded-lg bg-surface-container  (+ onSeek 있으면 cursor-pointer)
│   │     onClick (onSeek 있을 때만): const r = e.currentTarget.getBoundingClientRect();
│   │                                 onSeek(Math.min(end, Math.max(0, ((e.clientX - r.left) / r.width) * end)))
│   │     aria-hidden="true"   (구간 칸은 장식 — 키보드 사용자는 트랙 목록으로 이동, 범위 밖 참고)
│   │   ├─ 구간마다 span  absolute inset-y-0 {color}   style={{ left: pct(start), width: pct(end - start) }}
│   │   └─ (currentTime !== null) span data-testid="segment-cursor"  absolute inset-y-0 w-0.5 -translate-x-1/2 bg-on-surface   style={{ left: pct(clamp(currentTime, 0, end)) }}
│   └─ div aria-hidden="true"  flex justify-between font-mono text-xs tabular-nums text-on-surface-variant
│        span ×5   formatTimestamp(end * k / 4, useHours)  (k = 0..4). k = 1·3은 `hidden sm:inline`(375px에서 `04:12:38` 다섯 개가 붙어 보여 세 개만 — 2026-12-04 설계 대조 점검)
├─ (onSeek) p text-sm text-on-surface-variant  "막대를 누르면 그 시각으로 이동해요"
└─ div flex flex-col gap-2
    ├─ dl grid grid-cols-2 gap-2 sm:grid-cols-4
    │     div ×4  rounded-lg border border-outline-variant p-3
    │        dt flex items-center gap-1.5 text-xs text-on-surface-variant   <span aria-hidden class="size-2 shrink-0 rounded-full {color}"/> {name}
    │        dd text-lg font-semibold tabular-nums text-on-surface   "{share}%"
    └─ p text-xs text-on-surface-variant  "분류된 시간 기준"
```
- 비율 칸의 접근 가능한 글자: `dt`+`dd`가 "완곡 가창 50%"처럼 읽힌다(테스트는 각 칸 `textContent`로 확인).

## 결과 영역 (`frontend/src/components/result-area.tsx`)

props에 `segments: Segment[]`를 더한다(그 밖 props 그대로).
```
videoId !== null:
  div flex flex-col gap-4 lg:sticky lg:top-6
    <VideoPlayer …/> <NowPlayingCard …/>
    <SegmentTimeline segments durationSeconds currentTime={currentTime} onSeek={(t) => setSeekRequest((prev) => ({ time: t, nonce: (prev?.nonce ?? 0) + 1 }))} />
videoId === null:
  section 한 열의 맨 위에  <SegmentTimeline segments durationSeconds currentTime={null} />   (onSeek 없음)
  그다음 복사 카드 → 트랙 카드 → 미리보기 (078 그대로)
```
- 트랙 재생(`onPlay`)과 같은 `setSeekRequest` 식을 쓴다(중복이면 작은 함수 `seek(time)` 하나로 묶어 두 곳에서 쓴다).

## 작업 화면 (`frontend/src/components/job-view.tsx`)

`<ResultArea … segments={content.timeline.segments} />` 한 prop만 더한다.

## 도메인 계약 갱신 (스펙 정의 커밋에서 Claude가)

[docs/contracts/domains/segmentation.md](../../docs/contracts/domains/segmentation.md) 라벨 표 `bgm` 행의 범례 "(범례 없음)" → "BGM (079 감지 구간 막대)".

## 사용자 문구 (한국어, 그대로 복사)

| 위치 | 문구 |
|---|---|
| 카드 | 감지 구간(영역 이름·제목) / 범례(목록 이름) |
| 범례·비율 | 완곡 가창 / 짧은 허밍/후렴 / 대화/소통 / BGM / {n}% / 분류된 시간 기준 |
| 안내 | 막대를 누르면 그 시각으로 이동해요 |

## 내부 인터페이스

- `SEGMENT_LEGEND`·`SegmentShares`·`segmentShares`·`timelineEnd`(`lib/segments.ts`), `SegmentTimeline`(`components/segment-timeline.tsx`), `ResultArea`의 `segments` prop.
