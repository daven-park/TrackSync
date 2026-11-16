---
id: "031"
title: 로컬 Google 로그인 완성 (설정 확인·실패 안내·로컬 설정 가이드)
status: Done
milestone: M2
domains: [IDN, UI]
prd: [FR-01, FR-21, NFR-02]
depends_on: ["008"]
---

# 031 로컬 Google 로그인 완성

## 배경
로그인 버튼(008)과 백엔드 OAuth(000: `api/auth.py`, `api/routers/auth.py`)는 구현돼 있지만 로컬에서 눌러 보면 동작하지 않는다(2026-11-17, 사용자). 직접 재현해 보니 원인은 기능 부재가 아니라 **설정이 빠졌을 때와 실패했을 때의 처리가 없는 것**이다.

1. `GOOGLE_CLIENT_ID`·`GOOGLE_CLIENT_SECRET`이 비어 있으면 `/auth/google/login`이 `client_id=`가 빈 주소로 Google에 보낸다 → 사용자는 Google의 "잘못된 요청" 화면을 본다. 서버는 이유를 알려주지 않는다.
2. 사용자가 동의 화면에서 취소하거나(`error=access_denied`), 상태 쿠키가 사라졌을 때(`MismatchingStateError`) `/auth/google/callback`이 처리하지 않은 예외로 **500 Internal Server Error** 흰 화면을 낸다(`oauth.google.authorize_access_token` 호출에 `OAuthError` 처리가 없다).
3. Google이 부르는 리다이렉트 주소(`http://localhost:8000/auth/google/callback`)와 자격 증명을 만드는 순서가 README에 없다(`.env.example`에 한 줄 주석만 있다). 로컬에서 시작하는 사람이 막히는 지점이다.

사용자 이름·이메일을 Google에서 받아 `UserRecord`를 만들고 세션 쿠키를 발급하는 성공 경로는 동작하고 테스트도 있다(`tests/test_auth.py`). 이 스펙은 그 경로를 바꾸지 않는다.
자격 증명(클라이언트 ID·비밀)은 Google Cloud Console에서 사용자가 직접 만들어야 하므로 코드가 대신할 수 없다 — 이 스펙은 그 과정을 안내하고, 빠졌을 때 화면이 알려 주게 한다.

개발용 우회 로그인(비밀번호·테스트 계정)은 만들지 않는다. NFR-02(Google OAuth만, 비밀번호 저장 없음)에 어긋난다. 테스트용 세션은 007(`SETLISTER_E2E=1` CLI)이 이미 있다.

## 사용자 스토리
- 로컬에서 개발하는 사용자로서, 로그인이 안 될 때 흰 화면이나 Google 오류가 아니라 이유와 해야 할 일을 보고 싶다.

## 요구사항
- R1. (FR-01) `GET /auth/google/login`은 Google 자격 증명(ID·비밀)이 하나라도 비어 있으면 Google로 가지 않고 `{SETLISTER_FRONTEND_URL}/login?error=not_configured`로 리디렉션(307)한다.
- R2. (FR-21) 로그인 시작 중 네트워크·메타데이터 조회 실패(`httpx.HTTPError`, `OAuthError`)는 `…/login?error=failed`로 보낸다.
- R3. (FR-21) `GET /auth/google/callback`에서 `OAuthError`가 나면 세션 쿠키 없이 `…/login?error=denied`(`error=access_denied`일 때) 또는 `…/login?error=failed`(그 외: 상태 불일치·토큰 오류 등)로 보낸다. 성공 경로는 그대로다.
- R4. (FR-21) 로그인 화면은 `error` 쿼리가 `not_configured`·`denied`·`failed`이면 해당 안내를 `role="alert"`로 보여 주고 Google 버튼은 그대로 둔다. 알 수 없는 값이나 없으면 아무것도 보이지 않는다.
- R5. (FR-21) README에 "로컬 Google 로그인" 절을 둔다: Google Cloud Console에서 OAuth 클라이언트(웹 애플리케이션)를 만들고, 리디렉션 URI `http://localhost:8000/auth/google/callback`과 승인된 JavaScript 원본을 등록하고, `.env`에 값을 채워 `--env-file .env`로 서버를 띄우고,
  `localhost`로 접속(`127.0.0.1` 금지)하는 순서. `.env.example`의 안내 주석을 같은 내용으로 맞춘다.
