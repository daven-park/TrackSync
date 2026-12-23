# 091 인계 — C (2026-12-22, 1단계 확정)

- 워크트리 `C:/Users/user/orca/workspaces/TrackSync/waveform-visualization`, 브랜치 `feature/waveform-visualization`, 기준 HEAD `9d066fb`.
- 1단계 범위: 순수 계산 함수 `frontend/src/lib/waveform.ts` — 막대 집계(max·median·p95·rms, 결측 `null`), 분포 비교, 상대 정규화. status **Planned**, 미결 사항 없음.
- 문서: [spec.md](spec.md) (R1~R3, AC-1~4) · [contract.md](contract.md) · [tasks.md](tasks.md) (T1~T3) · [RESEARCH.md](RESEARCH.md) · [FOLLOWUP.md](FOLLOWUP.md) (UI·접근성·반응형·재생 표시·분류 띠·D 연동·분석 1 비교·0.1초, 확정된 결정 포함).
- 총괄 결정(2026-12-22): RMS 잠정·절대 척도, 재구성 값이라 정확한 RMS로 표시 안 함, 비교는 합성 입력, Dev 조회 없음, "미분류", D 접근자는 D 책임(C 재작성 금지), 플레이어는 `currentTime`·`onSeek`만(드래그 미리보기, 놓으면 1번, 취소 0번), 결측은 `null`.

## Codex 첫 태스크 — T1
- AC-1·AC-2. 테스트 `frontend/src/lib/waveform.test.ts`: "aggregates seconds into bars by max, median, p95 and rms", "keeps missing seconds as null and never makes more bars than seconds".
- 수정 파일 `frontend/src/lib/waveform.ts`(새 파일). 기대값 contract.md 2절.
- VERIFY `pnpm --dir frontend lint && pnpm --dir frontend typecheck && pnpm --dir frontend test` (Node 22, 커버리지 100%).
- 커밋 `feat(frontend): aggregate loudness seconds into bars` + `Task: 091-T1` 트레일러.
