# 085 계약 — 이메일 가입·로그인

공통 규칙은 [docs/contracts/README.md](../../docs/contracts/README.md#공통-규칙). 색·모양은 075 계약·`ui.ts`, 아이콘은 077 계약 규칙.
**배치 규칙**: 로그인 화면은 기존 2단(`md:grid-cols-2`) 그대로(본문 `main`에 `break-keep` — 다른 화면과 같게, 한국어 낱말 중간 줄바꿈 방지; 2026-12-05 설계 대조 점검 보완), 375px에서 소개 → 폼 한 열. 기능 카드 3개는 `grid gap-3 sm:grid-cols-3`. 폼 칸은 `w-full`.
**보안 규칙**: 비밀번호·토큰 원문은 DB·로그에 남기지 않는다(개발용 보관함 파일 제외). 로그인 실패·비밀번호 찾기는 이메일 존재 여부를 드러내지 않는다. 새 의존성 없음.

## 데이터 (`src/setlister/db/models.py`)

```python
class AuthTokenPurpose(StrEnum):
    VERIFY = "verify"
    RESET = "reset"


class PasswordCredentialRecord(Base):
    """Email + password sign-in for a user (specs/085). One per user; the email is stored lower-cased."""

    __tablename__ = "password_credentials"

    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), primary_key=True)
    email: Mapped[str] = mapped_column(unique=True, index=True)
    password_hash: Mapped[str]
    verified_at: Mapped[datetime.datetime | None] = mapped_column(DateTime(timezone=True), default=None)
    created_at: Mapped[datetime.datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class AuthTokenRecord(Base):
    """A one-time email link (specs/085). Only the SHA-256 of the token is kept."""

    __tablename__ = "auth_tokens"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    purpose: Mapped[AuthTokenPurpose] = mapped_column(_str_enum(AuthTokenPurpose))
    token_hash: Mapped[str] = mapped_column(unique=True, index=True)
    expires_at: Mapped[datetime.datetime] = mapped_column(DateTime(timezone=True))
    used_at: Mapped[datetime.datetime | None] = mapped_column(DateTime(timezone=True), default=None)
```
- 이메일 가입자의 `users.google_sub` = `"email:" + 소문자 이메일`(`EMAIL_SUB_PREFIX = "email:"`, `api/email_auth.py`), `users.email` = 소문자 이메일.
- SQLite의 `DateTime(timezone=True)`는 시간대 없이 돌아올 수 있다 → 만료 비교는 `expires_at.replace(tzinfo=UTC)`처럼 UTC로 맞춘 뒤 한다(기존 `UtcDateTime` 이유와 같다).

## 비밀번호 (`src/setlister/api/passwords.py`, 새)

```python
SCRYPT_N, SCRYPT_R, SCRYPT_P, SALT_BYTES = 2**14, 8, 1, 16


def hash_password(password: str) -> str:
    """scrypt$N$r$p$<salt b64>$<hash b64> (specs/085)."""


def verify_password(password: str, stored: str) -> bool:
    """Constant-time check; a malformed `stored` is False, never an exception."""
```
`hashlib.scrypt(password.encode(), salt=…, n=…, r=…, p=…, dklen=32)`, base64 표준(`base64.b64encode`), 비교 `hmac.compare_digest`.

## 메일 (`src/setlister/api/mailer.py`, 새)

```python
def send_mail(to: str, subject: str, body: str) -> None:
    """SMTP when SETLISTER_SMTP_HOST is set; else a file in SETLISTER_MAIL_OUTBOX; else a log line (specs/085)."""
```
| 환경 변수 | 기본 | 뜻 |
|---|---|---|
| `SETLISTER_SMTP_HOST` | (없음) | 있으면 SMTP |
| `SETLISTER_SMTP_PORT` | `587` | |
| `SETLISTER_SMTP_STARTTLS` | `1` | `0`이면 끔 |
| `SETLISTER_SMTP_USER` / `SETLISTER_SMTP_PASSWORD` | (없음) | 둘 다 있으면 `login` |
| `SETLISTER_MAIL_FROM` | `no-reply@tracksync.local` | 보내는 주소 |
| `SETLISTER_MAIL_OUTBOX` | (없음) | SMTP가 없을 때 메일을 파일로 남길 폴더(개발·e2e) |
| `SETLISTER_OPERATOR_EMAIL` | (없음) | 문의 알림 받는 주소 |
- SMTP: `email.message.EmailMessage`(평문 UTF-8, From·To·Subject), `with smtplib.SMTP(host, port, timeout=10) as smtp:` → (STARTTLS면) `smtp.starttls()` → (계정이면) `smtp.login(user, password)` → `smtp.send_message(msg)`.
- 보관함: 폴더를 만들고 `<UTC yyyymmddHHMMSSffffff>-<to>.txt`에 `To: …\nSubject: …\n\n<body>`를 쓴다.
- 둘 다 없음: `logger.info("mail to %s: %s", to, subject)`(본문·토큰은 로그에 쓰지 않는다).

## 토큰 (`src/setlister/api/email_auth.py`, 새 — 이메일 가입 도메인 함수 모음)

```python
EMAIL_SUB_PREFIX = "email:"
VERIFY_TTL = datetime.timedelta(hours=24)
RESET_TTL = datetime.timedelta(hours=1)
EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def normalize_email(email: str) -> str: ...  # strip + lower
def password_problem(password: str) -> str | None:  # 8~128자, 영문 하나 이상, 숫자 하나 이상 → None, 아니면 사유
def issue_token(db: Session, user_id: int, purpose: AuthTokenPurpose) -> str:  # 원문 반환, DB엔 sha256 hex
def consume_token(db: Session, token: str, purpose: AuthTokenPurpose) -> int | None:  # 맞고 안 쓰고 안 만료면 used_at 기록 후 user_id
```
(`commit`은 부르는 쪽 라우터가 한다.)

## API (`src/setlister/api/routers/email_auth.py`, 새 — prefix `/auth`, `main.py`에 `include_router`)

| 메서드·경로 | 인증 | 요청 | 성공 | 오류 |
|---|---|---|---|---|
| `POST /auth/signup` | 없음 | `{email, password}` | 201 `{"status": "verification_sent"}` | 422(이메일 형식·`password_problem`), 409 `"email already registered"` |
| `GET /auth/verify?token=` | 없음 | | 307 → `{FRONTEND_URL}/login?verified=1` | 307 → `{FRONTEND_URL}/login?error=invalid_token` |
| `POST /auth/verify/resend` | 필요 | | 204 | 401 |
| `POST /auth/login` | 없음 | `{email, password, remember: bool = false}` | 200 `UserOut` + 세션 쿠키 | 401 `"invalid email or password"`, 422 |
| `POST /auth/password/forgot` | 없음 | `{email}` | 204 | 422(형식만) |
| `POST /auth/password/reset` | 없음 | `{token, password}` | 204 | 400 `"invalid or expired token"`, 422(`password_problem`) |

- `signup`: 정규화 이메일의 비밀번호 계정이 있으면 409. 같은 이메일의 사용자(Google)가 있으면 그 사용자, 없으면 `UserRecord(google_sub=EMAIL_SUB_PREFIX + email, email=email)`. `PasswordCredentialRecord` 생성 → `issue_token(VERIFY)` → commit → `send_mail(email, "TrackSync 이메일 인증", 본문)`.
  본문: `"아래 링크를 누르면 TrackSync 이메일 인증이 끝나요(24시간 동안 유효).\n\n{API_BASE}/auth/verify?token={token}\n"`. `API_BASE` = 요청의 `request.base_url`(끝 `/` 제거).
- `verify`: `consume_token(VERIFY)` → 그 사용자의 비밀번호 계정 `verified_at = now`(이미 있으면 그대로) → commit → 리다이렉트.
- `resend`: 비밀번호 계정이 있고 미인증일 때만 새 토큰·메일. 그 밖은 아무것도 안 하고 204.
- `login`: 계정을 정규화 이메일로 찾고 `verify_password`. 계정이 없으면 같은 시간이 들도록 더미 해시로 `verify_password`를 한 번 부르고 401. 더미 해시는 소스에 적지 않고 모듈을 불러올 때 `DUMMY_PASSWORD_HASH = hash_password(secrets.token_urlsafe(32))`로 만든다(2026-12-06 보완 — 고정 문자열이 비밀 스캐너에 고엔트로피 비밀로 잡혔다; 아무 비밀번호와도 맞지 않는 값이라 동작은 같다). 성공 → `set_session_cookie(response, user_id, remember)`.
- `forgot`: 비밀번호 계정이 있으면 `issue_token(RESET)` → commit → `send_mail(email, "TrackSync 비밀번호 재설정", "아래 링크에서 새 비밀번호를 정해 주세요(1시간 동안 유효).\n\n{FRONTEND_URL}/password/reset?token={token}\n")`. 항상 204.
- `reset`: `password_problem` → 422. `consume_token(RESET)` → None이면 400. 비밀번호 해시 갱신, 그 사용자의 남은 RESET 토큰 `used_at = now`, 비밀번호 계정 `verified_at`이 없으면 now(메일을 받았으므로) → commit → 204.

### 세션 쿠키 (`api/auth.py` 변경)
```python
REMEMBER_TTL = datetime.timedelta(days=30)


def issue_session_token(user_id: int, ttl: datetime.timedelta = SESSION_TTL) -> str: ...


def set_session_cookie(response: Response, user_id: int, remember: bool) -> None:
    """remember → 30-day cookie and token; else a browser-session cookie with the usual 7-day token (specs/085)."""
```
`httponly=True, secure=secure_cookies(), samesite="lax"`, remember면 `max_age=30일`, 아니면 `max_age` 없음. `secure_cookies`는 지금 `routers/auth.py`에 있다 → `api/auth.py`로 옮기고 라우터는 가져다 쓴다. Google 콜백도 `set_session_cookie(response, user.id, remember=True)`(지금 동작 = 7일 쿠키 → 30일로 늘어난다. 기존 테스트가 7일 `Max-Age`를 고정하면 그 기대를 30일로).

### `/auth/me`·제출 제한
- `UserOut`에 `email_verified: bool = Field(alias="emailVerified")`(`populate_by_name`). 값: 그 사용자의 비밀번호 계정이 없으면 true(Google), 있으면 `verified_at is not None` 또는 `google_sub`가 자리표시가 아님(Google로 합쳐진 계정).
- `api/email_auth.py`에 `user_out(db: Session, user: UserRecord) -> UserOut`(위 규칙으로 `emailVerified` 계산) — `/auth/me`와 `POST /auth/login`이 **둘 다** 이것으로 응답을 만든다(로그인도 `response_model=UserOut`이라 필수 필드가 빠지면 응답 검증 오류 — 2026-12-05 T8 STOPPED에서 발견).
- `api/auth.py`에 `require_verified_user(user = Depends(get_current_user), db = Depends(get_db)) -> UserRecord` — 미인증이면 403 `"email not verified"`. `POST /jobs/youtube`·`POST /jobs/video`의 `get_current_user`를 이것으로 바꾼다.

### Google 합치기 (`routers/auth.py` `google_callback`)
`sub`로 못 찾으면 → `PasswordCredentialRecord`를 `normalize_email(profile.email)`로 찾아 있으면 그 사용자의 `google_sub = profile.sub`, `verified_at`이 없으면 now → commit. 없으면 기존처럼 새 사용자.

### 문의 알림 (`routers/inquiries.py`)
저장·commit 뒤 `SETLISTER_OPERATOR_EMAIL`이 있으면 `send_mail(주소, f"[TrackSync 문의] {kind} · {name}", f"보낸 사람: {name} <{email}>\n종류: {kind}\n\n{message}\n")`. 예외는 `logger.warning` 후 무시(201 유지).

## 프런트

### `lib/auth.ts` 변경
`Me`에 `emailVerified: boolean`. 가드: `emailVerified`가 없으면 true로 채우고(기존 흉내 본문 호환), 있는데 boolean이 아니면 null.

### `lib/email-auth.ts` (새)
```ts
export type AuthResult = { kind: "ok" } | { kind: "invalid"; field: string } | { kind: "conflict" } | { kind: "unauthorized" } | { kind: "badToken" } | { kind: "failed" };
export function signup(email: string, password: string): Promise<AuthResult>      // 201 ok, 422 invalid, 409 conflict
export function login(email: string, password: string, remember: boolean): Promise<AuthResult>  // 200 ok, 401 unauthorized, 422 invalid
export function resendVerification(): Promise<boolean>                             // 204
export function forgotPassword(email: string): Promise<AuthResult>                 // 204 ok, 422 invalid
export function resetPassword(token: string, password: string): Promise<AuthResult> // 204 ok, 400 badToken, 422 invalid
```
모두 `credentials: "include"`, JSON. 그 밖·예외 → failed. `invalid.field` = 422 `detail[0].loc`의 마지막(없으면 "").

### 로그인 화면 (`app/login/page.tsx`) 변경
- 왼쪽 소개: 기존 띠·로고·`h1`("노래방송 다시보기 타임스탬프, 직접 받아 적지 마세요")·설명 그대로 + 기능 카드 3개 `ul grid gap-3 sm:grid-cols-3`:
  `li {CARD} p-4`: 아이콘(`ICON text-secondary`) + p text-sm font-semibold + p text-xs text-on-surface-variant
  | 아이콘 | 제목 | 설명 |
  |---|---|---|
  | `AudioWaveform` | 노래 구간 자동 감지 | 토크·BGM과 나눠 노래 구간만 찾아요 |
  | `Copy` | 댓글 형식 4종 | 유튜브 댓글에 바로 붙여넣어요 |
  | `Share2` | 공유 링크 | 로그인 없이 볼 수 있게 보내요 |
- 오른쪽 카드(`h2` "TrackSync 시작하기", 부모 `CARD` 그대로):
  - (`?verified=1`) `p role="status"` text-sm text-tertiary "이메일 인증을 마쳤어요. 로그인해 주세요"
  - (`?error=invalid_token`) 기존 오류 칸 모양으로 "인증 링크가 만료됐거나 올바르지 않아요. 로그인 뒤 인증 메일을 다시 보내 주세요"(LOGIN_ERRORS에 추가)
  - 031 Google 오류 안내(그대로)
  - 탭 `div role="tablist"`(077 제출 패널 탭과 같은 클래스): "로그인"·"회원가입", 아이콘 `LogIn`·`UserPlus`
  - Google 링크(그대로: 이름 "Google 계정으로 계속하기", `BUTTON_OUTLINE`, 같은 주소)
  - 구분 줄 `div flex items-center gap-3 text-xs text-on-surface-variant` + 양옆 `span h-px flex-1 bg-outline-variant` + "또는 이메일로"
  - 탭 패널: `EmailLoginForm` / `EmailSignupForm`
  - 기존 "Google 계정으로만 로그인할 수 있어요. 비밀번호는 저장하지 않아요." 문단은 **지운다**.

### `EmailLoginForm` (`components/email-login-form.tsx`, 새, client)
```
form aria-label="이메일로 로그인"  grid gap-4
├─ label "이메일" + input type="email" autoComplete="email" required (INPUT)
├─ label "비밀번호" + div relative: input type={보기 ? "text" : "password"} autoComplete="current-password" required (INPUT pr-10)
│     + button type="button" aria-label={보기 ? "비밀번호 숨기기" : "비밀번호 보기"} absolute right-2 top-1/2 -translate-y-1/2 {FOCUS} rounded  <Eye/EyeOff className={ICON}/>
├─ div flex items-center justify-between gap-2 text-sm
│     label inline-flex items-center gap-2: input type="checkbox"(accent-secondary, FOCUS) "로그인 상태 유지"
│     Link href="/password/forgot" className={LINK} "비밀번호를 잊으셨나요?"
├─ button type="submit" BUTTON_PRIMARY w-full disabled={보내는 중} "로그인"
└─ (오류) p role="alert" text-sm text-error: unauthorized "이메일 또는 비밀번호가 맞지 않아요" / invalid "입력값을 확인해 주세요" / failed "로그인하지 못했어요. 잠시 후 다시 시도해 주세요"
```
성공 → `router.replace("/")`.

### `EmailSignupForm` (`components/email-signup-form.tsx`, 새, client)
```
form aria-label="이메일로 회원가입"  grid gap-4
├─ label "이메일" + input type="email" autoComplete="email" required
├─ label "비밀번호" + input type="password" autoComplete="new-password" required + p text-xs text-on-surface-variant "8자 이상, 영문과 숫자를 함께 써 주세요"
├─ label inline-flex items-start gap-2 text-sm: checkbox required + span: Link "/terms" LINK "이용약관" "과 " Link "/privacy" LINK "개인정보처리방침" "에 동의해요"
├─ button type="submit" BUTTON_PRIMARY w-full disabled={!동의 || 보내는 중} "회원가입"
├─ (ok) p role="status" text-sm text-tertiary "인증 메일을 보냈어요. 메일의 링크를 누르면 분석을 시작할 수 있어요" — 칸 비움
└─ (오류) p role="alert": conflict "이미 가입된 이메일이에요. 로그인해 주세요" / invalid password "비밀번호는 8자 이상, 영문과 숫자를 함께 써 주세요" / invalid email "이메일 형식을 확인해 주세요" / failed "가입하지 못했어요. 잠시 후 다시 시도해 주세요"
```

### 비밀번호 화면 (셸 없음 — `app-shell.tsx`의 셸 없는 경로에 `pathname.startsWith("/password/")` 추가)
- `app/password/forgot/page.tsx`(client 본문은 `components/forgot-password-form.tsx`): `main mx-auto max-w-md p-4 md:p-8` > `CARD p-6`: Logo 링크(`/`), h1 "비밀번호 찾기", p "가입한 이메일을 적으면 재설정 링크를 보내요.", form(이메일, "재설정 메일 보내기") → ok·성공 아닌 결과 모두(invalid 제외) `role="status"` "가입된 이메일이라면 재설정 메일을 보냈어요", invalid → "이메일 형식을 확인해 주세요"; 아래 Link "/login" "로그인으로 돌아가기".
- `app/password/reset/page.tsx`(본문 `components/reset-password-form.tsx`, `useSearchParams`라 `Suspense`): h1 "새 비밀번호 정하기", 새 비밀번호·비밀번호 확인 → 다르면 "비밀번호가 서로 달라요"(요청 안 함), ok → "비밀번호를 바꿨어요" + Link "/login" "로그인하기", badToken → "링크가 만료됐거나 올바르지 않아요. 비밀번호 찾기를 다시 해 주세요", invalid → 비밀번호 규칙 안내, 토큰 없음 → badToken 안내를 바로.

### 인증 안내 띠 (`components/verify-banner.tsx`, 새, client) — `app-shell.tsx` 본문 칸의 맨 위
마운트 때 `fetchMe`. `me && me.emailVerified === false`일 때만:
```
div role="region" aria-label="이메일 인증"  flex flex-wrap items-center justify-between gap-2 border-b border-outline-variant bg-primary-container/25 px-4 py-2 text-sm text-on-surface md:px-8
├─ span inline-flex items-center gap-2  <MailWarning className={ICON}/> "이메일 인증을 마치면 분석을 시작할 수 있어요"
└─ button type="button" LINK "인증 메일 다시 보내기" → resendVerification → true면 "인증 메일을 다시 보냈어요"(role="status"), false면 "보내지 못했어요. 잠시 후 다시 시도해 주세요"
```

### 제출 패널 (`components/submit-panel.tsx`)
`failureFor`에 403 → `{ message: "이메일 인증을 마친 뒤 분석할 수 있어요", signIn: false }`.

### 약관 초안 (`app/terms/page.tsx`·`app/privacy/page.tsx`, 새, 서버 컴포넌트, 셸 안)
공통: `main mx-auto max-w-3xl p-4 md:p-8 break-keep` > 배지 `p rounded-full border border-warning px-3 py-1 text-xs font-semibold text-warning w-fit` "법률 검토 전 초안" + h1 + 갱신일 "2026년 12월 5일" + 절(`section` > h2 + p/ul).
- `/terms` h1 "이용약관(초안)": 절 "1. 서비스", "2. 계정", "3. 이용자의 책임", "4. 무료 제공과 유료 플랜", "5. 서비스 변경·중단", "6. 문의".
  - 1: TrackSync는 노래방송 다시보기·라이브의 노래 구간을 찾아 타임스탬프 목록을 만드는 도구입니다. 결과는 자동 분석이라 틀릴 수 있어 확인 후 사용해야 합니다.
  - 2: Google 계정 또는 이메일로 가입합니다. 이메일 가입은 인증을 마쳐야 분석을 시작할 수 있습니다. 계정 정보는 본인이 관리합니다.
  - 3: 본인 또는 권리자에게 허락받은 영상·방송만 분석합니다. 다른 사람의 권리를 침해하는 이용, 서비스에 과도한 부하를 주는 이용은 금지됩니다.
  - 4: 지금의 기능은 무료입니다. 유료 플랜(Creator Pro·Studio)은 출시할 때 가격·조건을 따로 안내하고 동의를 받습니다.
  - 5: 기능은 바뀌거나 중단될 수 있으며, 중요한 변경은 미리 알립니다.
  - 6: 요금제 페이지의 문의하기로 연락합니다.
- `/privacy` h1 "개인정보처리방침(초안)": 절 "1. 모으는 정보", "2. 쓰는 목적", "3. 보관과 삭제", "4. 제3자 제공", "5. 문의".
  - 1(ul): 이메일 주소 / 이메일 가입 시 비밀번호의 해시(원문은 저장하지 않음) / Google 로그인 시 Google 계정 식별자 / 분석한 영상의 제목·채널 이름·썸네일 주소·길이 / 트랙·감지 구간·1초 단위 음량 / 알림 기록 / 문의할 때 남긴 이름·이메일·내용
  - 2: 로그인, 분석 결과 제공, 인증·비밀번호 재설정 메일, 문의 답변에만 씁니다.
  - 3: 올린 영상·오디오는 분석이 끝나면 지웁니다. 계정 정보와 분석 결과는 계정이 있는 동안 보관합니다(계정 삭제 기능은 준비 중이며, 그 전에는 문의로 삭제를 요청할 수 있습니다).
  - 4: 법령에 따른 경우를 빼고 제3자에게 제공하지 않습니다. 메일 발송을 위해 운영자가 설정한 메일 서버를 거칩니다.
  - 5: 요금제 페이지의 문의하기로 연락합니다.

## 문서 갱신 (스펙 정의 커밋에서 Claude가)
PRD FR-30(이메일 가입·로그인·인증·재설정·합치기)·FR-31(약관·개인정보 초안), FR-21 문구 보완, ERD 두 테이블 + `google_sub` 자리표시, 계약 색인 6경로, DESIGN.md 로그인 행·셸 띠, `.env.example`·README 메일 환경 변수.

## 사용자 문구
위 표·트리의 문구를 그대로 복사한다.

## 내부 인터페이스
- `PasswordCredentialRecord`·`AuthTokenRecord`·`AuthTokenPurpose`, `api/passwords.py`, `api/mailer.py`, `api/email_auth.py`, `api/routers/email_auth.py`, `set_session_cookie`·`require_verified_user`·`REMEMBER_TTL`(`api/auth.py`), `UserOut.emailVerified`.
- `lib/email-auth.ts`, `Me.emailVerified`, `EmailLoginForm`·`EmailSignupForm`·`VerifyBanner`·`ForgotPasswordForm`·`ResetPasswordForm`, `app/password/*`, `app/terms`, `app/privacy`.
