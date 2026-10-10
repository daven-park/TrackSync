---
id: "023"
title: JWT 비밀키 필수화
status: Done
milestone: 횡단
domains: [IDN]
prd: [FR-01, NFR-02]
depends_on: []
---

# 023 JWT 비밀키 필수화

## 배경
`src/setlister/api/auth.py`의 `_jwt_secret()`은 `SETLISTER_JWT_SECRET`이 없으면 공개된 기본값
`"dev-insecure-secret-change-me"`로 세션 JWT를 서명한다. 배포 서버가 이 변수를 빠뜨리면 경고 없이 뜨고, 누구나
아무 사용자 id의 세션을 위조할 수 있다. 기본값은 29바이트라 테스트에서 PyJWT `InsecureKeyLengthWarning`도 낸다.
e2e 세션 CLI(`api/e2e_session.py`, 007)와 Playwright 설정(`frontend/e2e/e2e-env.ts`)은 이미 비밀키를 명시한다.

## 사용자 스토리
- 운영자로서 비밀키 설정을 빠뜨린 서버가 뜨지 않기를 바란다. 위조 가능한 세션으로 조용히 운영되지 않게.

## 요구사항
- R1. 세션 JWT 비밀키는 `SETLISTER_JWT_SECRET`에서만 읽는다. 코드에 기본값이 없다.
- R2. 비밀키가 없거나 UTF-8로 32바이트 미만이면 사용하는 순간 그 변수 이름을 담은 오류로 실패한다.
- R3. 서버는 시작(lifespan)할 때 R2 검사를 가장 먼저 해서, 통과하지 못하면 DB를 건드리기 전에 시작을 거부한다.
- R4. 백엔드 테스트는 `tests/conftest.py`가 넣는 테스트 전용 비밀키로 돌고, Playwright e2e는 기존 `E2E_ENV` 비밀키로 돈다.

## 수용 기준

| ID | 수용 기준 (Given / When / Then) | 요구사항 | 티어 |
|---|---|---|---|
| AC-1 | Given `SETLISTER_JWT_SECRET` 없음, When `jwt_secret()`, Then `RuntimeError`이고 메시지에 `SETLISTER_JWT_SECRET`이 있다 | R1, R2 | unit |
| AC-2 | Given 31바이트 비밀키, When `jwt_secret()`, Then `RuntimeError`이고 메시지에 변수 이름과 `32`가 있다 | R2 | unit |
| AC-3 | Given 정확히 32바이트 비밀키, When `jwt_secret()`, Then 그 값을 그대로 돌려준다 | R2 | unit |
| AC-4 | Given 비밀키 없음, When 앱 시작(`TestClient(app)` 진입), Then `RuntimeError`(변수 이름 포함)로 시작이 실패하고 `create_all`·`recover_on_startup`이 불리지 않는다 | R3 | integration |
| AC-5 | Given 비밀키가 빠진 환경, When 실제 프로세스로 `uvicorn setlister.api.main:app`, Then 0이 아닌 코드로 끝나고 출력에 `SETLISTER_JWT_SECRET`이 있다 | R3 | e2e |
| AC-6 | Given `E2E_ENV`의 테스트 비밀키, When Playwright e2e, Then 백엔드가 뜨고 로그인 상태 테스트(007 AC-3)가 통과한다 | R4 | e2e |

## 계약
[contract.md](contract.md). 도메인 계약: [identity.md](../../docs/contracts/domains/identity.md).

## 데이터 변경
없음.

## 범위 밖
- `SETLISTER_SESSION_SECRET`(OAuth 핸드셰이크용 `SessionMiddleware`)의 같은 기본값 — 별도 스펙으로.
- 비밀키 교체(rotation)·여러 키 동시 검증.

## 미결 사항
없음.

## 검증 기록

- 날짜: 2026-10-10 / 커밋 범위: `2ea19ea..HEAD` (구현 첫 커밋 a98814b의 부모, 이 문서 커밋은 제외)
- 백엔드: ruff·format·mypy 통과, unit `140 passed`, integration `44 passed`, 전체 `184 passed, 4 deselected`
  (라인+브랜치 TOTAL 850 stmts / 128 branches, 100%; `api/auth.py` 50 stmts / 8 branches, `api/main.py` 28 stmts, 100%).
  `-W error::jwt.warnings.InsecureKeyLengthWarning`로 돌려도 같은 결과 — 짧은 키 경고가 더는 나지 않는다. e2e `4 passed`.
  e2e 전 `data/setlister.db`의 `sources`는 비어 있음(미완료 작업 없음).
- 프론트엔드(변경 없음, AC-6 확인용): lint·typecheck 통과, Vitest `25 passed (8 files)` — Statements 41/41, Branches 38/38,
  Functions 16/16, Lines 41/41 (100%), `pnpm build` 통과, Playwright `5 passed`.
- AC 대조

  | AC | 테스트 | 결과 |
  |---|---|---|
  | AC-1 | tests/test_jwt_secret.py::test_jwt_secret_requires_the_env_var | 통과 |
  | AC-2 | tests/test_jwt_secret.py::test_jwt_secret_rejects_a_31_byte_secret | 통과 |
  | AC-3 | tests/test_jwt_secret.py::test_jwt_secret_accepts_exactly_32_bytes | 통과 |
  | AC-4 | tests/test_auth.py::test_app_refuses_to_start_without_a_jwt_secret | 통과 |
  | AC-5 | tests/test_e2e_server.py::test_server_refuses_to_start_without_a_jwt_secret | 통과 (lifespan 검사를 빼면 서버가 떠서 30초 타임아웃으로 실패함을 확인) |
  | AC-6 | frontend/e2e/auth.spec.ts "starts signed in as the e2e user" | 통과 |

- 계약 대조: `JWT_SECRET_ENV`·`MIN_JWT_SECRET_BYTES`·`jwt_secret()`(캐시·기본값 없음, 두 오류 메시지), `_jwt_secret` 삭제,
  lifespan 순서 `jwt_secret()` → `create_all` → `recover_on_startup`, `tests/conftest.py` autouse 테스트 비밀키(41바이트)가 계약과 같다.
  3.1 위반(`Any`·`type: ignore`·새 추상화) 없음. `src/`에 남은 공개 기본값은 범위 밖으로 둔 `SETLISTER_SESSION_SECRET` 하나.
- 화면: UI 변경 없음 — 브라우저 확인 대상 아님.
