# 098 인계 — C (2026-12-23, Done — T19 재검증 통과)

## 완료 (2026-12-23, T19)

- T19 재검증 통과 → 상태 Done. 터치 길게 누르기(원시 터치·`synthesizeTapGesture` 900ms) 상세·개요 창 밖 각 0번, 탭·끌기·느린 끌기 각 1번, 마우스·키보드 T15와 같음, 전체 게이트(483건 100%·build·Playwright 50) 통과. 기록은 spec.md "검증 기록" 재검증, 원문 `.agent-reports/098-T19/`.
- 남은 비차단: T18 e2e 개요 x 5%는 창 위 누름이라 창 밖 구분력 없음, 라이트 BGM 대비, 실기기 미확인. 098 밖: 아래 D 삭제 요청, `specs/README.md` 현황 행(총괄).

## 재개 (2026-12-23) — 당시 할 일(완료)

- T15가 터치 길게 누르기 1번 이동을 "확인 못 함·결함 아님"으로 넘겼지만 AC-13·contract 9절은 **0번**을 요구한다 → spec-verify 통과 철회, 상태 In Progress.
- 정정 설계: spec R8(길게 누르기 = 터치·펜, 500ms 이상, 4px 넘게 움직인 적 없음 → 0번; 짧은 탭·끌기·느린 끌기 1번), AC-15·16 추가, contract 3.3절, tasks T16~T19.
- **첫 태스크 — T16 (Codex)**: 상세 길게 누르기. 테스트 `waveform-detail.test.tsx` `it("keeps a touch long press from seeking")`(가짜 타이머),
  수정 `waveform.ts`(`LONG_PRESS_MS`·`TAP_SLOP_PX` export만)·`waveform-detail.tsx`. 커밋 `fix(frontend): keep a touch long press on the detail from seeking` + `Task: 098-T16`.
- 순서: T16 → T17(개요) → **G2**(고정 포트 E2E 슬롯) → T18(e2e) → T19(Claude 재측정·전체 게이트·spec-verify). G2 없으면 T17 뒤 멈춘다.
- 소유 범위는 아래 원래 표 그대로(C 파일만, D·B·백엔드 0줄). 기존 테스트 0줄 변경.

- 워크트리 `C:/Users/user/orca/workspaces/TrackSync/frontend-integration`, 브랜치 `integration/frontend-waveform`, 기준 HEAD `e3e7528`(103 Done).
- 근거: 원 위임서(`../qa/.orca/drops/TrackSync-Orca-Handoff.md`) B·C·D절, 103 contract 6절·HANDOFF, 097 contract 7절·검증 기록 비차단 관찰, 090 contract 1·7절,
  D 092 contract 1·5·6절(`../segmentation-evaluation` `6dd9b61`, 읽기 전용).
- 문서: [spec.md](spec.md) (R1~R10, AC-1~14) · [contract.md](contract.md) · [tasks.md](tasks.md) (T1~T14 Codex, T15 Claude, 관문 G1).
- 소유: C가 `waveform.ts`·`segment-lanes.tsx`(새)·`waveform-overview.tsx`·`waveform-detail.tsx`·`segment-timeline.tsx`와 그 테스트, 새 e2e `segment-overlap.spec.ts`만 편집한다.
  D `segments.ts`·`segments.test.ts`, B 파일, 백엔드, 의존성은 0줄. `specs/README.md` 현황 행은 통합 때 총괄.

## 첫 태스크 — T1 (Codex)

- AC-1. 테스트 `frontend/src/lib/waveform.test.ts` `it("clips and merges one label's segments into lane intervals")`.
- 수정 파일 `frontend/src/lib/waveform.ts` — contract 1.1절 `Interval`·`laneIntervals`, 기대값 1.1절 표 8행, `F1_SEGMENTS`는 103 contract 4절에서 복사.
- VERIFY `pnpm --dir frontend lint && pnpm --dir frontend typecheck && pnpm --dir frontend test --pool forks --maxWorkers 2` (Node 22, 커버리지 100%).
- 커밋 `feat(frontend): clip and merge segment lanes` + `Task: 098-T1` + `Co-Authored-By: Codex <noreply@openai.com>`.

## 정정 (2026-12-23, T5 STOPPED 뒤)

- 막대 라벨 시각의 분모를 `bars` → 실제 반환 막대 수 `values.length`로 고쳤다(contract 3.1·3.2절, spec R1·AC-5). `aggregateBars`가 끝 < `bars`초면 `ceil(끝)`개만 돌려주고
  `LoudnessBars`의 SVG 위치·`playedUntil`이 `values.length` 기준이라서다. T5는 240/240/480 메모 입력을 끝 240초·120초 경계로 바꾸고 짧은 100초 테스트(막대 100·50초 경계)를 더했다.
  T7은 0이 아닌 시작 보기 `{25, 50}` 단언을 더했다(호출 200). 집계·UI·기존 테스트 기대는 그대로.

## 순서·관문

T1→T2→T3→T4 · T5→T6 · T7→T8→T9→T10 · T11→T12→T13 (번호 순서로 하나씩) → **G1**(총괄: 고정 포트 E2E 슬롯) → T14 → T15(Claude 화면 대조·비용·spec-verify).
G1이 없으면 T1~T13까지 진행하고 멈춘다.

## 기존 기대 변경 (계획된 것만)

contract 6절 — `segment-timeline.test.tsx` 2개(T12 비율·문구, T13 말풍선 문구·위치), `waveform-detail.test.tsx` `aria-valuetext` 2줄(T9). 기존 e2e 0줄(겹침 없는 D 1200 입력이라 값 같음).

## D로 넘기는 것 (098 밖)

- **요청(2026-12-23, T15 확인 뒤):** `4b3c975` 기준 `frontend/src/components`의 `labelAt`·`segmentShares` 사용 0건(`git grep` 확인), 남은 곳은 `segments.ts` 정의와 `segments.test.ts` 기존 블록뿐이다.
  D 승인 뒤 D 스펙에서 두 함수와 그 테스트 블록을 삭제해 달라(커버리지 100% 유지). 칸 목록 export는 요청하지 않는다 — T15 비용 측정에서 긴 작업 0건.
- 098 밖 후속 후보(결정 필요): ~~터치 길게 누르기 규칙~~(재개로 098 안 T16~T19), 라이트 모드 BGM·미분류 색 대비(디자인 토큰, 공용).

- T13 뒤 컴포넌트의 `labelAt`·`segmentShares` import가 0건이 된다. 삭제(와 `segments.test.ts`의 해당 기존 블록 정리)는 D 승인 뒤 D 스펙에서.
- T15 비용 측정에서 막대 라벨 계산이 긴 작업(>50ms)의 원인이면 칸 목록 export(`exclusiveLabelAt` 일괄)를 D에 요청한다. 지금은 `useMemo`로 충분하다고 본다.