- R6. 안내 문구는 화면에서 사용자가 할 일을 말한다(비밀·키 값은 어디에도 쓰지 않는다). 서버 로그에는 실패 이유(`error` 코드)를 남긴다.
- R7. e2e 백엔드는 자격 증명이 항상 비어 있는 상태로 뜬다(개발자 셸의 `GOOGLE_*`가 e2e에 새지 않는다).
- R8. 자격 증명을 실제로 넣은 로컬 환경에서 Google 로그인으로 `/`까지 도착하는 것은 **수동으로 확인**한다(Google 계정이 필요해 자동 테스트로 못 한다). 확인 절차를 README 절에 적는다.

## 수용 기준

| ID | 수용 기준 (Given / When / Then) | 요구사항 | 티어 |
|---|---|---|---|
| AC-1 | Given 클라이언트 ID나 비밀이 비어 있음, When `GET /auth/google/login`, Then `Google authorize_redirect`를 부르지 않고 `리디렉션(307) → {FRONTEND_URL}/login?error=not_configured` | R1 | integration |
| AC-2 | Given 자격 증명이 있고 `authorize_redirect`가 `httpx.ConnectError`/`OAuthError`, When `GET /auth/google/login`, Then `리디렉션(307) → …/login?error=failed` | R2 | integration |
| AC-3 | Given 자격 증명이 있고 `authorize_redirect`가 성공, When `GET /auth/google/login`, Then Google 주소로 보낸다(기존 동작) | R1 | integration |
| AC-4 | Given `authorize_access_token`이 `OAuthError("access_denied")`, When `GET /auth/google/callback`, Then `리디렉션(307) → …/login?error=denied`이고 `Set-Cookie`에 세션 쿠키가 없고 `users`가 늘지 않는다 | R3 | integration |
| AC-5 | Given `MismatchingStateError`/그 외 `OAuthError`, When 콜백, Then `리디렉션(307) → …/login?error=failed`이고 세션 쿠키가 없다 | R3 | integration |
| AC-6 | Given 정상 토큰, When 콜백, Then 사용자를 만들거나 찾고 세션 쿠키와 `리디렉션(307) → FRONTEND_URL`(기존 동작, 회귀) | R3 | integration |
| AC-7 | Given 로그인 실패(R1~R3)가 일어남, Then 서버 로그에 `error` 코드가 한 줄 남는다 | R6 | unit |
| AC-8 | Given 비로그인 화면과 `?error=not_configured`·`denied`·`failed`, Then 각각 contract의 안내 문구가 `role="alert"`로 보이고 Google 버튼도 보인다 | R4 | unit |
| AC-9 | Given `?error=weird` 또는 `error` 없음, Then 안내(alert)가 없다 | R4 | unit |
| AC-10 | Given e2e 백엔드(자격 증명 없음)와 실제 프런트, When Google 버튼을 누름, Then 주소가 `/login?error=not_configured`가 되고 안내가 보인다 | R1, R4, R7 | e2e |
| AC-11 | Given e2e 설정, Then `E2E_ENV`가 `GOOGLE_CLIENT_ID`·`GOOGLE_CLIENT_SECRET`을 빈 문자열로 덮는다 | R7 | unit |
| AC-12 | Given README·`.env.example`·identity.md·계약 색인, Then 로컬 설정 절차(리디렉션 URI, `.env`, `--env-file`, `localhost`)와 새 응답이 코드와 같다 | R5, R8 | 문서 (spec-verify에서 확인) |
| AC-13 | Given 자격 증명을 넣은 로컬 환경 | R8 | 수동 (확인 못 하면 "확인 못 함"으로 기록) |

AC-13: Google 로그인 버튼 → 동의 → `/`에 도착해 상단바에 이메일이 보인다. 사용자가 자격 증명을 만든 뒤에만 가능하다.

## 계약
[contract.md](contract.md). 도메인 계약: [identity.md](../../docs/contracts/domains/identity.md).

## 데이터 변경
없음.

## 범위 밖
- 다른 로그인 제공자(카카오·네이버·GitHub 등), 이메일·비밀번호, 개발용 우회 로그인.
- 프로필 응답이 이상할 때(502 `invalid profile response from Google`)의 화면 안내 — 지금 동작 그대로(JSON 502).
- 세션 만료 시 자동 재로그인, 로그아웃 후 동작 변경, 도메인·HTTPS 배포용 쿠키 설정(`https_only`, `SameSite`).
- Google 자격 증명 자동 발급(불가능), 서버 시작 시 경고 로그(백로그).

## 미결 사항
없음.

## 검증 기록
- 날짜: 2026-11-17. 커밋 범위: `f76af6b..HEAD` (030·031 구현 커밋과 이 검증 커밋).
- 백엔드: ruff·format·mypy(53 파일) 통과. `pytest -m unit` 310 passed, `-m integration` 170 passed, 전체 `480 passed, 5 deselected`, `TOTAL 1871 0 290 0 100%`
  (`Required test coverage of 100% reached. Total coverage: 100.00%`). e2e(`-m e2e`) `5 passed`.
- 프런트엔드: lint·typecheck 통과, vitest `36 files, 227 passed`, 구문 603/603·분기 545/545·함수 173/173·라인 521/521(100%), build 통과, Playwright `28 passed`(기존 25 + 이 두 스펙의 3개).
- 수용 기준:

| AC | 테스트 | 결과 |
|---|---|---|
| AC-1 | test_auth.py::test_google_login_without_credentials_redirects_to_not_configured | 통과 |
| AC-2 | test_auth.py::test_google_login_failure_redirects_to_failed[discovery-unreachable, oauth-error] | 통과 |
| AC-3 | test_auth.py::test_google_login_delegates_to_oauth_client_and_redirects (자격 증명 픽스처) | 통과 |
| AC-4 | test_auth.py::test_google_callback_denied_redirects_without_a_session | 통과 |
| AC-5 | test_auth.py::test_google_callback_oauth_errors_redirect_to_failed[state-mismatch, invalid-grant] | 통과 |
| AC-6 | test_auth.py::test_google_callback_creates_new_user_and_sets_session_cookie 외 기존 콜백 테스트 | 통과 |
| AC-7 | test_auth_login_errors.py::test_login_error_redirect_points_at_the_login_page_and_logs_the_code | 통과 |
| AC-8 | login/page.test.tsx "shows the message for the %s login error and keeps the Google link"[3] | 통과 |
| AC-9 | login/page.test.tsx "shows no message for the query"[3] | 통과 |
| AC-10 | e2e/login.spec.ts "explains a missing Google configuration after the button is pressed" | 통과 |
| AC-11 | src/lib/e2e-env.test.ts | 통과 |
| AC-12 | README "로컬 Google 로그인"·`.env.example`·identity.md·계약 색인을 코드와 대조 | 확인 |
| AC-13 | 자격 증명을 넣은 로컬 환경에서 Google 로그인 → `/` | **확인 못 함**: Google 클라이언트 ID·비밀이 필요하다(사용자가 README 절차로 만든 뒤 확인) |

- 계약 대조: 응답은 FastAPI 기본 리디렉션(307)이다(스펙·계약의 "302" 표기를 "리디렉션(307)"로 고쳤다). `error` 값 3종·문구·`google_configured`·`login_error_redirect`·`LOGIN_ERRORS`(Map)가 계약과 같다.
  프로필 이상 502는 그대로. diff에 `Any`·`# type: ignore`·api 방향 import 없음.
- 직접 재현(구현 전): 자격 증명이 비면 `client_id=`가 빈 Google 주소로, 콜백 취소는 500이었다. 지금은 둘 다 로그인 화면 안내로 간다(e2e와 통합 테스트).
- 실제 Google 흐름(AC-13)은 확인하지 못했다. 로컬에서 동작하려면 사용자가 Google Cloud Console에서 OAuth 클라이언트를 만들어 `.env`에 넣어야 한다.
