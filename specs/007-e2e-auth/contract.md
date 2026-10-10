# 007 계약

## CLI — `python -m setlister.api.e2e_session`
- 위치: `src/setlister/api/e2e_session.py` (100% 커버리지 대상)
- 환경 변수

  | 변수 | 필수 | 설명 |
  |---|---|---|
  | `SETLISTER_E2E` | 예, 값 `1` | 아니면 stderr에 이유를 쓰고 종료 코드 1 |
  | `SETLISTER_DATABASE_URL` | 예 | e2e에선 `sqlite:///data/e2e.db`. 없으면 stderr + 종료 코드 1 (`data/setlister.db`로 폴백하지 않는다) |
  | `SETLISTER_JWT_SECRET` | 예 | 백엔드 서버와 같은 값. 없으면 stderr + 종료 코드 1 (기본 비밀키로 폴백하지 않는다) |
- 검사 순서: `SETLISTER_E2E` → 나머지 두 변수 → (통과해야만) DB 엔진 생성. 거부하면 DB 파일을 만들지도 열지도 않는다.
- 동작: `make_engine(SETLISTER_DATABASE_URL)`로 엔진을 만들고 `Base.metadata.create_all` →
  `google_sub = "e2e-user"`, `email = "e2e@example.com"` 사용자를 없으면 만들고
  → `issue_session_token(user.id)`를 stdout에 한 줄로 출력, 종료 코드 0.
- 내부 인터페이스 (`setlister.api.e2e_session`)
  - `E2E_GOOGLE_SUB = "e2e-user"`, `E2E_EMAIL = "e2e@example.com"`
  - `def seed_e2e_user(db: Session) -> UserRecord` — `google_sub`로 조회해 있으면 그대로, 없으면 만든다.
  - `def main() -> int` — 종료 코드를 돌려준다. `if __name__ == "__main__": raise SystemExit(main())`.
- 비우회 규칙(R5): `setlister.api.main`·`setlister.api.routers.*`는 이 모듈을 import하지 않는다. 라우트를 추가하지 않는다.
  테스트용 비밀키(`e2e-only-secret`)는 `src/`에 쓰지 않는다 — `_jwt_secret()`의 기본값은 바뀌지 않는다 (이후 [023](../023-jwt-secret-required/)이 기본값을 없앴다).

## Playwright 설정 (`frontend/playwright.config.ts`)
- `frontend/e2e/e2e-env.ts`가 `E2E_ENV = { SETLISTER_DATABASE_URL: "sqlite:///data/e2e.db",
  SETLISTER_JWT_SECRET: "e2e-only-secret-not-for-production-use" }`를 내보낸다 — 설정과 global setup이 같은 값을 쓰는 유일한 자리다.
- 백엔드 webServer에 `env: E2E_ENV`. `reuseExistingServer: false` — 개발 서버(개발 DB·기본 비밀키)가 8000을
  잡고 있으면 재사용하지 않고 실패한다 (e2e가 개발 DB를 건드리지 않게).
- `globalSetup: "./e2e/global-setup.ts"` — `{ ...process.env, ...E2E_ENV, SETLISTER_E2E: "1" }`로 CLI를 실행
  (`uv run python -m setlister.api.e2e_session`, cwd 레포 루트), stdout 한 줄을 토큰으로 받아
  storage state 파일 `e2e/.auth/user.json` 작성 (Playwright는 webServer를 먼저 띄운 뒤 global setup을 실행한다):
  ```json
  {"cookies": [{"name": "setlister_session", "value": "<token>", "domain": "localhost", "path": "/",
                "httpOnly": true, "secure": false, "sameSite": "Lax", "expires": -1}], "origins": []}
  ```
- `use.storageState: "e2e/.auth/user.json"`. 로그아웃 테스트는 `test.use({ storageState: { cookies: [], origins: [] } })`
  (`login.spec.ts`).
- `e2e/.auth/`(토큰이 들어 있다 — 커밋 금지)는 `frontend/.gitignore`, `data/e2e.db`는 루트 `.gitignore`.

쿠키는 포트를 구분하지 않으므로 `localhost` 쿠키 하나가 프론트(3000)·백엔드(8000) 양쪽에 쓰인다.
