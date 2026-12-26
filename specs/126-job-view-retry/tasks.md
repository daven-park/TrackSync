# 126 태스크

공통 VERIFY: `frontend/`에서 `pnpm lint && pnpm typecheck && pnpm test`(라인·브랜치·함수·구문 100%).
`any`·`@ts-ignore`·`as` 단언 추가 금지. 문서(`*.md`, `specs/`, `docs/`)는 고치지 않는다.

| AC | 태스크 |
|---|---|
| AC-1, AC-2, AC-3, AC-4, AC-5 | T1 |

### T1 결과 화면이 일시 실패를 두 번까지 다시 시도한다

- 담당: Codex
- AC: AC-1~AC-5
- 테스트: unit — frontend/src/components/job-view.test.tsx — contract 3절 표의 4개 테스트(새로), 기존 실패 테스트는 contract 3절 마지막 문단대로 8초 진행 뒤 확인(RED: 새 테스트가 지금 코드에서 실패)
- 수정 파일: frontend/src/components/job-view.tsx, frontend/src/components/job-view.test.tsx
- 커밋: `fix(ui): retry transient job status failures before giving up`
- 메모: contract 1절. `fetchBody`·`PROBLEMS`·JSX는 그대로. 타임라인 재시도 타이머도 `stop()`에서 지운다(`stops polling and ignores a late answer after unmounting` 유지). 기존 `stubApi`·`reply` 헬퍼를 쓴다. 실제 타이머 테스트에서 `findByText`가 기본 1초 안에 못 찾으므로 실패 경로 테스트는 가짜 타이머로 바꾼다.
- [ ] RED
- [ ] GREEN
- [ ] VERIFY
- [ ] COMMIT

### T2 Dev에 배포해 확인한다 (Claude)

- 담당: Claude
- 125-T5와 함께 수동 릴리스. 진행 중 결과 화면이 계속 갱신되는지 본다.
