# 008 태스크

규칙: 태스크 하나 = 한 문장 동작 하나 = 테스트 함수 1~2개 = 소스 파일 1~2개 = 커밋 하나
(CONTRIBUTING.md 5.1). 모든 수용 기준은 아래 표에서 태스크 하나 이상에 연결돼야 한다.

공통
- VERIFY: `pnpm --dir frontend lint && pnpm --dir frontend typecheck && pnpm --dir frontend test` (라인·브랜치·함수·구문 100%).
  e2e 태스크는 해당 spec 파일도 실행한다 (`pnpm --dir frontend exec playwright test e2e/<파일>`; 8000번 포트에 개발 서버가 없어야 한다).
- 모든 프론트엔드 명령은 Node 22 PATH에서 실행한다.
- 외부 호출 mock: `vi.stubGlobal("fetch", …)`, `next/navigation`은 `vi.mock`. 새 분기는 그 분기를 만드는 태스크에서 같은 커밋 안에 테스트한다
  (커밋마다 커버리지 100% 유지).
- 기존 테스트 변경: `frontend/src/app/login/page.test.tsx`의 이메일·로그아웃·"확인 중..." 테스트는 006이 옮겼거나 새 문구로 바뀌는 동작이므로
  T6에서 새 화면 기준 테스트로 교체한다. `frontend/e2e/login.spec.ts`의 "Google로 로그인"은 T6에서 "Google 계정으로 계속하기"로 바꾼다
  (그래야 e2e가 커밋마다 통과한다). 006의 `e2e/shell.spec.ts` 375px 테스트는 T5에서 새 레이아웃(008 AC-9)으로 교체한다.
- 새 파일: `frontend/src/lib/auth.ts`(T1), `frontend/src/components/logo.tsx`(T2), `frontend/public/google-g.svg`(T6).

## 수용 기준 → 태스크

| AC | 태스크 |
|---|---|
| AC-1 | T6 |
| AC-2 | T7 |
| AC-3 | T8 |
| AC-4 | T9 |
| AC-5 | T12 |
| AC-6 | T13 |
| AC-7 | T1, T11 |
| AC-8 | T10 |
| AC-9 | T5 |
| AC-10 | T4 |
| AC-11 | T3 |
| AC-12 | T2, T6 |

## 태스크

### T1 `/auth/me` 확인을 한 곳(`fetchMe`)에서 하고 상단바가 그걸 쓴다
- AC: AC-7 (`fetchMe`가 200이어도 모양이 다르거나 네트워크 오류면 null — 상단바와 로그인 화면의 공용 판정)
- 테스트: unit — frontend/src/lib/auth.test.ts ("returns the user when /auth/me answers 200 with an id and an email", "returns null when /auth/me answers 401", "returns null on a network error", "returns null when the body is not a user")
- 수정 파일: frontend/src/lib/auth.ts (새 파일), frontend/src/components/topbar.tsx (`API_URL`·`Me`·`isMe`·fetch 체인을 `fetchMe`로 대체; 기존 topbar 테스트는 그대로 통과해야 한다)
- 커밋: refactor(ui): share the /auth/me check between the top bar and the login page
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T2 `Logo`가 마크를 테마 토큰 경계선으로 두르고 사이드바가 그걸 쓴다
- AC: AC-12 (Sidebar 쪽), AC-11의 구현
- 테스트: unit — frontend/src/components/logo.test.tsx ("outlines the logo mark with the outline token and shows the TrackSync name"), frontend/src/components/sidebar.test.tsx ("renders the shared logo")
- 수정 파일: frontend/src/components/logo.tsx (새 파일), frontend/src/components/sidebar.tsx
- 커밋: feat(ui): outline the logo mark with a theme token so it stays visible in dark mode
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T3 로고 경계선 토큰은 라이트·다크 모두에서 표면과 3:1 이상 대비된다
- AC: AC-11
- 유형: 확인 테스트 — T2 이후 처음부터 통과한다 (토큰 값이 이미 충분하다). RED 대신 `ring-outline`을 `ring-outline-variant`로 잠깐 바꿔 실패하는 것을 확인(변경 테스트)한 뒤 되돌린다.
- 테스트: unit — frontend/src/components/logo.test.tsx ("keeps the logo outline at 3:1 contrast against its surfaces in light and dark"): 렌더한 `Logo` 마크의 `ring-*` 클래스에서 토큰을 읽어 `globals.css` 라이트·다크 블록 값을 WCAG 상대 휘도로 계산하고, 호스트 표면 `--color-surface-container-low`·`--color-background`와 비교
- 수정 파일: (소스 없음 — 테스트 전용)
- 커밋: test(ui): guard the logo outline contrast in light and dark
- [x] RED N/A (T2에서 구현; ring-outline→ring-outline-variant 변경 시 light 1.54 < 3으로 실패 확인 후 되돌림)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T4 1280px에서 사이드바는 왼쪽, 이메일은 상단바에 있다
- AC: AC-10
- 유형: 확인 테스트 — 006 레이아웃이 이미 만족한다. T5의 레이아웃 변경이 데스크톱을 깨지 않는지 막는 회귀 방지.
- 테스트: e2e — frontend/e2e/shell.spec.ts ("keeps the sidebar on the left and the email in the top bar at 1280px")
- 수정 파일: (소스 없음 — 테스트 전용)
- 커밋: test(e2e): guard the desktop shell layout
- [x] RED N/A (006 레이아웃이 이미 만족; T5 회귀 방지)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T5 375px 헤더는 두 줄 — 로고와 계정 동작, 그 아래 메뉴 두 항목
- AC: AC-9
- 테스트: e2e — frontend/e2e/shell.spec.ts ("puts the logo and account action on one row and both menu items on the next at 375px", 006의 375px 테스트를 교체)
- 수정 파일: frontend/src/components/sidebar.tsx, frontend/src/components/topbar.tsx, frontend/src/app/layout.tsx (한 레이아웃이 세 컴포넌트에 걸쳐 있어 하나로 묶는다; 기존 sidebar·topbar unit 테스트는 그대로 통과해야 한다)
- 커밋: feat(ui): lay out the mobile header as a logo and account row above a menu row
- [x] RED (375px에서 계정 동작이 3행(y=127.5)이라 겹침 단언 실패)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T6 비로그인이면 소개 패널과 Google 로그인 링크를 보여준다
- AC: AC-1, AC-12 (소개 패널 쪽)
- 테스트: unit — frontend/src/app/login/page.test.tsx ("shows the intro panel and Google sign-in link when signed out"; 옛 테스트 교체)
- 수정 파일: frontend/src/app/login/page.tsx (`fetchMe`·`Logo` 사용, `as` 제거, "계정" 제목·로그아웃 제거), frontend/public/google-g.svg (새 파일). e2e/login.spec.ts의 링크 이름도 새 문구로 바꾼다 (기존 테스트 변경).
- 커밋: feat(ui): redesign the login page around Google sign-in
- [x] RED (옛 페이지는 로고·소개 패널이 없어 alt 'TrackSync' 못 찾음)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T7 로그인 상태면 홈으로 보낸다
- AC: AC-2
- 테스트: unit — frontend/src/app/login/page.test.tsx ("redirects signed-in users home")
- 수정 파일: frontend/src/app/login/page.tsx
- 커밋: feat(ui): redirect signed-in users away from the login page
- [x] RED (router.replace 미호출)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T8 확인 중엔 확인 중 문구를 보여준다
- AC: AC-3
- 테스트: unit — frontend/src/app/login/page.test.tsx ("shows a checking message before the auth check resolves")
- 수정 파일: frontend/src/app/login/page.tsx
- 커밋: feat(ui): show a checking state on the login page
- [x] RED (확인 중 문구 없음)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T9 로그인 화면에 텍스트 입력 칸이 없다
- AC: AC-4
- 유형: 확인 테스트 — T6 이후 처음부터 통과한다
- 테스트: unit — frontend/src/app/login/page.test.tsx ("has no email or password inputs")
- 수정 파일: (소스 없음 — 테스트 전용)
- 커밋: test(ui): guard against credential inputs on the login page
- [x] RED N/A (T6에서 구현)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T10 로그인 화면에 "계정" 제목과 로그아웃 버튼이 없다
- AC: AC-8
- 유형: 확인 테스트 — T6·T7 이후 처음부터 통과한다 (비로그인과 로그인 상태 둘 다 확인)
- 테스트: unit — frontend/src/app/login/page.test.tsx ("has no account heading or logout button when signed out or signed in")
- 수정 파일: (소스 없음 — 테스트 전용)
- 커밋: test(ui): guard against duplicate account controls on the login page
- [x] RED N/A (T6·T7에서 구현)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T11 `/auth/me` 응답 모양이 다르거나 네트워크 오류면 비로그인으로 본다
- AC: AC-7
- 유형: 확인 테스트 — T1·T6·T7 이후 처음부터 통과한다 (`it.each`: 모양 불일치·네트워크 오류 → 로그인 카드, `router.replace` 미호출)
- 테스트: unit — frontend/src/app/login/page.test.tsx ("shows the sign-in card and stays put when /auth/me answers with a bad body or fails")
- 수정 파일: (소스 없음 — 테스트 전용)
- 커밋: test(ui): treat a malformed /auth/me answer as signed out on the login page
- [x] RED N/A (T1·T6·T7에서 구현)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T12 로그아웃 상태 브라우저가 Google 버튼을 본다
- AC: AC-5
- 유형: 확인 테스트 — T6 이후 처음부터 통과한다
- 테스트: e2e — frontend/e2e/login.spec.ts ("login page shows the Google sign-in link pointing at the backend and no inputs", 빈 storage state)
- 수정 파일: (소스 없음 — 테스트 전용)
- 커밋: test(e2e): cover the redesigned login page when signed out
- [x] RED N/A (T6에서 구현)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T13 로그인 상태 브라우저는 `/login`에서 홈으로 간다
- AC: AC-6
- 유형: 확인 테스트 — T7 이후 처음부터 통과한다
- 테스트: e2e — frontend/e2e/login.spec.ts ("signed-in users are sent home", 기본 storage state)
- 수정 파일: (소스 없음 — 테스트 전용)
- 커밋: test(e2e): send signed-in users home from the login page
- [x] RED N/A (T7에서 구현)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT
