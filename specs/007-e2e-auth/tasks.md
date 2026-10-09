# 007 태스크

## 수용 기준 → 태스크

| AC | 태스크 |
|---|---|
| AC-1 | T1 |
| AC-2 | T2 |
| AC-3 | T3 |
| AC-4 | T4 |

## 태스크

### T1 `SETLISTER_E2E`가 없으면 세션 CLI가 실패하고 사용자를 만들지 않는다
- AC: AC-1
- 테스트: unit — tests/test_e2e_session.py::test_cli_refuses_to_run_without_e2e_flag
- 수정 파일: src/setlister/api/e2e_session.py
- 커밋: feat(api): add a guarded e2e session CLI
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT

### T2 세션 CLI가 테스트 사용자를 한 번만 만들고 유효한 토큰을 출력한다
- AC: AC-2
- 테스트: unit — tests/test_e2e_session.py::test_cli_seeds_one_user_and_prints_a_valid_token
- 수정 파일: src/setlister/api/e2e_session.py
- 커밋: feat(api): seed the e2e user idempotently and print its session token
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT

### T3 Playwright가 테스트 사용자로 로그인한 상태로 시작한다
- AC: AC-3
- 테스트: e2e — frontend/e2e/auth.spec.ts ("starts signed in as the e2e user")
- 수정 파일: frontend/e2e/global-setup.ts, frontend/playwright.config.ts, frontend/.gitignore, .gitignore
- 커밋: test(e2e): start Playwright sessions as a seeded test user
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT

### T4 빈 storage state로는 로그아웃 상태다
- AC: AC-4
- 유형: 확인 테스트 — T3 이후 처음부터 통과할 수 있다
- 테스트: e2e — frontend/e2e/auth.spec.ts ("an empty storage state is signed out")
- 수정 파일: frontend/e2e/auth.spec.ts
- 커밋: test(e2e): confirm signed-out contexts stay signed out
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT
