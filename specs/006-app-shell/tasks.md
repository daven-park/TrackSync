# 006 태스크

프론트 VERIFY: `pnpm test <파일>` → `pnpm typecheck` → `pnpm lint` → `pnpm test`(100% 게이트) → `pnpm build`
→ (e2e 태스크) `pnpm test:e2e`. `next/font/google`은 CONTRIBUTING.md 5.6대로 mock.

## 수용 기준 → 태스크

| AC | 태스크 |
|---|---|
| AC-1 | T1 |
| AC-2 | T2 |
| AC-3 | T3 |
| AC-4 | T4 |
| AC-5 | T5 |
| AC-6 | T6 |
| AC-7 | T7 |
| AC-8 | T8 |
| AC-9 | T9 |

## 태스크

### T1 라이트·다크 블록이 같은 필수 색 토큰 집합을 정의한다
- AC: AC-1
- 테스트: unit — frontend/src/app/globals.test.ts (파일을 읽어 두 블록의 `--color-*` 이름 집합 비교)
- 수정 파일: frontend/src/app/globals.css
- 커밋: feat(ui): define TrackSync color tokens for light and dark themes
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT

### T2 폰트 모듈이 두 폰트 변수를 함께 내보낸다
- AC: AC-2
- 테스트: unit — frontend/src/app/fonts.test.ts
- 수정 파일: frontend/src/app/fonts.ts
- 커밋: feat(ui): load Plus Jakarta Sans and JetBrains Mono
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT

### T3 사이드바가 로고와 현재 위치가 표시된 "업로드 & 분석" 링크를 보여준다
- AC: AC-3
- 테스트: unit — frontend/src/components/sidebar.test.tsx (`next/navigation`의 `usePathname` mock)
- 수정 파일: frontend/src/components/sidebar.tsx, frontend/public/logo.svg
- 커밋: feat(ui): add sidebar with logo and upload navigation
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT

### T4 "분석 결과" 메뉴는 결과 화면에서만 현재 위치, 그 밖에선 비활성이다
- AC: AC-4
- 테스트: unit — frontend/src/components/sidebar.test.tsx
- 수정 파일: frontend/src/components/sidebar.tsx
- 커밋: feat(ui): mark the result menu active only on result pages
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT

### T5 상단바가 로그인한 사용자의 이메일과 로그아웃 버튼을 보여준다
- AC: AC-5
- 테스트: unit — frontend/src/components/topbar.test.tsx (`fetch` mock)
- 수정 파일: frontend/src/components/topbar.tsx
- 커밋: feat(ui): show the signed-in user in the top bar
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT

### T6 비로그인이면 상단바가 로그인 링크를 보여준다
- AC: AC-6
- 테스트: unit — frontend/src/components/topbar.test.tsx
- 수정 파일: frontend/src/components/topbar.tsx
- 커밋: feat(ui): show a sign-in link when signed out
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT

### T7 로그아웃 버튼이 세션을 지우고 로그인 화면으로 보낸다
- AC: AC-7
- 테스트: unit — frontend/src/components/topbar.test.tsx (라우터 mock)
- 수정 파일: frontend/src/components/topbar.tsx
- 커밋: feat(ui): sign out from the top bar
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT

### T8 레이아웃이 셸을 감싸고 제목을 TrackSync로 둔다 (기존 Nav 제거)
- AC: AC-8
- 테스트: unit — frontend/src/app/layout.test.tsx (기존 Nav 테스트를 metadata 테스트로 교체)
- 수정 파일: frontend/src/app/layout.tsx
- 커밋: feat(ui): wrap pages in the TrackSync shell
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT

### T9 375px 화면에서 메뉴가 보이고 가로 스크롤이 없다
- AC: AC-9
- 테스트: e2e — frontend/e2e/shell.spec.ts (`page.setViewportSize({width: 375, height: 812})`, `scrollWidth <= innerWidth`)
- 수정 파일: frontend/e2e/shell.spec.ts, frontend/src/components/sidebar.tsx
- 커밋: feat(ui): collapse the sidebar into a top menu on narrow screens
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT
