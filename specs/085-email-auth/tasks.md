# 085 태스크

규칙: 태스크 하나 = 한 문장 동작 하나 = 테스트 함수 1~2개 = 소스 파일 1~2개 = 커밋 하나
(CONTRIBUTING.md 5.1). 모든 수용 기준은 아래 표에서 태스크 하나 이상에 연결돼야 한다.

공통
- **구현은 Codex**(codex-relay). 문서(PRD FR-30·31, ERD, 계약 색인, DESIGN.md, `.env.example`·README)는 스펙 정의 커밋에서 갱신했다.
- 백엔드 VERIFY: `uv run ruff check . && uv run ruff format --check . && uv run mypy && uv run pytest`(커버리지 100%). 프런트 VERIFY: `pnpm --dir frontend lint && pnpm --dir frontend typecheck && pnpm --dir frontend test`(Node 22).
- **새 의존성 금지**(hashlib·hmac·smtplib·secrets·email 표준 모듈만). 아키텍처 가드: `api`에 ML 라이브러리 금지, 새 최상위 패키지 금지.
- **보안**: 비밀번호·토큰 원문을 DB·로그에 남기지 않는다(개발용 보관함 파일 제외). 테스트에서 실제 SMTP에 접속하지 않는다(`smtplib.SMTP`를 흉내).
- 백엔드 테스트는 기존 픽스처(`tests/test_auth.py`의 `client_and_user_id`, `tests/test_job_list.py`의 `authed_client`)를 쓰고, `send_mail`은 `monkeypatch`로 받아 적는다. 실제 `data/` 금지.
- 값·문구·오류 본문·환경 변수 이름은 [contract.md](contract.md)에서 **그대로 복사**.

## 기존 테스트 변경
- T6: `tests/test_auth.py` — Google 콜백 쿠키가 `set_session_cookie(remember=True)`로 30일이 된다. 7일 `Max-Age`를 고정한 기대가 있으면 30일로(지금은 없다고 확인함, 있으면 바꾼다).
- T8: `tests/test_auth.py:67` `{"id": user_id, "email": "test@example.com"}` → `"emailVerified": True`를 더한다.
- T13: `frontend/src/app/login/page.test.tsx` — `:48`의 "Google 계정으로만 로그인할 수 있어요. 비밀번호는 저장하지 않아요." 기대를 지우고(문단 삭제), `:86` "has no email or password inputs" 테스트는 이 스펙과 반대가 되므로 "이메일 폼이 탭 안에 있다"로 바꾼다. 다른 기대(제목·Google 링크·031 오류·로그인 사용자 홈 이동)는 그대로.
- T13: `frontend/e2e/login.spec.ts`에 위 문단을 찾는 줄이 있으면 지운다(지금은 없다고 확인함).
- T17: `frontend/src/components/app-shell.test.tsx` — 셸이 `VerifyBanner`를 그리므로 `vi.mock("./verify-banner", () => ({ VerifyBanner: () => null }))`를 더한다.

## 수용 기준 → 태스크

| AC | 태스크 |
|---|---|
| AC-1 | T1 |
| AC-2 | T2 |
| AC-3 | T3 |
| AC-4 | T4 |
| AC-5 | T4 |
| AC-6 | T5 |
| AC-7 | T6, T22 |
| AC-8 | T7 |
| AC-9 | T8 |
| AC-10 | T9 |
| AC-11 | T10 |
| AC-12 | T11, T12 |
| AC-13 | T13 |
| AC-14 | T14 |
| AC-15 | T15 |
| AC-16 | T16 |
| AC-17 | T17, T18 |
| AC-18 | T19 |
| AC-19 | T20 |
| AC-20 | T20 (VERIFY와 spec-verify) |
| AC-21 | (문서 — 스펙 정의 커밋에서 갱신, spec-verify에서 확인) |
| AC-22 | T21, (설계 대조 점검·spec-verify 스크린샷) |

## 태스크

### T1 비밀번호를 scrypt로 해시하고 상수 시간으로 확인한다
- 담당: Codex
- AC: AC-1
- 테스트: unit — tests/test_passwords.py (새 파일. 형식·소금 다름·맞음/틀림·깨진 해시 False — `scrypt$x`, 빈 문자열, b64가 아닌 값)
- 수정 파일: src/setlister/api/passwords.py
- 메모: 계약 "비밀번호". `pytestmark = pytest.mark.unit`.
- 커밋: feat(api): hash passwords with scrypt
- [x] RED (passwords 없음)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (d7f7684)

