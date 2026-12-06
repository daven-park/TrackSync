---
id: "085"
title: 이메일 가입·로그인 (시안 _3) + 인증·재설정 메일 + 약관 초안
status: Done
milestone: Post-MVP
domains: [IDN, UI]
prd: [FR-30, FR-31, FR-21, FR-29, NFR-08]
depends_on: ["084"]
---

# 085 이메일 가입·로그인

## 배경
시안 `~/Downloads/tracksync_UI/_3`은 로그인·회원가입 화면이다(왼쪽 소개, 오른쪽 로그인/회원가입 탭, Google 계속하기, 이메일·비밀번호, 로그인 상태 유지, 비밀번호 찾기, 약관 동의).
지금은 Google 로그인만 있다(`api/routers/auth.py`, `app/login/page.tsx` — "Google 계정으로만 로그인할 수 있어요. 비밀번호는 저장하지 않아요").
결정: [UI-ROADMAP-2026-12](../UI-ROADMAP-2026-12.md) 085 — 이메일 가입·로그인, **가입 인증 메일 필수(인증 전엔 분석 제출 불가)**, **비밀번호 재설정 메일**, **SMTP 범용**, **같은 이메일은 한 계정**, **약관·개인정보 초안 페이지**.
Claude 기본값(로드맵): 비밀번호 8자 이상·영문+숫자, "로그인 상태 유지" = 30일, 시안의 "10초 만에"·"99.8%"·"2,500+"·후기·"무료 3회"는 뺀다.

코드에서 확인한 사실:
- `users`는 `google_sub`(NOT NULL·UNIQUE)·`email`뿐이다. 기존 테이블에 열을 더하거나 제약을 바꾸면 기존 로컬 DB에 반영되지 않는다(`create_all`은 새 테이블만 만든다) → **`users`는 바꾸지 않고** 새 테이블 두 개를 둔다.
  이메일로만 가입한 사용자의 `google_sub`에는 자리표시 `"email:" + 소문자 이메일`을 넣는다(UNIQUE·NOT NULL 유지). 나중에 같은 이메일로 Google 로그인하면 진짜 `sub`로 바꾼다(합치기).
- 세션은 JWT 쿠키(`api/auth.py` `issue_session_token`, 7일). "로그인 상태 유지"는 쿠키 수명과 JWT 만료를 30일로, 안 고르면 브라우저 세션 쿠키(JWT는 7일).
- 새 의존성 없이: 비밀번호 해시는 `hashlib.scrypt`, 메일은 `smtplib`, 토큰은 `secrets`·`hashlib.sha256`.
- 기존 테스트가 로그인 화면의 "has no email or password inputs"·"비밀번호는 저장하지 않아요"를 고정한다 → 이 스펙에서 바꾼다(제품이 바뀌므로).
- 084 문의의 운영자 메일 알림을 이 스펙의 메일 모듈로 붙인다(로드맵).

## 사용자 스토리
- Google 계정이 없는(또는 쓰기 싫은) 스트리머로서 이메일로 가입하고 싶다.
- 비밀번호를 잊어도 메일로 다시 정하고 싶다.
- Google로 쓰던 사람으로서 같은 이메일로 비밀번호도 쓰고 싶다(한 계정).

## 요구사항
- R1. **비밀번호 해시.** `hash_password`는 scrypt(N=2^14, r=8, p=1, 16바이트 소금)로 `scrypt$16384$8$1$<소금 b64>$<해시 b64>`를 만들고, `verify_password`는 상수 시간으로 비교한다. (FR-30)
- R2. **메일.** `send_mail(to, subject, body)`: `SETLISTER_SMTP_HOST`가 있으면 SMTP(포트 기본 587, STARTTLS 기본 켬, 사용자·비밀번호가 있으면 로그인)로 보내고, 없으면 `SETLISTER_MAIL_OUTBOX` 폴더에 파일로 남기며(설정됐을 때), 둘 다 없으면 받는 사람·제목만 로그로 남긴다. 보내는 주소 `SETLISTER_MAIL_FROM`(기본 `no-reply@tracksync.local`). (FR-30)
- R3. **토큰.** 인증(24시간)·재설정(1시간) 토큰은 `secrets.token_urlsafe(32)`, DB에는 SHA-256 해시만, 한 번 쓰면 끝, 만료되면 무효. (FR-30)
- R4. **가입.** `POST /auth/signup {email, password}` → 201. 이메일·비밀번호 검사(422). 같은 이메일의 비밀번호 계정이 있으면 409 `"email already registered"`. Google로만 쓰던 같은 이메일 사용자가 있으면 그 계정에 비밀번호를 붙인다. 인증 메일을 보낸다. (FR-30)
- R5. **인증.** `GET /auth/verify?token=` → 유효하면 인증 처리 후 `{FRONTEND_URL}/login?verified=1`, 아니면 `/login?error=invalid_token`. `POST /auth/verify/resend`(로그인 필요) → 아직 미인증이면 새 메일, 204. (FR-30)
- R6. **로그인.** `POST /auth/login {email, password, remember}` → 200 세션 쿠키(remember면 30일, 아니면 세션 쿠키), 틀리면 401 `"invalid email or password"`(이메일 존재 여부와 무관하게 같은 답). (FR-30)
- R7. **비밀번호 재설정.** `POST /auth/password/forgot {email}` → 항상 204(가입된 비밀번호 계정이면 재설정 메일). `POST /auth/password/reset {token, password}` → 204, 토큰이 틀리거나 만료면 400 `"invalid or expired token"`. 재설정하면 그 사용자의 남은 재설정 토큰을 모두 쓴 것으로 한다. (FR-30)
- R8. **인증 상태와 제출 제한.** `/auth/me`가 `emailVerified`(Google 사용자·인증된 비밀번호 계정 true)를 준다. 미인증 사용자가 `POST /jobs/youtube`·`/jobs/video`를 부르면 403 `"email not verified"`. (FR-30)
- R9. **Google 합치기.** Google 콜백에서 `sub`로 사용자가 없으면 같은 소문자 이메일의 비밀번호 계정 사용자를 찾아 `google_sub`를 진짜 `sub`로 바꾸고 그 비밀번호 계정을 인증 처리한다(Google이 이메일을 확인했다). 없으면 기존처럼 새로 만든다. (FR-30)
- R10. **문의 알림.** `POST /inquiries` 저장 뒤 `SETLISTER_OPERATOR_EMAIL`이 있으면 그 주소로 문의 내용을 보낸다(실패해도 201). (FR-29)
- R11. **로그인 화면.** 왼쪽 소개(기존 제목 + 실제 기능 카드 3개), 오른쪽 탭("로그인"·"회원가입"), "Google 계정으로 계속하기", "또는 이메일로", 각 폼. 로그인: 이메일·비밀번호(보기 토글)·"로그인 상태 유지"·"비밀번호를 잊으셨나요?". 회원가입: 이메일·비밀번호(규칙 안내)·약관 동의(이용약관·개인정보처리방침 링크). `?verified=1`·`?error=invalid_token` 안내, 031의 Google 오류 안내는 그대로. (FR-30, FR-21)
- R12. **비밀번호 찾기·재설정 화면.** `/password/forgot`(이메일 → 항상 같은 안내), `/password/reset?token=`(새 비밀번호 두 번). 셸 없이. (FR-30)
- R13. **인증 안내 띠.** 로그인했지만 미인증이면 셸 본문 위에 "이메일 인증을 마치면 분석을 시작할 수 있어요"와 "인증 메일 다시 보내기". 제출 패널은 403에 "이메일 인증을 마친 뒤 분석할 수 있어요". (FR-30)
- R14. **약관 초안.** `/terms`·`/privacy`가 "법률 검토 전 초안" 표시와 실제 수집 항목·보관·책임을 적은 내용을 보인다. (FR-31)
- R15. **회귀.** Google 로그인·기존 세션·e2e 세션 CLI·기존 화면 이름은 그대로다. (NFR-08)

## 수용 기준

| ID | 수용 기준 (Given / When / Then) | 요구사항 | 티어 |
|---|---|---|---|
| AC-1 | Given `hash_password("abc12345")`, Then 형식이 `scrypt$16384$8$1$…$…`이고 매번 소금이 달라 결과가 다르며, `verify_password`는 맞는 비밀번호만 참, 형식이 깨진 해시는 거짓 | R1 | unit |
| AC-2 | Given SMTP 설정, When `send_mail`, Then `smtplib.SMTP(host, 587)`에 `starttls`·`login`·`send_message`가 불리고; 설정이 없고 보관함이 있으면 그 폴더에 받는 사람·제목·본문이 든 파일 하나; 둘 다 없으면 파일 없이 로그 | R2 | unit |
| AC-3 | Given `issue_token(user, "verify")`, Then DB에 원문이 아닌 SHA-256 해시가 있고 `consume_token(원문, "verify")`는 그 사용자, 두 번째는 None; 다른 목적·만료·모르는 토큰은 None | R3 | integration |
| AC-4 | Given 새 이메일, When `POST /auth/signup`, Then 201, 사용자(`google_sub` = `email:<소문자>`)·미인증 비밀번호 계정·인증 토큰 생성, `send_mail` 한 번(본문에 `/auth/verify?token=`); 같은 이메일 다시 → 409; 비밀번호 `abcdefgh`·`1234567`·이메일 `x` → 422 | R4 | integration |
| AC-5 | Given Google 사용자 `a@x.com`, When 그 이메일로 가입, Then 새 사용자를 만들지 않고 그 사용자에 비밀번호 계정이 붙는다 | R4, R9 | integration |
| AC-6 | Given 인증 토큰, When `GET /auth/verify?token=…`, Then 307 → `/login?verified=1`이고 계정이 인증됨; 다시 같은 토큰 → `/login?error=invalid_token`; `POST /auth/verify/resend`(미인증) → 204·메일 한 번, 인증된 사용자 → 204·메일 없음, 비로그인 401 | R5 | integration |
| AC-7 | Given 비밀번호 계정, When 맞는 `POST /auth/login`(`remember: true`), Then 200·세션 쿠키 `Max-Age` 30일·HttpOnly·SameSite=Lax; `remember: false`면 `Max-Age` 없음; 틀린 비밀번호와 모르는 이메일 둘 다 401 같은 본문 | R6 | integration |
| AC-8 | Given 비밀번호 계정, When `forgot` → 메일의 토큰으로 `reset`(새 비밀번호), Then 204, 새 비밀번호로 로그인 성공·옛 비밀번호 401, 같은 토큰 재사용 400; 모르는 이메일 `forgot`도 204·메일 없음 | R7 | integration |
| AC-9 | Given 미인증 비밀번호 사용자, Then `/auth/me`가 `emailVerified: false`, `POST /jobs/youtube`·`/jobs/video`가 403 `"email not verified"`; Google 사용자는 `emailVerified: true`이고 제출이 기존대로 된다 | R8 | integration |
| AC-10 | Given 비밀번호로만 가입한 `b@x.com`, When 같은 이메일의 Google 콜백(sub `g-1`), Then 같은 사용자의 `google_sub`가 `g-1`이 되고 계정이 인증되며 새 사용자가 생기지 않는다 | R9 | integration |
| AC-11 | Given `SETLISTER_OPERATOR_EMAIL` 설정, When `POST /inquiries`, Then 201이고 그 주소로 `send_mail` 한 번; `send_mail`이 예외여도 201 | R10 | integration |
| AC-12 | Given `fetchMe` 본문에 `emailVerified`가 없으면 true로 채우고 boolean이 아니면 null; `email-auth` 함수들이 계약의 상태 코드를 결과 종류로 바꾼다 | R8, R11 | unit |
| AC-13 | Given 로그인 화면(비로그인), Then 기존 제목·Google 링크·031 오류 안내가 그대로이고, 탭 "로그인"·"회원가입", 실제 기능 카드 3개, `?verified=1` → 인증 완료 안내, `?error=invalid_token` → 링크 만료 안내 | R11 | unit |
| AC-14 | Given 로그인 폼, When 이메일·비밀번호·"로그인 상태 유지"로 보내면, Then `login`이 그 값으로 불리고 성공 시 `/`로 가며, 401이면 "이메일 또는 비밀번호가 맞지 않아요"; 비밀번호 보기 토글이 입력 종류를 바꾼다 | R11 | unit |
| AC-15 | Given 회원가입 폼, Then 약관 동의 전엔 "회원가입" 비활성, 보내면 `signup` 호출 후 인증 메일 안내, 409·422 안내; 이용약관·개인정보처리방침 링크 | R11, R14 | unit |
| AC-16 | Given `/password/forgot`·`/password/reset?token=t`, Then 각각 보내면 같은 안내 / 두 비밀번호가 다르면 "비밀번호가 서로 달라요", 성공하면 로그인으로 가는 링크; 두 화면에 셸이 없다 | R12 | unit |
| AC-17 | Given 미인증 사용자, Then 셸 본문 위에 인증 안내와 "인증 메일 다시 보내기"(누르면 "인증 메일을 다시 보냈어요"); 인증된 사용자·비로그인은 없음; 제출 패널 403 → 안내 | R13 | unit |
| AC-18 | Given `/terms`·`/privacy`, Then "법률 검토 전 초안" 배지와 contract.md의 절 제목들이 보인다 | R14 | unit |
| AC-19 | Given 실제 프런트·백엔드(메일 보관함 설정), When 새 이메일로 회원가입 → 보관함 메일의 인증 링크 열기 → 그 이메일·비밀번호로 로그인, Then 홈에 인증 안내 띠가 없고 상단바에 그 이메일; 비밀번호 찾기 → 보관함 링크로 재설정 → 새 비밀번호로 로그인 | R4~R7, R11~R13 | e2e |
| AC-20 | Given 기존 pytest·Playwright 전체, Then 통과한다(로그인 화면 e2e는 이 스펙이 바꾸는 두 기대만 고침) | R15 | e2e |
| AC-21 | Given 갱신된 문서, Then PRD FR-30·31, ERD `password_credentials`·`auth_tokens`·`users.google_sub` 자리표시 설명, 계약 색인, DESIGN.md 로그인 행, README `.env` 안내가 이 스펙과 같다 | R1~R14 | 문서 (spec-verify에서 확인) |
| AC-22 | Given 로그인·비밀번호 화면·약관을 라이트·다크 × 1440·375px로 봄, Then 시안 `_3`처럼 왼쪽 소개 | 오른쪽 탭·폼이고 375px 가로 스크롤이 없다 | R11~R14 | 문서 (설계 대조 점검·spec-verify 스크린샷) |

## 계약
[contract.md](contract.md).

## 데이터 변경
새 테이블 `password_credentials`·`auth_tokens`. `users`는 바꾸지 않는다(이메일 가입자의 `google_sub` 자리표시 규칙을 ERD에 적는다).

## 범위 밖
- 요청 횟수 제한·잠금(운영 스펙), 계정 삭제·이메일 변경, 2단계 인증, 다른 소셜 로그인, 메일 템플릿 HTML(평문만), 법률 검토된 약관.

## 미결 사항
없음. 결정: [UI-ROADMAP-2026-12](../UI-ROADMAP-2026-12.md) 085.

## 검증 기록
- 날짜: 2026-12-05. 커밋 범위: `275f58b..HEAD` (Codex 구현 커밋 21개 `d7f7684`~`a36c80d` + Claude 문서 커밋). Codex STOPPED 2회 — T8: `/auth/login`도 `UserOut`을 써서 필수 `emailVerified`가 빠지면 응답 검증 오류 → 공통 `user_out`(`12c89b9`); T20: 기존 `login.spec.ts`의 "입력칸 0개" 기대 → 수정 허용(`7f53d4f`).
- 백엔드: ruff·format(666 files)·mypy(86 files) 통과, unit `857 passed`, integration `280 passed`, 전체 `1131 passed, 8 deselected`,
  `TOTAL 3959 0 788 0 100%` (`Required test coverage of 100% reached. Total coverage: 100.00%`; `api/email_auth.py 35 0 4 0`, `api/mailer.py 34 0 8 0`, `api/passwords.py 25 0 4 0`, `api/routers/email_auth.py 86 0 18 0` 모두 100%), e2e `8 passed`.
- 프런트엔드(T21 뒤): lint·typecheck 통과, vitest `69 files, 381 passed`, 구문 1117/1117·분기 1005/1005·함수 339/339·라인 981/981(100%), build 통과, Playwright `40 passed`(기존 39 + email-auth 1).

