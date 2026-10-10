---
id: "023"
title: JWT 비밀키 필수화
status: In Progress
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
spec-verify가 채운다.
