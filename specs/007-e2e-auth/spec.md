---
id: "007"
title: e2e 테스트용 로그인 세션
status: Done
milestone: M2
domains: [IDN]
prd: [FR-01]
depends_on: []
---

# 007 e2e 테스트용 로그인 세션

## 배경
작업·트랙 API가 모두 로그인을 요구하는데, Playwright e2e는 Google OAuth를 통과할 수 없다. 지금 e2e는
로그아웃 상태 화면만 검증한다(`frontend/e2e/login.spec.ts`). 또 e2e 백엔드가 개발용 DB(`data/setlister.db`)를 쓴다
(`db/database.py`의 `make_engine`이 `SETLISTER_DATABASE_URL`이 없으면 그 파일로 폴백하고, `api/auth.py`의 `_jwt_secret()`은
`SETLISTER_JWT_SECRET`이 없으면 개발용 기본값으로 폴백한다 — 프로덕션 동작은 그대로 둔다). 006의 상단바(`Topbar`)가
`/auth/me`를 호출하므로 로그인 상태에선 이메일이 보인다.

## 사용자 스토리
- 개발자로서 "로그인한 사용자가 업로드부터 복사까지" 흐름을 실제 백엔드로 e2e 검증하고 싶다.

## 요구사항
- R1. e2e 백엔드는 전용 DB `data/e2e.db`와 고정된 테스트용 JWT 비밀키를 쓴다.
- R2. 테스트 사용자 시드 + 세션 토큰 발급 CLI를 둔다. `SETLISTER_E2E=1`이 아니면 아무것도 하지 않고 실패한다.
  `SETLISTER_DATABASE_URL`·`SETLISTER_JWT_SECRET`이 환경에 없어도 실패한다 — 개발 DB(`data/setlister.db`)나
  기본 비밀키로 조용히 넘어가지 않는다. 환경 검사는 DB를 열기 전에 끝낸다.
- R3. 시드는 몇 번을 돌려도 사용자 하나만 남는다 (DB를 지우지 않고 재사용 — 다른 프로세스가 열어 둔 SQLite 파일을 지우면 어긋난다).
- R4. Playwright global setup이 CLI로 토큰을 받아 세션 쿠키를 storage state로 저장하고, 기본으로 모든 테스트가 로그인 상태로 시작한다. 로그아웃 상태가 필요한 테스트는 빈 storage state를 쓴다.
- R5. 프로덕션 API에 로그인 우회 엔드포인트를 만들지 않는다. 세션 CLI는 어떤 API 모듈(`main`·라우터)에서도
  import되지 않고, 테스트용 비밀키는 `src/`에 나타나지 않는다 (Playwright 설정에만 있다).

## 수용 기준

| ID | 수용 기준 | 요구사항 | 티어 |
|---|---|---|---|
| AC-1 | Given `SETLISTER_E2E`가 없음, When CLI 실행, Then 0이 아닌 코드로 끝나고 사용자가 생기지 않는다 | R2, R5 | unit |
| AC-2 | Given `SETLISTER_E2E=1`, When CLI를 두 번 실행, Then 사용자는 하나이고 출력 토큰은 `decode_session_token`으로 그 사용자 id가 된다 | R2, R3 | unit |
| AC-3 | Given 기본 storage state, When 브라우저 컨텍스트로 `GET /auth/me`, Then 200이고 이메일이 `e2e@example.com`이다 | R1, R4 | e2e |
| AC-4 | Given 빈 storage state, When `GET /auth/me`, Then 401이다 | R4 | e2e |
| AC-5 | Given `SETLISTER_E2E=1`이지만 `SETLISTER_DATABASE_URL` 또는 `SETLISTER_JWT_SECRET`이 없음, When CLI 실행, Then 0이 아닌 코드로 끝나고 DB 파일이 만들어지지 않는다 | R2 | unit |
| AC-6 | Given `src/setlister`, When 소스를 검사, Then API 모듈 중 `e2e_session`을 import하는 것이 없고 테스트용 비밀키 문자열이 소스에 없다 | R5 | unit |

## 계약
[contract.md](contract.md).

## 데이터 변경
없음 (e2e 전용 DB 파일 `data/e2e.db`는 `.gitignore` 대상).

## 범위 밖
- CI 비밀값 관리 — 테스트용 고정 비밀키는 e2e 전용이므로 커밋해도 된다.

## 미결 사항
없음.

## 검증 기록

- 날짜: 2026-10-10 / 커밋 범위: `4573227..HEAD` (구현 첫 커밋 fb7054a의 부모는 7d491a4, 이 문서 커밋은 제외)
- 백엔드: ruff·format·mypy 통과, unit 137 passed, integration 43 passed, 전체 `180 passed, 3 deselected`
  (라인+브랜치 TOTAL 841 stmts / 124 branches, 100%; `api/e2e_session.py` 32 stmts / 6 branches, 100%), e2e `3 passed`.
- 프론트엔드: lint·typecheck 통과, Vitest `25 passed (8 files)` — Statements 41/41, Branches 38/38, Functions 16/16,
  Lines 41/41 (100%), `pnpm build` 통과, Playwright `5 passed`.
- AC 대조

  | AC | 테스트 | 결과 |
  |---|---|---|
  | AC-1 | tests/test_e2e_session.py::test_cli_refuses_to_run_without_e2e_flag | 통과 |
  | AC-2 | tests/test_e2e_session.py::test_cli_seeds_one_user_and_prints_a_valid_token | 통과 |
  | AC-3 | frontend/e2e/auth.spec.ts "starts signed in as the e2e user" | 통과 |
  | AC-4 | frontend/e2e/auth.spec.ts "signed out › an empty storage state is signed out" | 통과 |
  | AC-5 | tests/test_e2e_session.py::test_cli_refuses_without_explicit_database_url_and_jwt_secret (2 케이스) | 통과 |
  | AC-6 | tests/test_architecture.py::test_api_does_not_import_the_e2e_session_cli_or_embed_the_test_secret | 통과 (위반을 심어 실패 확인) |

- 계약 대조: CLI 환경 변수·검사 순서·`seed_e2e_user`/`main`, Playwright 설정(`E2E_ENV`, `globalSetup`, `storageState`,
  `reuseExistingServer: false`), `.gitignore` 항목이 계약과 같다. `api/auth.py`·`api/main.py`·라우터는 변경 없음(`_jwt_secret()` 기본값 그대로),
  `src/`에서 `e2e_session`을 import하는 곳과 `e2e-only-secret` 문자열은 없다. 3.1 위반(`Any`·`type: ignore`·`any`) 없음.
- 화면: 새 화면 없음. 로그인 상태의 `/` 스크린샷으로 상단바에 `e2e@example.com`·로그아웃 버튼이 보임을 확인(커밋하지 않음).
  라이트/다크·375px는 이 스펙 범위가 아니라 확인하지 않았다.

