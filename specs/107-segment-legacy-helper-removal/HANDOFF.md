# 107 인계 — D (2026-12-23, 설계 확정·Planned)

- 워크트리 `C:/Users/user/orca/workspaces/TrackSync/frontend-integration`, 브랜치 `integration/frontend-waveform`, 기준 HEAD `7cb8c02`(098 Done 재검증).
- 소유: D가 `frontend/src/lib/segments.ts`·`segments.test.ts`만 편집한다. 컴포넌트·e2e·백엔드·의존성·공용 문서 0줄.
- 근거: 098 HANDOFF "D로 넘기는 것"(삭제 요청), 103 contract 3·6절(삭제 시점·D 승인), 092 contract 3·6절(`feature/segmentation-evaluation` `6dd9b61`, 읽기 전용).
- 문서: [spec.md](spec.md) (R1~R4, AC-1~5, 삭제 안전성 조사 표) · [contract.md](contract.md) · [tasks.md](tasks.md) (T1 Codex, T2 Claude 검증).
- 안전성: 설계 시 `git grep` 외부 참조 0건, barrel 없음, 다른 로컬 브랜치 9개가 세 이름을 새로 더하는 줄 0건(spec 배경 표).

## 첫 태스크 — T1 (Codex)

- AC-1~4. 테스트 `frontend/src/lib/segments.test.ts`(contract 2절 줄만), 수정 파일 `frontend/src/lib/segments.ts`(contract 1절 38-58 삭제).
- RED는 새 실패 테스트가 아니라 "테스트만 지운 상태의 커버리지 미달이 38-57에만 있음"(contract 3절 ①). 중간 상태는 커밋하지 않는다.
- VERIFY `pnpm --dir frontend lint && pnpm --dir frontend typecheck && pnpm --dir frontend test --pool forks --maxWorkers 2` (Node 22, 커버리지 100%).
- 커밋 `refactor(frontend): drop the replaced first-match label and share helpers` + `Task: 107-T1` + `Co-Authored-By: Codex <noreply@openai.com>`.

## 순서

T1 → T2(Claude: 범위 대조·게이트·spec-verify). 관문 없음. 브라우저·Playwright 없음(화면 변경 0).

## 멈출 지점

- ①RED 미달 줄이 `segments.ts` 38-57 밖이거나 다른 파일에 생기면 멈추고 보고한다(숨은 호출 경로).
- typecheck가 TS2305 등으로 실패하면 멈춘다 — importer가 있다는 뜻이므로 호출부를 고치지 말고 재설계한다.
