# 107 계약 — 대체된 구간 헬퍼 삭제

파일 둘: `frontend/src/lib/segments.ts`(정의 삭제)와 `frontend/src/lib/segments.test.ts`(단언 삭제). 둘 다 D 소유. 줄 번호는 기준 `7cb8c02`.

## 1. `segments.ts`

### 지우는 줄

| 줄 | 내용 |
|---|---|
| 38-40 | `export function labelAt(segments: Segment[], time: number): Segment["label"] \| null { … }` |
| 41 | 빈 줄 |
| 42 | `export type SegmentShares = Record<Segment["label"], number>;` |
| 43 | 빈 줄 |
| 44-57 | `export function segmentShares(segments: Segment[]): SegmentShares { … }` |
| 58 | 빈 줄 |

삭제 뒤 `downsampleMax`(31-36) 다음 빈 줄 하나를 두고 `timelineEnd`가 온다. 다른 줄은 `+`·`-` 모두 0.

- 비공개 `SEGMENT_LABELS`(3줄)는 **남는다** — `Segment` 타입과 `isSegment`가 쓴다. `segmentShares`만 쓰던 것이 아니다.
- import 줄(`isRecord`)은 그대로 쓰인다.

### 남는 export (14개, 이 순서·이름 그대로)

`Segment` · `SEGMENT_LEGEND` · `SEGMENT_FILL` · `UNCLASSIFIED_FILL` · `isLoudness` · `downsampleMax` · `timelineEnd` · `isSegmentList` ·
`EXCLUSIVE_PRIORITY` · `labelsAt` · `exclusiveLabelAt` · `SegmentCoverage` · `segmentCoverage` · `percentOf`

103 대체 6개(`EXCLUSIVE_PRIORITY`부터)의 본문·시그니처는 103 contract 2절과 글자 그대로다.

## 2. `segments.test.ts`

| 줄 | 블록 | 변경 |
|---|---|---|
| 4 | import | `labelAt, ` 제거(나머지 이름·순서 그대로) |
| 5 | import | `segmentShares, ` 제거(나머지 이름·순서 그대로) |
| 65-74 | `it("checks, downsamples and labels")` | `labelAt` 단언 10줄 삭제. 블록 이름 그대로(`SEGMENT_FILL` 라벨별 단언이 남는다) |
| 81 | `it("computes label shares of the classified time")` | 이름만 `it("keeps one legend name and color per label")`로 — 비율 단언이 사라져 옛 이름이 틀린 설명이 된다 |
| 93-100 | 같은 블록 | `segmentShares` 단언 8줄(4개 `expect`) 삭제 |
| 177 | `it("picks the highest-priority label at a moment")`(103) | `expect(labelAt(talkFirst, 5)).toBe("talk");` 1줄 삭제. 바로 위 `exclusiveLabelAt(talkFirst, 5)` → `singing`은 남긴다 |

- 남는 픽스처·도우미: `segment()`·`SEGMENTS`(`timelineEnd`·`isSegmentList`가 씀)·`F1_SEGMENTS`·`E1`~`E5`·`C1`·`talkFirst` 모두 그대로. 쓰이지 않게 되는 상수 없음.
- 103 블록 6개(`lists every label covering a moment in exclusive priority order`·`picks the highest-priority label at a moment`·
  `returns null without a valid length and clips segments to the video`·`measures union, exclusive and overlapping time like the backend fixtures`·
  `gives the same coverage whatever the segment order`·`rounds each share of the video length on its own`)는 177줄 외 0줄.
- `finds the timeline end`·`describe("isSegmentList")` 0줄.
- 새 `it`·새 `expect`·새 픽스처 없음.

## 3. 음성 회귀 증거 (테스트 전용 확인 규칙)

삭제는 실패하는 새 테스트로 RED를 만들 수 없으므로, 아래 두 단계 실행 출력을 RED·GREEN 증거로 쓴다. 중간 상태는 커밋하지 않는다.

1. **RED(테스트만 삭제).** 2절 변경만 적용하고 `segments.ts`는 그대로 둔 채 프런트 vitest 커버리지를 돌린다. 기대: 테스트는 모두 통과, 커버리지 임계 실패,
   `segments.ts`의 미달 줄이 1절 "지우는 줄"(38-57) 안에만 있고 다른 파일 미달 0. 이 출력이 "세 이름을 부르는 곳이 이 테스트뿐"이라는 증거다.
2. **GREEN(정의 삭제).** 1절을 적용하고 lint·typecheck·vitest 커버리지. 기대: typecheck 통과(다른 importer가 있었다면 TS2305로 실패),
   커버리지 구문·분기·함수·라인 100%, 테스트 수는 RED와 같다(`it` 삭제 없음).
3. **끝 확인.** `git grep -nwE 'labelAt|segmentShares|SegmentShares' -- frontend` 0건.

## 4. 바꾸지 않는 것

`segments.ts`의 1절 외 모든 줄, `segments.test.ts`의 2절 외 모든 줄, 컴포넌트·그 테스트·e2e·`waveform.ts`·백엔드·`package.json`·락파일·`docs/`·다른 스펙.
