# 007 계약

## CLI — `python -m setlister.api.e2e_session`
- 위치: `src/setlister/api/e2e_session.py` (100% 커버리지 대상)
- 환경 변수

  | 변수 | 필수 | 설명 |
  |---|---|---|
  | `SETLISTER_E2E` | 예, 값 `1` | 아니면 stderr에 이유를 쓰고 종료 코드 1 |
  | `SETLISTER_DATABASE_URL` | 예 | e2e에선 `sqlite:///data/e2e.db` |
  | `SETLISTER_JWT_SECRET` | 예 | 백엔드 서버와 같은 값 |
- 동작: `Base.metadata.create_all` → `google_sub = "e2e-user"`, `email = "e2e@example.com"` 사용자를 없으면 만들고
  → `issue_session_token(user.id)`를 stdout에 한 줄로 출력, 종료 코드 0.

## Playwright 설정 (`frontend/playwright.config.ts`)
- 백엔드 webServer 명령에 env: `SETLISTER_DATABASE_URL=sqlite:///data/e2e.db`, `SETLISTER_JWT_SECRET=e2e-only-secret`.
- `globalSetup: "./e2e/global-setup.ts"` — 같은 env로 CLI를 실행(`uv run python -m setlister.api.e2e_session`,
  cwd 레포 루트), 토큰으로 storage state 파일 `e2e/.auth/user.json` 작성:
  ```json
  {"cookies": [{"name": "setlister_session", "value": "<token>", "domain": "localhost", "path": "/",
                "httpOnly": true, "secure": false, "sameSite": "Lax", "expires": -1}], "origins": []}
  ```
- `use.storageState: "e2e/.auth/user.json"`. 로그아웃 테스트는 `test.use({ storageState: { cookies: [], origins: [] } })`.
- `e2e/.auth/`, `data/e2e.db`는 `.gitignore`.

쿠키는 포트를 구분하지 않으므로 `localhost` 쿠키 하나가 프론트(3000)·백엔드(8000) 양쪽에 쓰인다.
