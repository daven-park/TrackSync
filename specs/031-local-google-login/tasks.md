# 031 태스크

규칙: 태스크 하나 = 한 문장 동작 하나 = 테스트 함수 1~2개 = 소스 파일 1~2개 = 커밋 하나
(CONTRIBUTING.md 5.1). 모든 수용 기준은 아래 표에서 태스크 하나 이상에 연결돼야 한다.

공통
- 백엔드 VERIFY: `uv run ruff check . && uv run ruff format --check . && uv run mypy && uv run pytest -q`(라인+브랜치 100%).
  프런트 VERIFY: `pnpm --dir frontend lint && pnpm --dir frontend typecheck && pnpm --dir frontend test`(Node 22: `PATH=$HOME/.nvm/versions/node/v22.21.1/bin:$PATH`).
- 테스트는 실제 Google·네트워크를 쓰지 않는다: `oauth.google`의 `authorize_redirect`·`authorize_access_token`을 `patch.object`로 바꾼다(기존 `tests/test_auth.py` 방식).
- 비밀·실제 자격 증명을 파일·로그·출력에 쓰지 않는다. `.env`를 읽지 않는다.

## 기존 테스트 변경

- T2: `tests/test_auth.py::test_google_login_delegates_to_oauth_client_and_redirects`는 자격 증명이 비어 있는 테스트 환경에서 돈다.
  이제 비어 있으면 `not_configured`로 가므로 `monkeypatch.setattr(oauth.google, "client_id", "id")`·`"client_secret", "secret"`을 먼저 넣는다(AC-3 회귀 확인으로 이름 유지).
- T5: `frontend/src/app/login/page.test.tsx`의 `vi.mock("next/navigation", ...)`에 `useSearchParams`를 더한다(`new URLSearchParams(...)`를 돌려주는 호이스트 변수).

## 수용 기준 → 태스크

| AC | 태스크 |
|---|---|
| AC-1 | T2 |
| AC-2 | T3 |
| AC-3 | T2 |
| AC-4 | T4 |
| AC-5 | T4 |
| AC-6 | T4 (기존 테스트 회귀) |
| AC-7 | T1 |
| AC-8 | T5 |
| AC-9 | T5 |
| AC-10 | T6 |
| AC-11 | T6 |
| AC-12 | T7 |
| AC-13 | (수동 — spec-verify에서 "확인 못 함" 또는 확인으로 기록) |

## 태스크

### T1 로그인 실패는 로그인 화면으로 보내고 이유를 한 줄 로그로 남긴다
- AC: AC-7
- 테스트: unit — tests/test_auth_login_errors.py::test_login_error_redirect_points_at_the_login_page_and_logs_the_code
- 수정 파일: src/setlister/api/routers/auth.py (`login_error_redirect`), src/setlister/api/auth.py (`google_configured`)
- 커밋: feat(api): redirect failed google logins back to the login page
- 메모: `google_configured`는 T2의 테스트가 쓴다. 이 태스크에서는 `login_error_redirect`의 Location(`{FRONTEND_URL}/login?error=<code>`)과 caplog 경고(`setlister.auth`, "google login failed: <code>")를 단언하고, `google_configured`는 `oauth.google.client_id`·`client_secret` 값으로 참·거짓을 단언하는 두 번째 테스트로 덮는다.
- [x] RED (import 실패)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T2 자격 증명이 비어 있으면 Google로 가지 않고 설정 안내로 보낸다
- AC: AC-1, AC-3
- 테스트: integration — tests/test_auth.py::test_google_login_without_credentials_redirects_to_not_configured, ::test_google_login_delegates_to_oauth_client_and_redirects (변경)
- 수정 파일: src/setlister/api/routers/auth.py (`google_login`)
- 커밋: feat(api): explain a missing google configuration instead of sending an empty client id
- [x] RED (authorize_redirect가 빈 client_id로 불림)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T3 로그인 시작 중 네트워크·OAuth 오류는 실패 안내로 보낸다
- AC: AC-2
- 테스트: integration — tests/test_auth.py::test_google_login_failure_redirects_to_failed (parametrize: `httpx.ConnectError`, `OAuthError`)
- 수정 파일: src/setlister/api/routers/auth.py (`google_login`의 try/except)
- 커밋: feat(api): turn google discovery failures into a login page message
- [x] RED (예외가 그대로 전파)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T4 콜백의 OAuth 오류는 500 대신 취소·실패 안내로 보낸다
- AC: AC-4, AC-5, AC-6
- 테스트: integration — tests/test_auth.py::test_google_callback_denied_redirects_without_a_session, ::test_google_callback_oauth_errors_redirect_to_failed (parametrize: `MismatchingStateError`, `OAuthError("invalid_grant")`); 기존 `test_google_callback_creates_new_user_and_sets_session_cookie` 회귀
- 수정 파일: src/setlister/api/routers/auth.py (`google_callback`)
- 커밋: feat(api): answer a cancelled or failed google callback with a login page message
- 메모: 쿠키 없음은 `SESSION_COOKIE_NAME not in response.cookies`, `users` 수는 세션으로 센다.
- [x] RED (OAuthError가 500으로 전파)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T5 로그인 화면이 error 쿼리에 맞는 안내를 보여 준다
- AC: AC-8, AC-9
- 테스트: unit — frontend/src/app/login/page.test.tsx ("shows the message for each login error and keeps the Google link", "shows no message without a known error")
- 수정 파일: frontend/src/app/login/page.tsx (`LOGIN_ERRORS`, `Suspense`, `useSearchParams`)
- 커밋: feat(ui): show why a google login failed on the login page
- [x] RED (안내 없음)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T6 e2e 백엔드는 자격 증명 없이 뜨고, 버튼을 누르면 설정 안내가 보인다
- AC: AC-10, AC-11
- 테스트: unit — frontend/e2e/e2e-env.test.ts는 e2e 폴더 밖이라 vitest가 안 본다 → `frontend/src/lib/e2e-env.test.ts`(vitest, `../../e2e/e2e-env`를 import해 두 값이 `""`임을 단언); e2e — frontend/e2e/login.spec.ts ("explains a missing Google configuration after the button is pressed")
- 수정 파일: frontend/e2e/e2e-env.ts, frontend/e2e/login.spec.ts
- 커밋: test(e2e): show the not-configured message when google login is pressed without credentials
- [x] RED (E2E_ENV에 GOOGLE_* 없음; e2e 자체는 T2 이후 셸에 값이 없으면 통과)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T7 로컬 Google 로그인 설정을 문서로 남긴다
- AC: AC-12
- 테스트: 없음 (문서; spec-verify가 코드와 대조)
- 수정 파일: README.md ("로컬 Google 로그인" 절), .env.example, docs/contracts/domains/identity.md ("상태" 문장)
- 커밋: docs(readme): explain local google login setup
- [x] RED N/A (문서 태스크)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT
