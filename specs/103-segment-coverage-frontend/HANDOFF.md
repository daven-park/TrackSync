# 103 인계 — D (2026-12-23, 설계 확정·Planned)

- 워크트리 `C:/Users/user/orca/workspaces/TrackSync/frontend-integration`, 브랜치 `integration/frontend-waveform`, 기준 HEAD `663b032`.
- 소유: D가 `frontend/src/lib/segments.ts`·`segments.test.ts`를 단독 편집한다. 다른 파일(호출부·e2e·백엔드·의존성)은 건드리지 않는다.
- 근거: D 092 contract 1~4·6절과 Python 기준 `src/setlister/segmentation/coverage.py`·`tests/test_segment_coverage.py`(`feature/segmentation-evaluation` `6dd9b61`, 읽기 전용),
  로컬 097 contract 7절(C 쪽 수용 계약)·090 contract 7절(공용 정의).
- 문서: [spec.md](spec.md) (R1~R6, AC-1~7) · [contract.md](contract.md) · [tasks.md](tasks.md) (T1~T5 Codex, T6 Claude 검증).
- `specs/README.md` 현황 표 행 추가는 공용 문서라 통합 때 총괄이 한다.

## 첫 태스크 — T1 (Codex)

- AC-1. 테스트 `frontend/src/lib/segments.test.ts` `it("lists every label covering a moment in exclusive priority order")`.
- 수정 파일 `frontend/src/lib/segments.ts` — contract 2절 `EXCLUSIVE_PRIORITY`, 2.1절 `labelsAt`. 기대값 contract 4.1절 `labelsAt` 열, 픽스처 contract 4절 `F1_SEGMENTS`.
- VERIFY `pnpm --dir frontend lint && pnpm --dir frontend typecheck && pnpm --dir frontend test --pool forks --maxWorkers 2` (Node 22, 커버리지 100%).
- 커밋 `feat(frontend): list the labels covering a moment by priority` + `Task: 103-T1` + `Co-Authored-By: Codex <noreply@openai.com>`.

## 순서

T1 → T2 → T3 → T4 → T5(같은 두 파일, 순서대로) → T6(Claude spec-verify). 관문 없음. 브라우저·Playwright 없음(화면 변경 0).

## 098(C)로 넘기는 것

contract 6절 — 호출부 줄별 전환 표, 기존 테스트 비율 기대 변경, `labelAt`·`segmentShares` 삭제 시점, 미분류 0초 판단,
097 T15 관찰(마우스 오른쪽 버튼 이동, 터치 말풍선 부재, 길게 누르기, 320·375px 분류 띠·범례 높이, 막대별 `exclusiveLabelAt` 비용). 103은 아무것도 구현하지 않는다.