### T2 메일을 SMTP·보관함·로그 중 하나로 보낸다
- 담당: Codex
- AC: AC-2
- 테스트: unit — tests/test_mailer.py (새 파일. `monkeypatch.setenv`·`delenv`로 세 경우: SMTP는 `patch("smtplib.SMTP")`의 호출(host·587·timeout)과 `starttls`·`login`·`send_message`, STARTTLS `0`·계정 없음이면 그 호출 없음; 보관함은 `tmp_path`에 파일 하나와 내용; 둘 다 없으면 파일 없음·`caplog`에 받는 사람·제목만(본문 없음))
- 수정 파일: src/setlister/api/mailer.py
- 메모: 계약 "메일".
- 커밋: feat(api): send mail by SMTP or a dev outbox
- [x] RED (mailer 없음)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (f9ed740)

### T3 한 번 쓰는 메일 토큰을 해시로 저장하고 소비한다
- 담당: Codex
- AC: AC-3
- 테스트: integration — tests/test_email_auth_tokens.py (새 파일. AC-3 — 만료는 `expires_at`을 직접 과거로 바꿔 확인; `normalize_email`·`password_problem` 경우들)
- 수정 파일: src/setlister/db/models.py, src/setlister/api/email_auth.py
- 메모: 계약 "데이터"·"토큰". SQLite 시간대 처리 주의(계약).
- 커밋: feat(api): store one-time email tokens as hashes
- [x] RED (토큰 없음)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (2da5bdc)

### T4 이메일로 가입하고 인증 메일을 보낸다
- 담당: Codex
- AC: AC-4, AC-5
- 테스트: integration — tests/test_email_signup.py (새 파일. AC-4·AC-5, `send_mail` 받아 적기로 본문의 링크 확인)
- 수정 파일: src/setlister/api/routers/email_auth.py, src/setlister/api/schemas.py, src/setlister/api/main.py
- 메모: 계약 "API" signup. 스키마 `SignupIn`·`AuthStatusOut`(`{"status": …}`). 검사 실패는 422(pydantic 검사기에서 `password_problem` 사유로 `ValueError`).
- 커밋: feat(api): sign up with email and send a verification link
- [x] RED (signup 없음)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (30cf078)

### T5 인증 링크를 처리하고 인증 메일을 다시 보낸다
- 담당: Codex
- AC: AC-6
- 테스트: integration — tests/test_email_verify.py (새 파일. AC-6 — `follow_redirects=False`로 307·Location 확인)
- 수정 파일: src/setlister/api/routers/email_auth.py
- 메모: 계약 "API" verify·resend. `FRONTEND_URL`은 `routers/auth.py`의 값을 가져다 쓴다.
- 커밋: feat(api): verify email links and resend them
- [x] RED (verify 없음)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (a31c7f3)

### T6 이메일·비밀번호로 로그인하고 로그인 유지를 고른다
- 담당: Codex
- AC: AC-7
- 테스트: integration — tests/test_email_login.py (새 파일. AC-7 — `set-cookie` 헤더의 `Max-Age=2592000`·`HttpOnly`·`SameSite=lax`, remember false면 `Max-Age` 없음, 두 401 본문이 같음)
- 수정 파일: src/setlister/api/auth.py, src/setlister/api/routers/email_auth.py, src/setlister/api/routers/auth.py
- 메모: 계약 "세션 쿠키"(`secure_cookies`를 `api/auth.py`로 옮기고 `routers/auth.py`는 가져다 쓴다, Google 콜백도 `set_session_cookie(remember=True)`). 스키마 `LoginIn`. "기존 테스트 변경" T6.
- 커밋: feat(api): sign in with email and remember the session
- [x] RED (login 없음)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (eff65c5)

### T7 메일로 비밀번호를 재설정한다
- 담당: Codex
- AC: AC-8
- 테스트: integration — tests/test_password_reset.py (새 파일. AC-8)
- 수정 파일: src/setlister/api/routers/email_auth.py, src/setlister/api/schemas.py
- 메모: 계약 "API" forgot·reset. 스키마 `ForgotIn`·`ResetIn`.
- 커밋: feat(api): reset passwords by email
- [x] RED (reset 없음)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (d75ae8b)

### T8 미인증 사용자는 분석을 제출할 수 없고 /auth/me가 인증 상태를 준다
- 담당: Codex
- AC: AC-9
- 테스트: integration — tests/test_email_verified_gate.py (새 파일. AC-9 + 로그인 응답에도 `emailVerified`), tests/test_auth.py, tests/test_email_login.py (기존 기대 수정만)
- 수정 파일: src/setlister/api/auth.py, src/setlister/api/routers/jobs.py, src/setlister/api/routers/auth.py, src/setlister/api/schemas.py, src/setlister/api/email_auth.py, src/setlister/api/routers/email_auth.py
- 메모: 계약 "`/auth/me`·제출 제한"의 `user_out` — `/auth/me`와 `POST /auth/login`이 둘 다 쓴다(T8 STOPPED 뒤 보완). `tests/test_email_login.py`의 로그인 성공 응답 기대에 `emailVerified`가 있으면 맞게, 없으면 그대로 통과(테스트 줄에 추가됨). `me`는 `UserOut`을 만들어 돌려준다(인증 상태 계산에 DB가 필요 — `Depends(get_db)` 추가). "기존 테스트 변경" T8. 기존 제출 테스트(Google 사용자)는 그대로 통과해야 한다.
- 커밋: feat(api): gate job submission on a verified email
- [x] RED (emailVerified·403 없음)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (0f2640a)

### T9 같은 이메일의 Google 로그인을 비밀번호 계정과 합친다
- 담당: Codex
- AC: AC-10
- 테스트: integration — tests/test_auth.py (`test_google_callback_merges_an_email_account`: AC-10, 기존 콜백 흉내 방식)
- 수정 파일: src/setlister/api/routers/auth.py
- 메모: 계약 "Google 합치기".
- 커밋: feat(api): merge Google sign-in into an email account
- [x] RED (합치기 없음)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (eb8f2f8)

### T10 문의가 오면 운영자에게 메일을 보낸다
- 담당: Codex
- AC: AC-11
- 테스트: integration — tests/test_inquiries.py (`test_inquiry_notifies_the_operator`·`test_inquiry_survives_a_mail_failure`)
- 수정 파일: src/setlister/api/routers/inquiries.py
- 메모: 계약 "문의 알림".
- 커밋: feat(api): mail the operator about new inquiries
- [x] RED (운영자 메일 없음)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (992d046)

### T11 프런트의 로그인 사용자 정보가 인증 상태를 갖는다
- 담당: Codex
- AC: AC-12
- 테스트: unit — frontend/src/lib/auth.test.ts (`emailVerified` 없음 → true, false 유지, `"no"` → null)
- 수정 파일: frontend/src/lib/auth.ts
- 메모: 계약 "`lib/auth.ts` 변경". 다른 파일의 흉내(`{id, email}`)는 그대로 통과해야 한다.
- 커밋: feat(ui): read the email verification state
- [x] RED (emailVerified 없음)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (604f0d4)

### T12 프런트가 이메일 가입·로그인·재설정 API를 부른다
- 담당: Codex
- AC: AC-12
- 테스트: unit — frontend/src/lib/email-auth.test.ts (새 파일. 다섯 함수의 상태 코드 → 결과, `credentials: "include"`, 422 `field`)
- 수정 파일: frontend/src/lib/email-auth.ts
- 메모: 계약 "`lib/email-auth.ts`".
- 커밋: feat(ui): call the email auth API
- [x] RED (lib 없음)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (f84130d)

### T13 로그인 화면이 소개 카드·탭·이메일 구분 줄과 인증 안내를 보인다
- 담당: Codex
- AC: AC-13
- 테스트: unit — frontend/src/app/login/page.test.tsx (`it("shows feature cards, tabs and the email divider", …)`, `it("shows the verified and invalid-token notices", …)` — 폼 컴포넌트는 `vi.mock("@/components/email-login-form", …)`·`…signup-form`으로 이름만 그리는 흉내)
- 수정 파일: frontend/src/app/login/page.tsx, frontend/src/components/email-login-form.tsx, frontend/src/components/email-signup-form.tsx
- 메모: 계약 "로그인 화면". 아이콘 `AudioWaveform`·`Copy`·`Share2`·`LogIn`·`UserPlus`. "기존 테스트 변경" T13. 두 폼 컴포넌트는 T14·T15에서 만든다 — 이 태스크에서는 두 파일을 **빈 껍데기**(`export function EmailLoginForm(): JSX.Element | null { return null; }` 형태, 테스트로 덮이지 않으면 `/* v8 ignore */` 없이 페이지 테스트가 실제 껍데기를 그려 덮게)로만 만든다.
- 커밋: feat(ui): redesign the login page with email tabs
- [x] RED (탭·카드 없음)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (4aae4a0)

### T14 이메일 로그인 폼이 로그인하고 오류를 알려 준다
- 담당: Codex
- AC: AC-14
- 테스트: unit — frontend/src/components/email-login-form.test.tsx (새 파일. `vi.mock("@/lib/email-auth", …)`, `next/navigation` 흉내. AC-14)
- 수정 파일: frontend/src/components/email-login-form.tsx
- 메모: 계약 "`EmailLoginForm`". 아이콘 `Eye`·`EyeOff`.
- 커밋: feat(ui): add the email login form
- [x] RED (로그인 폼 없음)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (9bb4235)

### T15 이메일 회원가입 폼이 약관 동의 뒤 가입하고 인증 안내를 보인다
- 담당: Codex
- AC: AC-15
- 테스트: unit — frontend/src/components/email-signup-form.test.tsx (새 파일. AC-15)
- 수정 파일: frontend/src/components/email-signup-form.tsx
- 메모: 계약 "`EmailSignupForm`".
- 커밋: feat(ui): add the email signup form
- [x] RED (가입 폼 없음)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (361059e)

### T16 비밀번호 찾기·재설정 화면이 셸 없이 동작한다
- 담당: Codex
- AC: AC-16
- 테스트: unit — frontend/src/components/forgot-password-form.test.tsx, frontend/src/components/reset-password-form.test.tsx (새 파일들. AC-16 — 화면 문구·결과별 안내·두 비밀번호 불일치는 요청 없음), frontend/src/components/app-shell.test.tsx (`/password/forgot`에 셸 없음)
- 수정 파일: frontend/src/components/forgot-password-form.tsx, frontend/src/components/reset-password-form.tsx, frontend/src/app/password/forgot/page.tsx, frontend/src/app/password/reset/page.tsx, frontend/src/components/app-shell.tsx
- 메모: 계약 "비밀번호 화면". page 파일은 폼을 감싸기만(reset은 `Suspense`). page 파일이 async가 아니면 v8 제외 없이 테스트로 덮거나, 폼 테스트로 충분하면 page는 `/* v8 ignore start/stop */`(076·081 방식, 이유 주석).
- 커밋: feat(ui): add forgot and reset password pages
- [x] RED (비밀번호 화면 없음)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (c40ce68)

### T17 미인증 사용자에게 셸 위에 인증 안내 띠가 보인다
- 담당: Codex
- AC: AC-17
- 테스트: unit — frontend/src/components/verify-banner.test.tsx (새 파일. `vi.mock("@/lib/auth")`·`@/lib/email-auth`. 미인증 → 띠·다시 보내기 성공/실패 문구, 인증·비로그인 → 없음), frontend/src/components/app-shell.test.tsx (흉내 추가·셸 본문 맨 위 자리)
- 수정 파일: frontend/src/components/verify-banner.tsx, frontend/src/components/app-shell.tsx
- 메모: 계약 "인증 안내 띠". 아이콘 `MailWarning`. "기존 테스트 변경" T17.
- 커밋: feat(ui): show a verify-email banner
- [x] RED (띠 없음)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (a5e02b1)

### T18 제출 패널이 미인증 403을 안내한다
- 담당: Codex
- AC: AC-17
- 테스트: unit — frontend/src/components/submit-panel.test.tsx (`it("explains the verify-email gate", …)`: 링크·파일 제출 403 → "이메일 인증을 마친 뒤 분석할 수 있어요")
- 수정 파일: frontend/src/components/submit-panel.tsx
- 메모: 계약 "제출 패널".
- 커밋: feat(ui): explain the verify-email gate on submit
- [x] RED (403 안내 없음)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (ceb6b2a)

### T19 이용약관·개인정보처리방침 초안 페이지가 있다
- 담당: Codex
- AC: AC-18
- 테스트: unit — frontend/src/app/terms/page.test.tsx, frontend/src/app/privacy/page.test.tsx (새 파일들. 배지·h1·절 제목·수집 항목 목록)
- 수정 파일: frontend/src/app/terms/page.tsx, frontend/src/app/privacy/page.tsx
- 메모: 계약 "약관 초안" — 문장을 그대로 복사.
- 커밋: feat(ui): add draft terms and privacy pages
- [x] RED (약관 없음)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (ed55f7b)

