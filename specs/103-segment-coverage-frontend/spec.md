---
id: "103"
title: 구간 겹침·배타 시간 프런트 계산 (X2-BC 선행 — segmentCoverage·exclusiveLabelAt·labelsAt·percentOf)
status: Done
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

## 검증 기록

**spec-verify 2026-12-23 (Claude, T6) — 통과.** 커밋 범위 `663b032..f13d1a1`(스펙 기준 HEAD `663b032` — 정의 커밋 `0915d63`·첫 구현 T1 `0135288` 앞 — ~ T5 검토 기록). 원문 로그는 `.agent-reports/103-T6/`(gitignore).

환경: Windows 워크트리 `f13d1a1` 깨끗한 상태, Node 22.24.0, `corepack pnpm@10.30.1` 오프라인(097-T15와 같은 방식). 설치·네트워크·포트·브라우저·E2E·실데이터 없음.

**테스트 파이프라인 — 프런트엔드(이 스펙이 바꾼 쪽, test-pipeline "바꾼 스택만")**
- `pnpm lint` exit 0 · `pnpm typecheck` exit 0
- `pnpm test --pool forks --maxWorkers 2` — Test Files 87 passed (87), Tests 467 passed (467). 커버리지 Statements 100% (1614/1614), Branches 100% (1428/1428), Functions 100% (456/456), Lines 100% (1401/1401).
  (v8 리포터가 전부 100%인 파일 줄을 생략해 요약 줄만 출력됨. 097 기준 461건 → 467건 = 새 `it` 6개.)
- `pnpm build` exit 0
- Playwright: 실행하지 않음 — 화면 변경 0(호출부·e2e 0줄 변경을 아래 diff로 확인, tasks T6 메모). 브라우저 확인도 같은 이유로 하지 않았다(확인 못 함이 아니라 대상 없음).
- 백엔드: 미실행. 범위에서 `src/`·`tests/`·`pyproject.toml`·`uv.lock` 변경 0파일.

**수용 기준 대조** (`segments.test.ts` verbose 재실행 `11 passed`에서 이름 확인, 전체 467건에 포함)

| AC | 테스트 | 결과 |
|---|---|---|
| AC-1 | `segments.test.ts` lists every label covering a moment in exclusive priority order | 통과 |
| AC-2 | `segments.test.ts` picks the highest-priority label at a moment | 통과 |
| AC-3 | `segments.test.ts` returns null without a valid length and clips segments to the video | 통과 |
| AC-4 | `segments.test.ts` measures union, exclusive and overlapping time like the backend fixtures | 통과 |
| AC-5 | `segments.test.ts` gives the same coverage whatever the segment order | 통과 |
| AC-6 | `segments.test.ts` rounds each share of the video length on its own | 통과 |
| AC-7 | 전체 실행(87파일 467건, 커버리지 100%) + 기존 블록 5개 `it`(checks, downsamples and labels · computes label shares of the classified time · finds the timeline end · isSegmentList 2개) 통과 + 아래 diff 검토 | 통과 |

**AC-7 diff 검토**
- `git diff --stat 663b032..HEAD`: `frontend/src/lib/segments.ts`(+69)·`frontend/src/lib/segments.test.ts`(+156/−2)·`specs/103-segment-coverage-frontend/` 4파일뿐.
- `segments.test.ts`의 삭제 줄은 import 목록 2줄뿐 — 기존 이름 11개 모두 유지, 새 이름 6개 추가. 기존 `it` 3개·`describe("isSegmentList")` 블록의 삭제·변경 줄 0.
- `segments.ts`의 삭제 줄 0 — 기존 export 본문 불변, 파일 끝에 추가만.
- 호출부 컴포넌트·e2e·`package.json`·락파일·백엔드 변경 0파일. `scripts/agent_scope.py --range 663b032..HEAD` exit 0.

**계약 대조**
- contract 2절 export 다섯 개(`EXCLUSIVE_PRIORITY`·`SegmentCoverage`·`segmentCoverage`·`labelsAt`·`exclusiveLabelAt`)와 `percentOf`의 이름·시그니처·필드 순서가 코드와 글자 그대로 같다. 추가 export 없음(`coveredSeconds`는 지역 변수).
- 2.3절 스윕: 결측 검사(`null`·`<= 0`·`!Number.isFinite`), `[0, D)` 자르기와 `b > a`일 때만 이벤트, `time`으로만 정렬, `time > prev`일 때만 칸 측정 뒤 같은 시각 이벤트 전부 적용, `unclassified = D − 덮인 시간` — O(n log n).
- 2.4절 `Math.round(seconds / durationSeconds * 100)` 연산 순서 그대로, 보정·분기 없음.
- 4절 픽스처: 테스트 상수 `F1_SEGMENTS`·`E1`~`E5`·`C1`이 contract 코드 블록·표와 같고, 기대값이 4절 표·4.1절(13개 시각 + 빈 목록)·4.2절 표 전부와 같다. E6 인덱스 `(4,0,6,2,7,5,3,1)`과 역순 `toEqual`.
- 설계 원칙(CONTRIBUTING 3.1): diff에 `any`·`@ts-ignore`·`as` 좁히기·새 추상화·새 의존성 없음.

**남은 것**: `specs/README.md` 현황 행 추가와 도메인 계약 `segmentation.md` 겹침·비율 규칙은 통합 때 총괄 몫(이 커밋에서 편집하지 않음). 098(C)은 이 함수들을 import해 화면 전환을 시작할 수 있다(contract 6절·HANDOFF).
