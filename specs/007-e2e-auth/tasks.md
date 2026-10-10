# 007 태스크

공통: 세션 CLI 테스트는 모두 `tests/test_e2e_session.py`(unit, in-process)에서 `main()`을 직접 호출한다.
환경은 `monkeypatch.setenv`/`delenv`로 만들고 DB는 `tmp_path` 파일(`sqlite:///{tmp_path}/e2e.db`) — `data/`는 건드리지 않는다.
CLI는 모듈 전역 `engine`/`SessionLocal` 대신 `make_engine(SETLISTER_DATABASE_URL)`로 자기 엔진을 만든다.
순서 이유: 성공 경로(T2)가 먼저 있어야 T3의 검사들이 "통과한 뒤 이어지는 코드"를 갖고 100% 커버리지를 유지한다.
T2에서 DB 주소·비밀키는 `os.environ[...]`로 읽어 없으면 KeyError로 크게 실패한다 (폴백 없음) — T3이 그것을 구체적 거부 메시지로 바꾼다.
Playwright 태스크의 VERIFY는 `pnpm --dir frontend lint/typecheck/test` + `pnpm --dir frontend test:e2e`.

## 수용 기준 → 태스크

| AC | 태스크 |
|---|---|
| AC-1 | T1 |
| AC-2 | T2 |
| AC-5 | T3 |
| AC-6 | T4 |
| AC-3 | T5 |
| AC-4 | T6 |

## 태스크

### T1 `SETLISTER_E2E`가 없으면 세션 CLI가 실패하고 DB를 열지 않는다
- AC: AC-1
- 테스트: unit — tests/test_e2e_session.py::test_cli_refuses_to_run_without_e2e_flag (DB URL·비밀키는 설정하고 `SETLISTER_E2E`만 없앤 채 종료 코드 1, stderr 문구, DB 파일 없음)
- 수정 파일: src/setlister/api/e2e_session.py
- 커밋: feat(api): add a guarded e2e session CLI
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T2 세션 CLI가 테스트 사용자를 한 번만 만들고 유효한 토큰을 출력한다
- AC: AC-2
- 테스트: unit — tests/test_e2e_session.py::test_cli_seeds_one_user_and_prints_a_valid_token (`main()` 두 번, 사용자 1명, stdout 토큰을 `decode_session_token`하면 그 사용자 id)
- 수정 파일: src/setlister/api/e2e_session.py
- 커밋: feat(api): seed the e2e user idempotently and print its session token
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T3 DB 주소나 JWT 비밀키가 없으면 세션 CLI가 실패하고 DB를 열지 않는다
- AC: AC-5
- 테스트: unit — tests/test_e2e_session.py::test_cli_refuses_without_explicit_database_url_and_jwt_secret (둘 중 하나씩 빼는 parametrize, 종료 코드 1, 이름 포함 stderr, DB 파일 없음)
- 수정 파일: src/setlister/api/e2e_session.py
- 커밋: feat(api): require an explicit database and JWT secret for the e2e session CLI
- 비고: 계약에 "필수"만 있고 실패 동작이 없던 부분을 계약에 추가했다 (이 문서 갱신 커밋).
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T4 API는 세션 CLI를 import하지 않고 테스트용 비밀키는 소스에 없다
- AC: AC-6
- 유형: 확인 테스트 — T3 이후 처음부터 통과한다 (가드 테스트). 대신 위반을 임시로 심어 실패하는 것을 한 번 눈으로 확인한다.
- 테스트: unit — tests/test_architecture.py::test_api_does_not_import_the_e2e_session_cli_or_embed_the_test_secret
- 수정 파일: —  (테스트만)
- 커밋: test(api): guard against a login bypass through the e2e session CLI
- [x] RED N/A (T3에서 구현; 위반을 심어 실패하는 것을 확인)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T5 Playwright가 테스트 사용자로 로그인한 상태로 시작한다
- AC: AC-3
- 테스트: e2e — frontend/e2e/auth.spec.ts ("starts signed in as the e2e user")
- 수정 파일: frontend/e2e/e2e-env.ts, frontend/e2e/global-setup.ts, frontend/playwright.config.ts, frontend/.gitignore, .gitignore (5개 — 설정·global setup이 같은 env를 공유하고 비밀 파일 ignore 두 곳을 함께 고쳐야 e2e가 한 번에 동작한다)
- 기존 테스트 변경: frontend/e2e/login.spec.ts가 로그아웃 상태를 단언하므로 `test.use({ storageState: { cookies: [], origins: [] } })`를 추가한다 (R4). catalog·shell은 로그인 여부와 무관해 그대로 둔다.
- 커밋: test(e2e): start Playwright sessions as a seeded test user
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T6 빈 storage state로는 로그아웃 상태다
- AC: AC-4
- 유형: 확인 테스트 — T5 이후 처음부터 통과할 수 있다
- 테스트: e2e — frontend/e2e/auth.spec.ts ("an empty storage state is signed out")
- 수정 파일: —  (테스트만)
- 커밋: test(e2e): confirm signed-out contexts stay signed out
- [x] RED N/A (T5에서 구현)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT
