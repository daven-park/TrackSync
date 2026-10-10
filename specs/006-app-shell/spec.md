---
id: "006"
title: 앱 셸 (디자인 토큰·폰트·사이드바·상단바·로그아웃)
status: Done
milestone: M2
domains: [UI, IDN]
prd: [FR-01, FR-17]
depends_on: []
---

# 006 앱 셸

## 배경
프론트엔드는 create-next-app 기본 스타일과 임시 내비(`Nav`: 카탈로그·계정 링크)뿐이다. 와이어프레임의 공통 셸
(사이드바·상단바)과 디자인 토큰(다크/라이트)이 모든 화면의 전제다. 로그아웃은 지금 로그인 화면에만 있다.

## 사용자 스토리
- 사용자로서 어느 화면에서든 업로드 화면과 결과 화면 사이를 오가고, 누구로 로그인했는지 보고, 로그아웃하고 싶다.
- 밤에 방송을 정리하는 사용자로서 OS 다크 모드를 쓰면 화면도 어둡길 원한다.

## 요구사항
- R1. 색 토큰을 `globals.css`에 CSS 변수로 정의하고, 라이트가 기본·`prefers-color-scheme: dark`에서 같은 이름을
  다크 값으로 바꾼다. Tailwind 테마(`--color-*`)에 연결한다.
- R2. 본문 Plus Jakarta Sans, 수치·시각 JetBrains Mono를 `next/font/google`로 불러온다. 한글은 시스템 폰트로 대체.
- R3. 사이드바: TrackSync 로고 + "업로드 & 분석"(`/`) + "분석 결과" 메뉴, 현재 위치 표시.
- R4. 상단바: 로그인 상태면 이메일과 로그아웃 버튼, 아니면 로그인 링크.
- R5. 로그아웃하면 세션을 지우고 로그인 화면으로 간다.
- R6. 768px 미만에선 사이드바가 상단 가로 메뉴가 되고 가로 스크롤이 생기지 않는다.
- R7. 문서 언어 `ko`, 제목 `TrackSync`.

## 수용 기준

| ID | 수용 기준 | 요구사항 | 티어 |
|---|---|---|---|
| AC-1 | Given `globals.css`, Then 라이트 블록과 다크 블록이 같은 `--color-*` 이름 집합을 정의하고, 그 집합은 contract의 필수 토큰을 모두 포함한다 | R1 | unit |
| AC-2 | Given 폰트 모듈, Then Plus Jakarta Sans·JetBrains Mono 변수 클래스를 함께 내보낸다 | R2 | unit |
| AC-3 | Given 경로 `/`, When 사이드바 렌더, Then 로고(alt "TrackSync")와 "업로드 & 분석"이 `aria-current="page"`인 `/` 링크로 보인다 | R3 | unit |
| AC-4 | Given 경로 `/jobs/12`, Then "분석 결과"가 현재 위치로 표시되고, 경로 `/`에선 "분석 결과"가 비활성(`aria-disabled`)이다 | R3 | unit |
| AC-5 | Given `/auth/me`가 200, When 상단바 렌더, Then 이메일과 "로그아웃" 버튼이 보인다 | R4 | unit |
| AC-6 | Given `/auth/me`가 401, Then "로그인" 링크(`/login`)가 보인다 | R4 | unit |
| AC-7 | When "로그아웃" 클릭, Then `POST /auth/logout`(credentials include)을 부르고 `/login`으로 이동한다 | R5 | unit |
| AC-8 | Given 레이아웃 메타데이터, Then 제목은 `TrackSync`다 | R7 | unit |
| AC-9 | Given 375px 화면, When `/`를 열면, Then 메뉴가 보이고 가로 스크롤이 없다 (→ 008 AC-9가 헤더 두 줄 배치까지 포함해 대체) | R6 | e2e |

## 계약
[contract.md](contract.md). 디자인 규칙: [DESIGN.md 11장](../../DESIGN.md#11-ui-설계).

## 데이터 변경
없음.

## 범위 밖
- 아바타·플랜 이름·알림·AI 할당량·PRO 업그레이드 (Post-MVP, [wireframe-analysis.md](../../docs/wireframe-analysis.md) W-02~W-09)
- 수동 테마 전환 버튼

## 미결 사항
없음.

## 검증 기록
- 날짜: 2026-10-10. 커밋 범위 `be8d402..9e9d8bf` (문서 갱신 1개 + 구현 T1~T9 9개). 백엔드 변경 없음.
- 프론트엔드: `pnpm lint`·`pnpm typecheck` 통과, Vitest `8 files, 25 passed`, 라인·브랜치·함수·구문 100%
  (Statements 41/41, Branches 38/38, Functions 16/16, Lines 41/41; 파일별 fonts.ts·layout.tsx·page.tsx·login/page.tsx·
  sidebar.tsx·topbar.tsx 모두 100/100/100/100), `pnpm build` 통과, Playwright `3 passed` (login·catalog·shell).

| AC | 테스트 | 결과 |
|---|---|---|
| AC-1 | globals.test.ts › defines the same --color-* names in the light and dark blocks, …defines every required token | PASSED |
| AC-2 | fonts.test.ts › exports the Plus Jakarta Sans and JetBrains Mono variable classes together | PASSED |
| AC-3 | sidebar.test.tsx › shows the logo and marks the upload link as the current page on /, …does not mark the upload link as current on other paths | PASSED |
| AC-4 | sidebar.test.tsx › marks the result menu as the current page on a result page, …disables the result menu with a tooltip outside result pages | PASSED |
| AC-5 | topbar.test.tsx › shows the signed-in user's email and a logout button, …shows no user when the /auth/me body has the wrong shape | PASSED |
| AC-6 | topbar.test.tsx › shows nothing but an empty placeholder while the auth check is pending, …shows a sign-in link when /auth/me answers with (401 · a network error · a body of the wrong shape) | PASSED |
| AC-7 | topbar.test.tsx › posts to /auth/logout and goes to /login when the logout button is clicked, …still goes to /login when the logout request fails | PASSED |
| AC-8 | layout.test.tsx › titles the app TrackSync | PASSED |
| AC-9 | e2e/shell.spec.ts › the sidebar becomes a top menu without horizontal scroll at 375px | PASSED |

- 계약 대조: 토큰 24개 라이트·다크 동일 이름, 폰트 변수·`fontVariables`, `Sidebar`(로고 alt·메뉴 2개·`aria-current`·`aria-disabled`·툴팁),
  `Topbar`(로딩 빈 영역·이메일+로그아웃·로그인 링크·로그아웃 후 `/login`), `RootLayout`(`lang="ko"`·metadata) — 코드와 일치.
  CONTRIBUTING.md 3.1: 새 코드에 `any`·`@ts-ignore`·`as` 없음(`/auth/me`는 `isMe` 타입 가드), hex는 `globals.css` 토큰 정의에만 있음.
- 계약 수정 (구현 중): 라이트 토큰은 `:root`+`@theme inline`이 아니라 `@theme static`에 둔다(같은 이름을 `@theme inline`으로 되돌리면
  순환 참조). 로고는 `next/image`. `/auth/me` 응답은 타입 가드로 좁히고 모양이 다르면 비로그인. 로그아웃은 요청 실패에도 `/login`으로 간다.
- 화면 확인 (`next dev` + 실제 백엔드, Playwright 스크린샷): 라이트·다크 데스크톱(배경 `#f8f9ff` / `#0f131d`, 본문 폰트 Plus Jakarta Sans),
  375px(메뉴 두 줄로 줄바꿈, 가로 스크롤 없음), `/login` 라이트 모두 가로 스크롤 0. 콘솔 에러는 비로그인 상태의 `GET /auth/me` 401
  리소스 로드 메시지뿐(계약상 정상 응답, JS 에러 없음). `/auth/me`를 모킹해 확인: `/jobs/12`에서 "분석 결과"가 현재 위치, 이메일 표시,
  "로그아웃" 클릭 시 `/login` 이동. 확인 못 함: 실제 로그인 세션에서의 상단바(007의 e2e 로그인이 아직 없다), 실제 `/jobs/[id]` 화면(011 이후).
