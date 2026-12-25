# 도메인 계약 — IDN 인증·사용자

**책임**: 누가 요청했는지 식별하고, 리소스가 그 사람 것인지 판단하는 규칙을 다른 도메인에 제공한다.
**상태**: 구현됨 ([Google 로그인](../../../src/setlister/api/routers/auth.py), [이메일 인증](../../../src/setlister/api/routers/email_auth.py), [세션](../../../src/setlister/api/auth.py)). 031에서 설정 누락·OAuth 실패를 로그인 화면 안내(`/login?error=`)로 처리하고 로컬 설정 절차를 README에 적었다.

## 용어

| 용어 | 뜻 |
|---|---|
| 사용자(User) | 내부 사용자 ID로 식별하며 Google 로그인과 이메일 로그인을 같은 사용자에 연결할 수 있다 |
| 세션 | 로그인 후 발급되는 쿠키 `setlister_session` (JWT) |
| 소유자 | 리소스(작업 등)를 만든 사용자 |

## 엔티티

### User
| 필드 | 규칙 |
|---|---|
| id | 정수, 내부 식별자 |
| googleSub | Google OIDC `sub` 또는 이메일 가입 시 부여한 `email:<정규화한 이메일>` |
| email | 사용자 이메일. 비밀번호 로그인에는 `password_credentials.email`을 쓴다 |

불변식
- `googleSub`는 유일하다. 같은 `googleSub`로 다시 로그인하면 새 사용자를 만들지 않는다.
- 이메일 가입 시 같은 이메일의 사용자가 있으면 그 사용자에 자격 증명을 연결한다. 비밀번호는 해시로 저장하며 이메일별 자격 증명은 하나만 허용한다.
- 처음 보는 Google `sub`의 이메일이 기존 자격 증명과 일치하면 그 사용자에 Google `sub`를 연결하고 미인증 이메일을 인증 처리한다. [데이터 모델](../../erd.md)과 [085 계약](../../../specs/085-email-auth/contract.md)을 따른다.

## 세션 규칙

| 항목 | 값 |
|---|---|
| 형식 | JWT HS256, 페이로드 `{ "sub": "<userId>", "exp": <만료> }` |
| 비밀키 | `SETLISTER_JWT_SECRET` 필수, UTF-8 32바이트 이상. 없거나 짧으면 서버가 시작하지 않는다 (기본값 없음, [023](../../../specs/023-jwt-secret-required/)) |
| 쿠키 | 이름 `setlister_session`, httpOnly, SameSite=Lax, 기본 이메일 로그인은 브라우저 세션 쿠키와 7일 JWT를 쓴다. `remember=true` 또는 Google 로그인은 쿠키와 JWT가 모두 30일이다. HTTPS 배포에서 `SETLISTER_SECURE_COOKIES=1`로 설정하면 OAuth 상태 및 세션 쿠키에 `Secure`를 붙이고 별도 OAuth 상태 서명 키 `SETLISTER_SESSION_SECRET`(32바이트 이상)를 요구한다 ([072](../../../specs/072-private-linux-demo/)) |
| 쿠키 없음 | 401 `{"detail": "not authenticated"}` |
| 만료, 위조, 필수 필드 누락 또는 형식 오류 | 401 `{"detail": "invalid or expired session"}` |
| 토큰의 사용자가 없음 | 401 `{"detail": "user not found"}` |

## 포트 (다른 도메인이 쓰는 내부 인터페이스)

```python
def get_current_user(request: Request, db: Session = Depends(get_db)) -> UserRecord
    # 세션 쿠키 → 사용자. 실패 시 HTTPException(401)
def issue_session_token(user_id: int, ttl: datetime.timedelta = SESSION_TTL) -> str
def jwt_secret() -> str  # SETLISTER_JWT_SECRET 검증 후 반환. 없거나 32바이트 미만이면 RuntimeError
def parse_google_profile(userinfo: object) -> GoogleProfile  # 실패 시 HTTPException(502)
def google_configured() -> bool  # GOOGLE_CLIENT_ID·GOOGLE_CLIENT_SECRET 둘 다 비어 있지 않음 (031)
```

## 소유권 규칙 (모든 도메인이 지킴)

- 사용자 소유 리소스(작업, 트랙, 정정 기록)를 조회·수정·삭제할 때, **없거나 남의 것이면 둘 다 404**를
  돌려준다. 403으로 구분하지 않는다 — 존재 여부를 흘리지 않기 위해.
- 인증이 필요한 엔드포인트는 `Depends(get_current_user)`를 먼저 걸어, 소유권 판단 전에 401이 나온다.
- 작업(`SourceRecord`) 소유권 확인은 `api/ownership.py`의 의존성(`owned_job`·`owned_video`) 하나로 구현한다 (2026-10-11 025). 라우트가 `source.user_id != user.id`를
  직접 비교하지 않는다 — `tests/test_architecture.py`가 막는다. 404 본문은 라우트 그룹마다 그대로다: 작업·트랙 `no job with that id`, 타임라인 `no video with that id`.

## 외부 계약

| Method | Path | 요청 | 응답 |
|---|---|---|---|
| GET | `/auth/google/login` | — | 302 → Google 동의 화면. 자격 증명이 비어 있으면 리디렉션 → `{FRONTEND_URL}/login?error=not_configured`, 조회 실패면 `error=failed` (031) |
| GET | `/auth/google/callback` | Google이 붙이는 쿼리 | 307 → `SETLISTER_FRONTEND_URL`, 세션 쿠키 설정. 프로필 이상 시 502. OAuth 실패는 쿠키 없이 리디렉션 → `/login?error=denied`(동의 취소) 또는 `error=failed` (031) |
| GET | `/auth/me` | 쿠키 | 200 `{"id": 1, "email": "a@example.com", "emailVerified": true}` / 401 |
| POST | `/auth/logout` | — | 200 `{"status": "logged_out"}`, 쿠키 삭제 |
| POST | `/auth/signup` | email, password | 201 `{"status":"verification_sent"}`, 이미 가입한 이메일은 409 |
| GET | `/auth/verify` | 쿼리 token | 307 로그인 화면으로 이동, 성공 시 `verified=1`, 실패 시 `error=invalid_token` |
| POST | `/auth/verify/resend` | 세션 쿠키 | 204 |
| POST | `/auth/login` | email, password, 선택 항목 remember | 200 사용자 정보와 세션 쿠키, 실패 시 401 |
| POST | `/auth/password/forgot` | email | 204 |
| POST | `/auth/password/reset` | token, password | 204, 토큰 오류 시 400 |

[요청 제한](../../../src/setlister/api/auth_limits.py)은 API 프로세스별로 클라이언트 주소와 경로를 묶어 60초 단위로 집계한다. 위 이메일 POST 중 로그인과 비밀번호 재설정은 각각 10회, 나머지는 각각 5회까지 허용한다. 제한 시 429와 `Retry-After`를 반환한다.

미인증 사용자는 로그인할 수 있지만 YouTube 제출, 파일 업로드, 녹화 시작 시 403 `email not verified`를 받는다.
