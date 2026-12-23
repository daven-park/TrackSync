---
id: "107"
title: 대체된 구간 헬퍼 삭제 (labelAt·SegmentShares·segmentShares)
status: Done
milestone: Post-MVP
domains: [UI, SEG]
prd: [FR-26, NFR-10]
depends_on: ["098", "103"]
---

# 107 대체된 구간 헬퍼 삭제

> D(구간 집계) 담당. 기준 `integration/frontend-waveform` `7cb8c02`(098 Done 재검증). 098 HANDOFF "D로 넘기는 것"의 삭제 요청과
> 103 contract 6절("삭제는 098이 마지막 호출부를 옮긴 태스크 뒤 별도 태스크로, D 승인")을 받아, 호출부가 0건이 된 `labelAt`·`SegmentShares`·`segmentShares`를
> `frontend/src/lib/segments.ts`에서 지운다. 103이 더한 대체 함수(`EXCLUSIVE_PRIORITY`·`labelsAt`·`exclusiveLabelAt`·`SegmentCoverage`·`segmentCoverage`·`percentOf`)는
> 한 글자도 바꾸지 않는다. 화면·동작 변화 0.

## 배경

- `labelAt`은 배열에서 처음 찾은 구간의 라벨, `segmentShares`는 분모가 구간 길이 합(Σraw)인 비율이다. 둘 다 겹친 구간에서 틀린 값을 낸다(103 배경).
  098이 호출부 넷(`waveform-overview` 막대 색, `waveform-detail` 막대 색·말풍선, `segment-timeline` 칸 막대 말풍선·비율 칸)을
  `exclusiveLabelAt`·`labelsAt`·`segmentCoverage`·`percentOf`로 옮겼고(098 T1~T13, Done), 098 spec 검증 기록이 컴포넌트 import 0건을 확인했다.
- 남은 참조는 정의(`segments.ts:38-57`)와 그 테스트뿐이다. 쓰지 않는 export는 잘못된 정의를 다시 import할 길을 남긴다 — 겹침을 두 번 세는 비율이 화면에 돌아올 수 있다.

### 삭제 안전성 조사 (설계 시, `7cb8c02`, 읽기 전용)

| 확인 | 결과 |
|---|---|
| `git grep -nwE 'labelAt\|segmentShares\|SegmentShares' -- . ':!specs'` | `frontend/src/lib/segments.ts` 4줄(정의·타입), `frontend/src/lib/segments.test.ts` 17줄(import 2·단언 15)뿐. 컴포넌트·e2e·백엔드·`docs/` 0건 |
| `segments.ts`를 import하는 파일 13개(`job-view`·`loudness-bars`·`result-area`·`segment-lanes`·`segment-timeline`·`waveform-detail`·`waveform-overview`와 그 테스트, `waveform.ts`·`waveform.test.ts`) | 가져오는 이름은 `Segment`·`isLoudness`·`isSegmentList`·`SEGMENT_FILL`·`UNCLASSIFIED_FILL`·`SEGMENT_LEGEND`·`EXCLUSIVE_PRIORITY`·`labelsAt`·`exclusiveLabelAt`·`percentOf`·`segmentCoverage`·`timelineEnd`. 세 이름 0건 |
| 재수출(barrel) | `frontend/src/lib`에 `index.*` 없음. 다른 모듈이 `segments`를 다시 export하지 않음 |
| 다른 로컬 브랜치(`develop`·`main`·`qa`·`youtube-link-e2e`·`feature/*` 6개) | 각 `merge-base..브랜치` diff에서 세 이름을 **새로 더하는** `+` 줄 0건 — 병합 때 호출부가 되살아날 경로 없음 |
| D 092(`feature/segmentation-evaluation` `6dd9b61`) | Python `compare_shares.legacy`는 백엔드 비교 지표라 그대로다(프런트 import 아님). 그 브랜치의 `frontend/`는 merge-base 뒤 변경 0줄 — 충돌 없음 |
| 103 대체 함수의 테스트 | `labelsAt`·`exclusiveLabelAt`·`segmentCoverage` 3개·`percentOf` 블록 6개가 독립적으로 100% 덮는다. `labelAt`이 나오는 곳은 `exclusiveLabelAt` 블록 끝 대비 단언 1줄(`labelAt(talkFirst, 5)` → `talk`)뿐 |

판정: 삭제 안전. 외부 의존 0건, 대체 함수의 동작·테스트는 대비 단언 1줄 외에 영향 없음.

## 사용자 스토리

- 결과 화면을 보는 사람으로서, 겹친 시간을 두 번 세는 옛 비율이 어느 화면에도 다시 나오지 않기를 바란다.
- 프런트 구현자로서, 구간 라벨·비율을 구할 때 `segments.ts`에 맞는 정의(103) 하나만 보이길 바란다.

## 요구사항

- R1. **삭제.** `segments.ts`에서 `labelAt`·`SegmentShares`·`segmentShares` 세 export와 그 본문을 지운다. 다른 export는 이름·시그니처·본문을 바꾸지 않는다. (FR-26, NFR-10)
- R2. **테스트 정리.** `segments.test.ts`에서 세 이름을 쓰는 단언과 import 이름만 지운다. 다른 단언·픽스처·103 블록은 그대로 둔다(contract 2절). 새 단언을 더하지 않는다.
- R3. **음성 회귀 증거.** 테스트만 먼저 지운 상태에서 커버리지가 **세 이름의 본문 줄에서만** 100% 아래로 떨어지고, 정의까지 지운 뒤 typecheck가 통과해 다른 importer가 없음을 보인다.
  끝 상태 `git grep`으로 세 이름이 `frontend/`에서 0건이다. (NFR-10)
- R4. **범위.** 바뀌는 파일은 `segments.ts`·`segments.test.ts` 둘뿐이다. 컴포넌트·e2e·백엔드·`package.json`·락파일·공용 문서 0줄.

## 수용 기준

| ID | 수용 기준 (Given / When / Then) | 요구사항 | 티어 |
|---|---|---|---|
| AC-1 | Given T1 커밋, When `git grep -nwE 'labelAt\|segmentShares\|SegmentShares' -- frontend`, Then 0건; `segments.ts`의 export 목록이 contract 1절 "남는 export" 14개와 정확히 같다 | R1, R3 | 검토 |
| AC-2 | Given T1 커밋, When `git diff 7cb8c02 -- frontend/src/lib/segments.ts`, Then `-` 줄만 있고 모두 contract 1절 "지우는 줄" 범위 안이다(`+` 줄 0); 103 대체 함수 본문 0줄 변경 | R1 | 검토 |
| AC-3 | Given T1 커밋, When `git diff 7cb8c02 -- frontend/src/lib/segments.test.ts`, Then contract 2절 표의 줄만 바뀐다 — 단언 삭제 19줄(`labelAt` 11·`segmentShares` 8), import 2줄 재작성(이름 제거만), 테스트 이름 1개 변경; 103 블록 6개는 `labelAt(talkFirst, 5)` 1줄 삭제 외 0줄 | R2 | 검토 |
| AC-4 | Given 테스트만 지운 중간 상태(커밋 안 함), When 프런트 vitest 커버리지, Then 실패하고 미달 줄이 `segments.ts`의 `labelAt`·`segmentShares` 본문에만 있다(RED 증거); Given 정의까지 지운 상태, Then lint·typecheck·vitest 통과, 커버리지 구문·분기·함수·라인 100% | R3 | unit(전체 실행) |
| AC-5 | Given 107 커밋 범위, Then 바뀐 파일이 `frontend/src/lib/segments.ts`·`frontend/src/lib/segments.test.ts`·`specs/107-*`뿐이고 `scripts/agent_scope.py --range` exit 0; 프런트 build 통과 | R4 | 전체 + 검토 |

## 계약

[contract.md](contract.md) — 남는 export, 지우는 줄, 테스트 파일 줄별 변경 표.

## 범위 밖

