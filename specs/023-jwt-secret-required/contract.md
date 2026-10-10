# 023 계약

## 내부 인터페이스 — `setlister.api.auth`
- `JWT_SECRET_ENV = "SETLISTER_JWT_SECRET"`, `MIN_JWT_SECRET_BYTES = 32`
- `def jwt_secret() -> str` — 부를 때마다 환경 변수를 읽는다 (캐시 없음). 기본값 없음.

  | 조건 | 결과 |
  |---|---|
  | 변수 없음 또는 빈 문자열 | `RuntimeError("SETLISTER_JWT_SECRET must be set ...")` |
  | `len(value.encode())` < 32 | `RuntimeError("SETLISTER_JWT_SECRET must be at least 32 bytes ...")` |
  | 그 밖 | 값을 그대로 반환 |
- `issue_session_token`·`decode_session_token`은 `jwt_secret()`으로 서명·검증한다 (`_jwt_secret` 삭제).

## 서버 시작 — `setlister.api.main.lifespan`
- 순서: `jwt_secret()` → `Base.metadata.create_all(engine)` → `recover_on_startup()`.
  첫 단계가 실패하면 예외가 그대로 올라가 uvicorn이 시작을 거부한다 (0이 아닌 종료 코드).

## 테스트 환경
- `tests/conftest.py`의 autouse 픽스처가 모든 테스트에 `SETLISTER_JWT_SECRET`을 테스트 전용 값(32바이트 이상)으로
  `monkeypatch.setenv`한다. 실제 프로세스를 띄우는 e2e 테스트는 이 환경을 상속한다. 없음을 검증하는 테스트는 `delenv`한다.
- Playwright: `frontend/e2e/e2e-env.ts`의 `SETLISTER_JWT_SECRET`(38바이트) 그대로.

## 로컬 개발
- `.env`에 `SETLISTER_JWT_SECRET`을 32바이트 이상으로 넣는다 (예: `openssl rand -hex 32`).
  `uvicorn ... --env-file .env`가 읽는다.