### T20 실제 서버로 가입·인증·로그인·재설정을 끝까지 한다
- 담당: Codex
- AC: AC-19, AC-20
- 테스트: e2e — frontend/e2e/email-auth.spec.ts (새 파일. 쿠키 없는 컨텍스트(`browser.newContext({ storageState: { cookies: [], origins: [] } })`)로: 고유 이메일 회원가입 → 보관함(`data/e2e-mail`)에서 그 이메일의 가장 새 파일을 읽어 `/auth/verify?token=` 링크 열기 → `/login?verified=1` 안내 → 이메일·비밀번호·로그인 상태 유지로 로그인 → 홈, 상단바에 그 이메일, "이메일 인증" 띠 없음 → 로그아웃 → 비밀번호 찾기 → 보관함의 재설정 링크 → 새 비밀번호 → 로그인 성공), frontend/e2e/e2e-env.ts (`E2E_ENV`에 `SETLISTER_MAIL_OUTBOX: "data/e2e-mail"` 추가)
- 수정 파일: frontend/e2e/email-auth.spec.ts, frontend/e2e/e2e-env.ts, frontend/e2e/login.spec.ts
  - 유형: 확인 테스트 — T1~T19 뒤 처음부터 통과한다. 가드 확인: 로그인 뒤 기대 이메일을 한 글자 바꿔 실패를 확인하고 되돌린다(보고서에 적기).
- 기존 테스트 변경(T20 STOPPED 뒤 보완): `frontend/e2e/login.spec.ts`의 "입력칸 0개" 기대(`:59` `page.locator("input")).toHaveCount(0)`)는 이 스펙과 정반대다 → 지우고, 대신 폼 "이메일로 로그인"이 보인다는 기대로 바꾼다. 같은 테스트의 다른 기대(제목·Google 링크 주소·셸 없음)는 그대로.
- 메모: 보관함 경로는 백엔드 작업 디렉터리 기준(Playwright webServer `cwd: ".."`) → 테스트에서는 저장소 루트 기준 `../data/e2e-mail`을 Node `fs`로 읽는다. VERIFY에 이 스펙과 전체 `pnpm --dir frontend test:e2e`, 백엔드 `uv run pytest`. 포트가 쓰이고 있으면 STOPPED.
- 커밋: test(e2e): sign up, verify, sign in and reset a password
- [x] RED N/A (확인 테스트, 가드: 기대 이메일 한 글자 변경 → 1 failed)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (96ca3e9)

### T21 fix: 로그인 화면의 한국어가 낱말 중간에서 줄바꿈되지 않는다
- 담당: Codex
- AC: AC-22
- 테스트: unit — frontend/src/app/login/page.test.tsx (로그인 화면 `main`이 `break-keep` 클래스를 갖는다)
- 수정 파일: frontend/src/app/login/page.tsx
- 메모: 계약 "배치 규칙"(2026-12-05 설계 대조 점검 — 1440px에서 제목이 "직 / 접"으로 끊겼다). 클래스 하나만 더한다.
- 커밋: fix(ui): keep Korean words whole on the login page
- [x] RED (break-keep 없음)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (a36c80d)

### T22 fix: 없는 계정용 더미 해시를 소스에 적지 않고 시작할 때 만든다
- 담당: Codex
- AC: AC-7
- 테스트: unit — tests/test_email_login.py (`DUMMY_PASSWORD_HASH`가 `scrypt$16384$8$1$`로 시작하고, 솔트(4번째 `$` 뒤)를 base64로 풀면 16바이트이며 **0으로만 된 바이트가 아니다**(지금의 고정값은 솔트가 0), `verify_password("abc12345", DUMMY_PASSWORD_HASH)`가 False. 새 해시 문자열을 테스트에 적지 않는다)
- 수정 파일: src/setlister/api/routers/email_auth.py
- 메모: 계약 "login" 보완(2026-12-06 — PR #2에서 GitGuardian 등 비밀 스캐너가 고정 해시를 고엔트로피 비밀로 볼 수 있다). `import secrets`, `DUMMY_PASSWORD_HASH = hash_password(secrets.token_urlsafe(32))`. 기존 로그인 테스트(비교한 해시의 접두사 확인)는 그대로 통과해야 한다.
- 커밋: fix(api): build the dummy login hash at startup instead of hard-coding it
- [x] RED (솔트가 0)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (23033c8)
