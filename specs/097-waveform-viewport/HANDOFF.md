# 097 인계 — C (2026-12-22, 설계 확정·Planned)

- 워크트리 `C:/Users/user/orca/workspaces/TrackSync/waveform-visualization`, 브랜치 `feature/waveform-visualization`, 기준 HEAD `e20aff1`.
- 선행: 091(집계 함수, 수치 검증 끝 — 전체 게이트는 091 spec.md 검증 기록의 남은 항목), 082(현재 파형).
- 범위: 개요·상세 보기 창, 실제 폭 막대 수, 보기 폭·따라가기, 누르기/끌기/키보드 탐색(한 동작 = `onSeek` 최대 한 번), 원본 음량 말풍선, 음량 없는 경로 회귀.
  D 연동 표시(배타 색·분류 띠·겹친 라벨·미분류 범례·비율 칸)는 contract 7절 계약만 — 098.
- 문서: [spec.md](spec.md) (R1~R9, AC-1~16) · [contract.md](contract.md) · [tasks.md](tasks.md) (T1~T15, 관문 G1).
- specs/README.md 표 행 추가는 공용 문서라 통합 때 총괄이 한다.

## 첫 태스크 — T1 (Codex)
- AC-1. 테스트 `frontend/src/lib/waveform.test.ts` `it("sizes overview and detail bars from the rendered width")`.
- 수정 파일 `frontend/src/lib/waveform.ts` — contract 1절 상수·`View`·`overviewBarCount`·`detailBarCount`.
- VERIFY `pnpm --dir frontend lint && pnpm --dir frontend typecheck && pnpm --dir frontend test --pool forks --maxWorkers 2` (Node 22, 커버리지 100%).
- 커밋 `feat(frontend): size waveform bars from the rendered width` + `Task: 097-T1`.

## 의존성·순서
- T1→T2→T3→T4→T5(같은 파일, 순서대로) · T6·T7(서로 독립, T1 뒤) — 관문 없음.
- **G1**(총괄): B 090이 `segment-timeline.tsx`·props를 바꾸지 않았고 `currentTime`·`onSeek` 의미가 같음을 확인. 그 뒤 T8~T13.
- T8→T9(T4·T6·T7 필요) · T10→T11→T12(T4·T5·T6·T7 필요) · T13(T2·T3·T9·T12 필요) · T16(Codex, `segment-timeline.spec.ts` 음량 null 고정 — T14 재시도 선행) → T14(T13·T16, 고정 포트 E2E 슬롯 필요) · T15(Claude, spec-verify).
- 098(D 연동)은 D `segments.ts`의 `EXCLUSIVE_PRIORITY`·`exclusiveLabelAt`·`labelsAt`·`segmentCoverage`·`percentOf` 커밋 뒤.
