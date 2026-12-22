---
id: "103"
title: 구간 겹침·배타 시간 프런트 계산 (X2-BC 선행 — segmentCoverage·exclusiveLabelAt·labelsAt·percentOf)
status: Planned
milestone: Post-MVP
domains: [UI, SEG]
prd: [FR-14, FR-26, NFR-10]
depends_on: ["082", "097"]
---

# 103 구간 겹침·배타 시간 프런트 계산

> D(구간 집계) 담당. 기준 `integration/frontend-waveform` `663b032`. D 092 contract 6절 X2-BC 제안과 로컬 097 contract 7절을
> 받아 `frontend/src/lib/segments.ts`에 **순수 함수만 추가**한다. 화면 전환(배타 색·분류 띠·겹친 라벨 말풍선·미분류 범례·비율 칸)은
> 098(C)이 한다. 이 스펙은 기존 호출부와 기존 동작을 바꾸지 않는다.

## 배경

- 백엔드 구간은 겹친다. 같은 라벨끼리(청크 경계·병합), 다른 라벨끼리(가창과 대화가 같은 초) 모두 겹치고, 영상 끝을 넘기도 한다.
  Dev 분석 1에서 라벨별 시간 합 27,968초가 영상 21,845초보다 6,123초 길었다(handoff D). D 092가 이를 `[0, D)`로 자른 합집합·배타 시간으로
  나눠 재는 정의와 Python 기준 구현(`src/setlister/segmentation/coverage.py`, `feature/segmentation-evaluation` `6dd9b61`)을 확정했다.
- 프런트는 아직 그 정의를 모른다.
  - `segmentShares`(`frontend/src/lib/segments.ts:44-57`)는 분모가 **구간 길이 합**(Σraw)이라 겹친 시간을 두 번 세고, 영상 길이·미분류를 모른다.
    092 `compare_shares`의 `legacy`와 같다.
  - `labelAt`(`segments.ts:38-40`)은 **배열에서 처음 찾은 구간**의 라벨이다. 겹친 시각의 색이 API 응답 순서에 따라 달라진다.
    호출부: `segment-timeline.tsx:88`(082 칸 막대 말풍선), `waveform-detail.tsx:23,29`(상세 말풍선·막대 색), `waveform-overview.tsx:25`(개요 막대 색).
- 097 contract 7절은 098에서 이 둘을 `exclusiveLabelAt`·`labelsAt`·`segmentCoverage`·`percentOf`로 바꾸기로 했고, 그 함수는 D가 먼저 커밋해야 한다.

## 사용자 스토리

- 결과 화면을 보는 사람으로서, 가창·대화 비율이 **영상 길이 기준**이고 겹친 시간을 두 번 세지 않으며 분류 안 된 시간은 "미분류"로 따로 보고 싶다.
  숫자를 맞추려고 고친 비율이 아니라 잰 그대로를 보고 싶다.
- C(098) 구현자로서, 백엔드와 같은 정의의 계산 함수를 import만 해서 쓰고 싶다. 같은 함수를 화면 파일에 다시 만들지 않는다.

## 요구사항

- R1. **배타·합집합 시간.** `segmentCoverage(segments, D)`는 구간을 `[0, D)`로 잘라 라벨별 합집합(`unionSeconds`), 우선순위
  `EXCLUSIVE_PRIORITY = singing → humming → bgm → talk`로 한 라벨에만 준 배타 시간(`exclusiveSeconds`), 미분류(`D − 덮인 시간`),
  다른 라벨 2개 이상이 덮는 시간(`multiLabelSeconds`)을 돌려준다. 계산은 경계 이벤트 스윕(O(n log n))이며 입력 순서와 무관하다. (FR-14, FR-26)
- R2. **한 시각의 라벨.** `labelsAt(segments, t)`는 `start ≤ t < end`인 구간의 라벨을 중복 없이 우선순위 순으로, `exclusiveLabelAt(segments, t)`는
  그중 첫 라벨(없으면 `null`)을 돌려준다. 영상 범위로 자르지 않는다(호출자가 `[0, D)` 안의 시각만 묻는다). (FR-26)
- R3. **백엔드와 같은 값.** 092 contract 4절 고정 입력(F1·E1~E6)과 이 스펙의 C1을 넣으면 Python `segment_coverage`·`second_labels`와 같은 값(오차 1e-9 이하)을
  낸다. 같은 픽스처를 contract 4절에 그대로 복사해 고정한다. (FR-14, NFR-10)
- R4. **길이 결측.** D가 `null`·0 이하·유한하지 않으면 `segmentCoverage`는 `null`이다. 구간 길이 합 같은 다른 분모로 대신하지 않는다. (NFR-10)
- R5. **정직한 백분율.** `percentOf(seconds, D) = Math.round(seconds / D * 100)`. 항목마다 따로 반올림하고 합을 100에 맞추는 보정·최소 1% 올림을 하지 않는다. (NFR-10)
- R6. **추가만.** 기존 export(`Segment`·`SEGMENT_LEGEND`·`SEGMENT_FILL`·`UNCLASSIFIED_FILL`·`isLoudness`·`downsampleMax`·`labelAt`·`SegmentShares`·
  `segmentShares`·`timelineEnd`·`isSegmentList`)의 시그니처·동작과 기존 테스트, 호출부 컴포넌트·백엔드·의존성은 바꾸지 않는다. (FR-26)

## 수용 기준

| ID | 수용 기준 (Given / When / Then) | 요구사항 | 티어 |
|---|---|---|---|
| AC-1 | Given contract 4절 F1, When `labelsAt`, Then 0 → `["singing"]`, 5 → `[]`, 6.5 → `["bgm","talk"]`, 7 → `["talk"]`, 7.5 → `[]`, 12.5 → `["singing","bgm","talk"]`, 14 → `["singing","talk"]`(같은 라벨 한 번·bgm 끝 제외), 26.5 → `["singing","humming"]`(자르지 않음), −1 → `[]`; 빈 목록 → `[]`; `EXCLUSIVE_PRIORITY`가 `["singing","humming","bgm","talk"]` | R2 | unit |
| AC-2 | Given F1, When `exclusiveLabelAt`를 Python `second_labels` 칸 중앙(4.5·5.5·6.5·7.5·8.5·25.2)에서, Then `singing`·`null`·`bgm`·`null`·`singing`·`singing`(092 4절 F1 `second_labels` 값과 같음); 7 → `talk`; 빈 목록 → `null`; Given talk 0–10 뒤 singing 0–10(배열 순서), Then `exclusiveLabelAt` 5 → `singing`이고 기존 `labelAt` 5 → `talk` 그대로 | R2, R6 | unit |
| AC-3 | Given D가 `null`·0·−1·`NaN`·`Infinity`, When `segmentCoverage(F1 구간, D)`, Then `null`; Given E4(범위 밖만)·E5(빈 목록), Then D 10·union·exclusive 모두 0·unclassified 10·multi 0; Given C1(앞뒤 잘림·빈틈, 겹침 없음), Then union·exclusive singing 5·talk 2·unclassified 3·multi 0 | R1, R3, R4 | unit |
| AC-4 | Given F1·E1·E2·E3(겹침·같은 라벨 합집합·맞닿음), When `segmentCoverage`, Then contract 4절 표의 `durationSeconds`·`unionSeconds`·`exclusiveSeconds`·`unclassifiedSeconds`·`multiLabelSeconds`가 오차 1e-9 이하로 같고, 각 입력에서 `D = Σexclusive + unclassified`, `Σunion ≥ D − unclassified` | R1, R3 | unit |
| AC-5 | Given F1을 뒤집은 순서와 Python 테스트의 섞은 순서(인덱스 4,0,6,2,7,5,3,1), When `segmentCoverage`, Then 원래 순서 결과와 `toEqual`(E6) | R1, R3 | unit |
| AC-6 | When `percentOf`, Then (22.4, 25.4) → 88, (1, 25.4) → 4, (0.5, 25.4) → 2, (0, 25.4) → 0, (1.5, 25.4) → 6; 세 등분 (1, 3) → 33(세 개 합 99, 보정 없음); (1, 8) → 13·(6, 8) → 75(합 101, 보정 없음); (0.1, 3600) → 0(1%로 올리지 않음) | R5 | unit |
| AC-7 | Given 103 커밋 범위, Then 바뀐 파일이 `frontend/src/lib/segments.ts`·`segments.test.ts`·`specs/103-*`뿐이고 `segments.test.ts`의 기존 `it` 4개 블록(`checks, downsamples and labels`·`computes label shares of the classified time`·`finds the timeline end`·`describe("isSegmentList")`)은 한 글자도 바뀌지 않으며, 프런트 전체 lint·typecheck·vitest가 커버리지 100%로 통과 | R6 | unit(전체 실행) + 검토 |

## 계약

[contract.md](contract.md). 정의 원본: D 092 contract 1~4·6절(`feature/segmentation-evaluation`, 읽기 전용).
도메인 계약 `docs/contracts/domains/segmentation.md`의 겹침·비율 규칙 추가는 공용 문서라 총괄 몫이다(092 contract 7절) — 이 스펙은 편집하지 않는다.

## 범위 밖

- 화면 전환(098, C): `segment-timeline.tsx`·`waveform-overview.tsx`·`waveform-detail.tsx`·`loudness-bars.tsx`·새 `segment-lanes.tsx`. 인계 사항은 contract 6절·[HANDOFF.md](HANDOFF.md).
- `labelAt`·`segmentShares` 삭제 — 098이 모든 호출부를 옮긴 뒤 별도로 정한다.
- 백엔드·API·DB·의존성·락파일·`specs/README.md` 현황 표(통합 때 총괄).
- 092의 raw·clipped·중복 세 종류·구조 통계·점수 히스토그램 — 화면에 쓰지 않으므로 프런트에 옮기지 않는다(구현이 하나뿐인 추상화 금지와 같은 이유).

## 미결 사항

없음. 우선순위(2026-12-22 총괄 결정)·분모 D·보정 없음은 092에서 확정됐고, 함수 이름·시그니처는 092 6절·097 7절 그대로다.
