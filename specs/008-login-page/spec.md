---
id: "008"
title: 로그인 화면
status: Done
milestone: M2
domains: [IDN, UI]
prd: [FR-01, FR-17]
depends_on: ["006", "007"]
---

# 008 로그인 화면

## 배경
지금 `/login`(`frontend/src/app/login/page.tsx`)은 "계정" 제목과 로그인 링크·로그아웃 버튼만 있는 임시 화면이다.
와이어프레임([login-dark.png](../../docs/design/wireframes/login-dark.png))은 좌측 소개 패널 + 우측 로그인 카드다.
로그아웃은 006에서 상단바로 옮겼는데 이 화면에 제목과 로그아웃 버튼이 그대로 남아 상단바와 겹친다. 또 `/auth/me` 응답을
`res.json() as Promise<Me>`로 단언한다 — 검증 없는 `as`(CONTRIBUTING.md 3.1 위반)이고 상단바의 `isMe` 가드와 같은 일을 따로 한다.

006을 써 보니 두 가지가 거슬렸다 (사용자 요청으로 이 스펙에 포함).
- 375px에서 로고와 "업로드 & 분석"이 한 줄, "분석 결과"가 다음 줄, 상단바가 세 번째 줄로 나와 어수선하다.
- 다크 모드에서 로고 마크의 어두운 타일(`#18181B`)이 어두운 배경에 묻힌다.

## 사용자 스토리
- 처음 온 사용자로서 이 서비스가 무엇을 해주는지 보고, Google 계정으로 바로 시작하고 싶다.

## 요구사항
- R1. 좌측 소개 패널(로고, 한 줄 소개, 핵심 가치 설명)과 우측 로그인 카드("TrackSync 시작하기" + Google 버튼).
- R2. Google 버튼은 백엔드 `/auth/google/login`으로 이동한다.
- R3. 이미 로그인 상태면 홈(`/`)으로 바로 보낸다.
- R4. 로그인 상태를 확인하는 동안 확인 중 문구를 보여준다.
- R5. 이메일·비밀번호 입력, 회원가입 탭, 통계 수치, 후기는 없다 ([DESIGN.md 11장](../../DESIGN.md#화면별-범위)).
- R6. (FR-01) 로그인 화면은 "계정" 제목과 자체 로그아웃 버튼을 두지 않는다(상단바가 한다). `/auth/me` 응답은 상단바와 **같은**
  타입 가드로 좁히고, 모양이 다르면 비로그인으로 본다.
- R7. (FR-01) 768px 미만의 헤더는 정확히 두 줄이다. 1줄: 로고(왼쪽) + 계정 동작(오른쪽, 로그아웃 버튼 또는 로그인 링크).
  2줄: 메뉴 "업로드 & 분석"·"분석 결과"가 한 줄에 나란히. 이메일 글자는 768px 미만에서 숨기고, 세 번째 헤더 줄도
  가로 스크롤도 없다. 768px 이상은 006 그대로(왼쪽 사이드바 + 이메일이 있는 상단바). **006 계약 변경.**
- R8. (FR-17) 다크·라이트 어느 테마에서도 로고 마크의 타일이 그 뒤 표면과 구분된다 — 타일 경계와 표면의 명도 대비 3:1 이상
  (WCAG 1.4.11). 색은 테마 토큰으로만 정하고 컴포넌트에 hex를 쓰지 않는다.

## 수용 기준

| ID | 수용 기준 | 요구사항 | 티어 |
|---|---|---|---|
| AC-1 | Given 비로그인(401), Then "Google 계정으로 계속하기" 링크가 `${API}/auth/google/login`을 가리킨다 | R1, R2 | unit |
| AC-2 | Given 로그인 상태(200), Then `router.replace("/")`가 호출되고 로그인 버튼은 없다 | R3 | unit |
| AC-3 | Given `/auth/me` 응답 전, Then "로그인 상태를 확인하고 있어요"가 보인다 | R4 | unit |
| AC-4 | Given 비로그인, Then 화면에 텍스트 입력 칸이 하나도 없다 | R5 | unit |
| AC-5 | Given 로그아웃 상태 브라우저, When `/login` 방문, Then Google 버튼이 보인다 | R1 | e2e |
| AC-6 | Given 로그인 상태 브라우저, When `/login` 방문, Then 주소가 `/`가 된다 | R3 | e2e |
| AC-7 | Given `/auth/me`가 200이지만 본문이 `{id: number, email: string}`이 아니거나 네트워크 오류, Then 비로그인으로 보고 로그인 카드를 보이며 `router.replace`는 부르지 않는다. 판정은 상단바와 같은 `fetchMe`가 한다 | R6 | unit |
| AC-8 | Given 비로그인·로그인 상태 어느 쪽이든, Then 로그인 화면에 "계정" 제목과 "로그아웃" 버튼이 없다 | R6 | unit |
| AC-9 | Given 375px 화면(로그인 상태), When `/`를 열면, Then 두 메뉴 링크의 top이 같고, 로고와 로그아웃 버튼이 같은 줄에 있고, 헤더는 정확히 두 줄(1줄 로고+계정 동작, 2줄 메뉴)이며, 이메일 글자는 보이지 않고, `scrollWidth - innerWidth = 0`이다 (006 AC-9를 대체) | R7 | e2e |
| AC-10 | Given 1280px 화면(로그인 상태), When `/`를 열면, Then 사이드바가 왼쪽 280px 세로로 있고 상단바 오른쪽에 이메일과 로그아웃 버튼이 보이며 로고는 사이드바 안에 있다 (006과 같음) | R7 | e2e |
| AC-11 | Given `globals.css`의 라이트·다크 토큰 값, Then 로고 타일 경계 토큰(`--color-outline`)과 로고가 놓이는 표면 토큰(`--color-surface-container-low`, `--color-background`)의 대비가 각 테마에서 3:1 이상이다 | R8 | unit |
| AC-12 | Given `Logo`, Then 마크(alt "TrackSync")가 타일 경계 토큰 클래스(`ring-outline`)를 갖고, `Sidebar`와 로그인 소개 패널이 같은 `Logo`를 쓴다 | R8 | unit |

## 계약
[contract.md](contract.md).

## 데이터 변경
없음.

## 범위 밖
- 이용약관·개인정보처리방침 (공개 출시 전 별도 스펙)
- OAuth 실패(502) 안내 화면 — 백엔드 응답 그대로
- 로그인 화면에서 사이드바·상단바를 숨기는 것 (와이어프레임은 전체 화면이지만 006 셸을 그대로 둔다)

## 미결 사항
없음.

## 검증 기록
- 날짜: 2026-10-10. 커밋 범위 `b214468..05abf8b` (구현 T1~T13 13개; 스펙 갱신 커밋 `1c724c9`, `b214468` 포함 시 `92cd28e..05abf8b`). 백엔드 변경 없음.
- 프론트엔드: `pnpm lint`·`pnpm typecheck` 통과, Vitest `10 files, 39 passed`, 라인·브랜치·함수·구문 100%
  (Statements 44/44, Branches 36/36, Functions 13/13, Lines 42/42; 파일별 fonts·layout·page·login/page·logo·sidebar·topbar·lib/auth 모두 100/100/100/100),
  `pnpm build` 통과, Playwright `7 passed` (auth 2·catalog·login 2·shell 2).

| AC | 테스트 | 결과 |
|---|---|---|
| AC-1 | login/page.test.tsx › shows the intro panel and Google sign-in link when signed out | PASSED |
| AC-2 | login/page.test.tsx › redirects signed-in users home | PASSED |
| AC-3 | login/page.test.tsx › shows a checking message before the auth check resolves | PASSED |
| AC-4 | login/page.test.tsx › has no email or password inputs | PASSED |
| AC-5 | e2e/login.spec.ts › signed out › login page shows the Google sign-in link pointing at the backend and no inputs | PASSED |
| AC-6 | e2e/login.spec.ts › signed-in users are sent home from the login page | PASSED |
| AC-7 | lib/auth.test.ts › returns null when /auth/me answers 401 · …on a network error · …when the body is not a user (5 cases) · login/page.test.tsx › shows the sign-in card and stays put when /auth/me answers with (a body of the wrong shape · a network error) | PASSED |
| AC-8 | login/page.test.tsx › has no account heading or logout button when signed out or signed in | PASSED |
| AC-9 | e2e/shell.spec.ts › puts the logo and account action on one row and both menu items on the next at 375px | PASSED |
| AC-10 | e2e/shell.spec.ts › keeps the sidebar on the left and the email in the top bar at 1280px | PASSED |
| AC-11 | logo.test.tsx › keeps the logo outline at 3:1 contrast against its surfaces in light and dark | PASSED |
| AC-12 | logo.test.tsx › outlines the logo mark with the outline token and shows the TrackSync name · sidebar.test.tsx › renders the shared logo · login/page.test.tsx › shows the intro panel… (`ring-outline`) | PASSED |

- 로고 대비(R8, AC-11): `--color-outline` 대 표면. 라이트 `#7b7487` — `surface-container-low` 4.06, `background` 4.26. 다크 `#958ea0` —
  `surface-container-low` 5.45, `background` 5.88. 이전(타일 `#18181B`만) 다크는 1.03 / 1.05라 묻혔다.
- 계약 대조: `lib/auth.ts`(`API_URL`·`Me`·`fetchMe`, `isMe`는 모듈 내부), `Logo`(마크 + `rounded-[25%] ring-1 ring-outline`), 로그인 화면 3상태·문구·`href`,
  앱 셸 그리드(body 그리드, nav `contents`, 이메일 `hidden md:inline`) — 코드와 일치. CONTRIBUTING.md 3.1: 새 코드에 `any`·`@ts-ignore`·`as` 없음
  (`res.json() as Promise<Me>`와 `isMe` 사본 제거), hex는 `globals.css`와 `public/*.svg` 에셋에만 있다.
- 계약 수정: 구현 중 변경 없음 (스펙 갱신 커밋에서 정한 대로 구현). 006 계약·AC-9에는 008이 대체한다는 표시를 남겼다.
- 화면 확인 (`pnpm build` + `pnpm start` + e2e DB 백엔드, headless Chromium, 로그인 상태는 e2e storage state): 비로그인 `/login` 라이트·다크 데스크톱·375px,
  로그인 `/` 375px(두 줄 헤더: 1줄 로고 + 로그아웃, 2줄 메뉴 두 항목)와 다크 데스크톱·375px 모두 가로 스크롤 0. 다크에서 로고 타일 테두리가 사이드바와 소개 패널
  위에서 보인다. 콘솔 에러는 비로그인 `/login`의 `GET /auth/me` 401 두 건(상단바·로그인 화면 각 1회, 계약상 정상 응답)뿐이고 로그인 상태 화면은 0건.
  스크린샷은 커밋하지 않았다. 확인 못 함: 실제 Google OAuth 왕복(자격증명 필요 — 링크 `href`까지만 확인), 실기기(iOS/Android) 렌더링.