| AC | 테스트 | 결과 |
|---|---|---|
| AC-1 | tests/test_passwords.py | 통과 |
| AC-2 | tests/test_mailer.py | 통과 |
| AC-3 | tests/test_email_auth_tokens.py | 통과 |
| AC-4·5 | tests/test_email_signup.py | 통과 |
| AC-6 | tests/test_email_verify.py | 통과 |
| AC-7 | tests/test_email_login.py | 통과 |
| AC-8 | tests/test_password_reset.py | 통과 |
| AC-9 | tests/test_email_verified_gate.py, tests/test_auth.py | 통과 |
| AC-10 | tests/test_auth.py test_google_callback_merges_an_email_account | 통과 |
| AC-11 | tests/test_inquiries.py 알림 두 테스트 | 통과 |
| AC-12 | lib/auth.test.ts, lib/email-auth.test.ts | 통과 |
| AC-13 | app/login/page.test.tsx | 통과 |
| AC-14 | email-login-form.test.tsx | 통과 |
| AC-15 | email-signup-form.test.tsx | 통과 |
| AC-16 | forgot-password-form.test.tsx, reset-password-form.test.tsx, app-shell.test.tsx | 통과 |
| AC-17 | verify-banner.test.tsx, submit-panel.test.tsx | 통과 |
| AC-18 | app/terms·privacy page.test.tsx | 통과 |
| AC-19 | e2e/email-auth.spec.ts (쿠키 없는 컨텍스트, 보관함 메일 링크) | 통과(확인 테스트, 가드: 기대 이메일 변경 → 1 failed) |
| AC-20 | pytest·Playwright 전체 | 통과 |
| AC-21 | PRD FR-30·31, ERD 두 테이블·`google_sub` 자리표시, 계약 색인, DESIGN.md, `.env.example`·README | 일치(`92812ab`; 색인 상태는 아래에서 "구현됨"으로) |
| AC-22 | 스크린샷 대조 | 통과(T21 뒤) |

- 보안 점검(Claude가 코드를 직접 읽음): 토큰은 SHA-256만 저장·`UPDATE … WHERE used_at IS NULL RETURNING`으로 원자적 1회 소비·만료 UTC 비교; 없는 계정 로그인도 더미 해시로 `verify_password`(시간 차 최소화)·같은 401 본문;
  `hmac.compare_digest`; 비밀번호 찾기 항상 204; 요청 이메일은 스키마에서 소문자 정규화; 로그에 비밀번호·토큰 없음(보관함 파일은 개발·e2e 전용). 새 의존성 없음. `users` 스키마 변경 없음.
- 계약 대조: 6경로·상태 코드·본문, 세션 쿠키(유지 30일·아니면 세션, HttpOnly·SameSite=Lax), `/auth/me` `emailVerified`, 제출 403, Google 합치기, 문의 운영자 메일 일치. diff에 `Any`·`any`·`# type: ignore`·`@ts-ignore`·hex 색 없음. `agent_scope --range` 전 구간 통과.
- 설계 대조 점검에서 고친 것: 로그인 화면에만 `break-keep`이 없어 제목이 낱말 중간에서 끊김(T21).
- 화면 확인: 쿠키 없는 컨텍스트로 로그인·회원가입 탭·비밀번호 찾기·약관 × 라이트·다크 × 1440·375px — 가로 넘침 0px. 콘솔의 401 기록은 비로그인 방문자의 `/auth/me` 확인(기존부터 같은 동작). 임시 스크립트는 지웠다.
- 확인 못 함: 실제 SMTP 발송(자격 증명 없음 — 사용자가 `.env`에 넣은 뒤), 실제 Google 합치기 흐름(Google 자격 증명 없음, 단위·통합 테스트로만), 요청 횟수 제한(범위 밖), Safari·Firefox.
- 2026-12-06 보완(PR #2 비밀 스캐너 대응): 없는 계정용 더미 해시를 소스의 고정 문자열 대신 모듈을 불러올 때 `hash_password(secrets.token_urlsafe(32))`로 만든다(T22, `23033c8`). 백엔드 `1189 passed`, `TOTAL 4342 0 858 0 100%`. 저장소 루트에 `.gitguardian.yaml`(테스트 경로 제외, `f7239c2`). `gitleaks git` PR 범위 272커밋 `no leaks found`.