- 103 대체 함수의 동작 변경·새 단언(순서 무관성 등은 103 AC-5가 이미 고정).
- 이미 Done인 079·082·091·097·098·103 문서의 `labelAt`·`segmentShares` 언급 — 당시 기록이라 고치지 않는다.
- D 092 `compare_shares.legacy` 주석("현재 segmentShares의 분모") — 다른 브랜치·백엔드 지표라 이 스펙 밖. 정의 자체(Σraw 분모)는 Python에 그대로 남으므로 틀린 서술은 아니다.
- 화면·e2e·Playwright(화면 변경 0), 백엔드, 의존성, `specs/README.md` 현황 행(통합 때 총괄).

## 미결 사항

없음. 삭제 요청은 098 HANDOFF(C), 삭제 시점·승인 주체는 103 contract 6절(D)에서 정해졌다. 이 스펙이 D 승인이다.

## 검증 기록

**spec-verify 2026-12-23 (Claude, T2) — 판정: 통과, 상태 Done.** 대상 HEAD `b498820`(107-T1), 범위 `7cb8c02..b498820`. 실행 로그는 `.agent-reports/107-T2-*.log`(gitignore), T1 원문은 `.agent-reports/107-T1*.{md,log}`.
환경: Node 22.24.0, `corepack pnpm@10.30.1` 오프라인. 설치·네트워크·포트·실데이터·e2e 없음.

**범위·계약 대조(검토)**
- AC-1: `git grep -nwE 'labelAt|segmentShares|SegmentShares' -- frontend` 출력 없음(exit 1). `segments.ts`의 `export` 14개가 contract 1절 목록과 이름·순서 그대로(`Segment`…`percentOf`).
- AC-2: `git diff 7cb8c02 -- frontend/src/lib/segments.ts` — hunk 1개 `@@ -35,27 +35,6 @@`, `-` 21줄(옛 38-58: `labelAt`·빈 줄·`SegmentShares`·빈 줄·`segmentShares`·빈 줄)·`+` 0줄. `SEGMENT_LABELS`·`isRecord` import 남음. 103 대체 6개 본문 0줄 변경.
- AC-3: `segments.test.ts` diff `-` 22·`+` 3 — import 2줄 재작성(`labelAt`·`segmentShares`만 제거, 나머지 이름·순서 같음), `labelAt` 단언 10줄(옛 65-74)·1줄(옛 177, `exclusiveLabelAt(talkFirst, 5)` 단언은 남음), `segmentShares` 단언 8줄(옛 93-100), 이름 1개 `keeps one legend name and color per label`. 103 블록 6개는 177줄 외 0줄, 새 `it`·`expect`·픽스처 없음.
- AC-5: 바뀐 파일 `frontend/src/lib/segments.ts`·`segments.test.ts`·`specs/107-*` 4개뿐. `python scripts/agent_scope.py --range 7cb8c02..HEAD` exit 0.

**음성 회귀 증거(AC-4, contract 3절)** — T1 RED 저장 로그(`107-T1-red2.log`): Tests 483 passed(483), 커버리지 임계 실패 4종, 미달 파일은 `segments.ts` 하나·미달 줄 `39-56`(옛 38-57 안). 다른 파일 미달 0.
첫 시도 `107-T1-red.log`는 `eslint-config.test.ts` 30초 초과 1건(482 passed, 1 failed)으로, 변경 없이 재실행한 것이 위 로그다(제품 무관 타이밍).

**테스트 파이프라인 — 프런트엔드(독립 재실행, HEAD `b498820`)**
- `pnpm lint` exit 0 · `pnpm typecheck` exit 0(TS2305 없음 — 다른 importer 없음)
- `pnpm test --pool forks --maxWorkers 2` — Test Files 88 passed (88), Tests 483 passed (483)(RED와 같은 수). 커버리지 Statements 100% (1663/1663), Branches 100% (1474/1474), Functions 100% (471/471), Lines 100% (1441/1441).
- `pnpm build` exit 0
- Playwright·브라우저 대조 안 함: 화면·동작 변화 0(쓰이지 않던 export와 그 단언만 삭제, 컴포넌트·e2e diff 0줄).
