# 031 계약

공통 규칙은 [docs/contracts/README.md](../../docs/contracts/README.md#공통-규칙). 도메인은 [identity.md](../../docs/contracts/domains/identity.md).

## API

### `GET /auth/google/login`  (변경)
- 인증: 불필요. 브라우저가 이동하는 주소(fetch 아님).

| 조건 | 응답 |
|---|---|
| 자격 증명(`GOOGLE_CLIENT_ID`·`GOOGLE_CLIENT_SECRET`) 중 하나라도 비어 있음 | `리디렉션(307) Location: {SETLISTER_FRONTEND_URL}/login?error=not_configured` |
| Google 메타데이터 조회 실패(`httpx.HTTPError`) 또는 `OAuthError` | `리디렉션(307) Location: {SETLISTER_FRONTEND_URL}/login?error=failed` |
| 정상 | `리디렉션(307)` → Google 동의 화면 (기존) |

### `GET /auth/google/callback`  (변경)
- 인증: 불필요. Google이 붙이는 쿼리(`code`, `state`, 또는 `error`).

| 조건 | 응답 |
|---|---|
| `OAuthError`, `error == "access_denied"` | `리디렉션(307) → {FRONTEND_URL}/login?error=denied`, 세션 쿠키 없음 |
| 그 외 `OAuthError`(상태 불일치 `MismatchingStateError` 포함) | `리디렉션(307) → {FRONTEND_URL}/login?error=failed`, 세션 쿠키 없음 |
| 프로필 응답 이상 | `502 {"detail": "invalid profile response from Google"}` (기존, 바꾸지 않음) |
| 정상 | 사용자 생성·조회 후 `리디렉션(307) → FRONTEND_URL` + 세션 쿠키 (기존) |

- `error` 쿼리 값 집합: `not_configured` · `denied` · `failed`. `{FRONTEND_URL}`은 `SETLISTER_FRONTEND_URL`(기본 `http://localhost:3000`).
- 로그: 실패 시 `logging.getLogger("setlister.auth").warning("google login failed: %s", code)` — `code`는 위 세 값 중 하나(Google이 준 `error`는 `denied` 판정에만 쓴다. 비밀·토큰·이메일은 쓰지 않는다).

## 화면 — `/login` (`frontend/src/app/login/page.tsx`)

008의 화면에 안내 한 줄을 더한다. 레이아웃·문구는 그대로.

| `error` 쿼리 | 안내 (`role="alert"`, 로그인 카드의 제목과 Google 버튼 사이) |
|---|---|
| `not_configured` | "이 서버에는 Google 로그인이 아직 설정되지 않았어요. README의 '로컬 Google 로그인' 순서대로 설정해 주세요." |
| `denied` | "로그인을 취소했어요. 다시 시도하려면 아래 버튼을 눌러 주세요." |
| `failed` | "로그인하지 못했어요. 잠시 후 다시 시도해 주세요." |
| 그 외·없음 | 없음 |

- 안내는 색만이 아니라 글자로 말한다(접근성). 스타일은 `error` 토큰(텍스트 `text-error`, 배경 `bg-error-container`·글자 `text-on-error-container`).
- `useSearchParams()`는 `<Suspense>`로 감싼 안쪽 컴포넌트에서 쓴다(Next 정적 빌드 요구). 확인 중(`me === undefined`)·로그인 상태(`me`)의 동작은 008 그대로.
- 구현: `LoginPage`(서버 경계: `Suspense` 래퍼)와 `LoginContent`(client)로 나누고, 안내 문구 표는 같은 파일의 `LOGIN_ERRORS` 상수.

## 내부 인터페이스

```python
# src/setlister/api/auth.py
def google_configured() -> bool     # oauth.google.client_id and oauth.google.client_secret 둘 다 비어 있지 않음
# src/setlister/api/routers/auth.py
def login_error_redirect(code: Literal["not_configured", "denied", "failed"]) -> RedirectResponse   # {FRONTEND_URL}/login?error=<code> + 경고 로그
```
```ts
// frontend/src/app/login/page.tsx
const LOGIN_ERRORS: Map<string, string>   // 키: not_configured · denied · failed. 그 밖의 값은 안내 없음
```

## 환경 변수·e2e

- `.env`(로컬, 커밋 안 함): `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`, `SETLISTER_JWT_SECRET`(32바이트 이상), `SETLISTER_SESSION_SECRET`, `SETLISTER_FRONTEND_URL`. 백엔드는 `uvicorn … --env-file .env`로 띄운다(환경 변수는 import 시점에 읽는다).
- `frontend/e2e/e2e-env.ts`의 `E2E_ENV`에 `GOOGLE_CLIENT_ID: ""`, `GOOGLE_CLIENT_SECRET: ""`를 더한다(R7).

## README "로컬 Google 로그인" 절의 순서 (R5)

1. Google Cloud Console → 프로젝트 → "API 및 서비스" → "OAuth 동의 화면"(외부, 테스트 사용자에 본인 계정 추가).
2. "사용자 인증 정보" → "OAuth 클라이언트 ID 만들기" → 유형 "웹 애플리케이션".
3. 승인된 리디렉션 URI: `http://localhost:8000/auth/google/callback`. (승인된 JavaScript 원본: `http://localhost:3000`)
4. 발급된 클라이언트 ID·보안 비밀을 `.env`의 `GOOGLE_CLIENT_ID`·`GOOGLE_CLIENT_SECRET`에 넣는다. `.env`는 커밋하지 않는다.
5. 백엔드 `uv run uvicorn setlister.api.main:app --port 8000 --env-file .env`, 프런트 `pnpm --dir frontend dev`.
6. 브라우저는 반드시 `http://localhost:3000`(`127.0.0.1` 아님 — 리디렉션 URI·쿠키가 `localhost`에 묶인다)으로 연다.
7. 확인: "Google 계정으로 계속하기" → 동의 → `/`, 상단바에 이메일. 안 되면 `/login`의 안내 문구를 본다.
