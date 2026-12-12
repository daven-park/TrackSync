# 도메인 계약 — IDN 인증·사용자

**책임**: 누가 요청했는지 식별하고, 리소스가 그 사람 것인지 판단하는 규칙을 다른 도메인에 제공한다.
**상태**: 구현됨 (`src/setlister/api/auth.py`, `api/routers/auth.py`). 031에서 설정 누락·OAuth 실패를 로그인 화면 안내(`/login?error=`)로 처리하고 로컬 설정 절차를 README에 적었다.

## 용어

| 용어 | 뜻 |
|---|---|
| 사용자(User) | Google 계정 하나 = 사용자 하나 |
| 세션 | 로그인 후 발급되는 쿠키 `setlister_session` (JWT) |
| 소유자 | 리소스(작업 등)를 만든 사용자 |

## 엔티티

### User
| 필드 | 규칙 |
|---|---|
| id | 정수, 내부 식별자 |
| googleSub | Google OIDC `sub`. **계정 식별의 유일한 기준** (이메일은 바뀔 수 있음) |
| email | 표시용 |

불변식
- `googleSub`는 유일하다. 같은 `googleSub`로 다시 로그인하면 새 사용자를 만들지 않는다.
- 이메일·비밀번호 계정은 존재하지 않는다 (비밀번호를 저장하지 않는다).

## 세션 규칙

| 항목 | 값 |
|---|---|
| 형식 | JWT HS256, 페이로드 `{ "sub": "<userId>", "exp": <만료> }` |
| 비밀키 | `SETLISTER_JWT_SECRET` 필수, UTF-8 32바이트 이상. 없거나 짧으면 서버가 시작하지 않는다 (기본값 없음, [023](../../../specs/023-jwt-secret-required/)) |
| 쿠키 | 이름 `setlister_session`, httpOnly, SameSite=Lax, max-age 7일. HTTPS 배포에서 `SETLISTER_SECURE_COOKIES=1`로 설정하면 OAuth 상태 및 세션 쿠키에 `Secure`를 붙이고 별도 OAuth 상태 서명 키 `SETLISTER_SESSION_SECRET`(32바이트 이상)를 요구한다 ([072](../../../specs/072-private-linux-demo/)) |
| 쿠키 없음 | 401 `{"detail": "not authenticated"}` |
| 만료·위조 | 401 `{"detail": "invalid or expired session"}` |
| 토큰의 사용자가 없음 | 401 `{"detail": "user not found"}` |

## 포트 (다른 도메인이 쓰는 내부 인터페이스)

```python
def get_current_user(request: Request, db: Session = Depends(get_db)) -> UserRecord
    # 세션 쿠키 → 사용자. 실패 시 HTTPException(401)
def issue_session_token(user_id: int) -> str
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
| GET | `/auth/google/callback` | Google이 붙이는 쿼리 | 302 → `SETLISTER_FRONTEND_URL`, 세션 쿠키 설정. 프로필 이상 시 502. OAuth 실패는 쿠키 없이 리디렉션 → `/login?error=denied`(동의 취소) 또는 `error=failed` (031) |
| GET | `/auth/me` | 쿠키 | 200 `{"id": 1, "email": "a@example.com"}` / 401 |
| POST | `/auth/logout` | — | 200 `{"status": "logged_out"}`, 쿠키 삭제 |

## 범위 밖

이메일 로그인, 회원가입 폼, 프로필 이미지·닉네임(Post-MVP), 이용약관 동의(공개 출시 전 필요), 요금제.
