# 008 태스크

기존 `frontend/src/app/login/page.test.tsx`의 이메일·로그아웃 테스트는 006으로 옮겨진 동작이므로 이 스펙에서
새 화면 기준 테스트로 바꾼다.

## 수용 기준 → 태스크

| AC | 태스크 |
|---|---|
| AC-1 | T1 |
| AC-2 | T2 |
| AC-3 | T3 |
| AC-4 | T4 |
| AC-5 | T5 |
| AC-6 | T6 |

## 태스크

### T1 비로그인이면 소개 패널과 Google 로그인 링크를 보여준다
- AC: AC-1
- 테스트: unit — frontend/src/app/login/page.test.tsx ("shows the intro panel and Google sign-in link when signed out")
- 수정 파일: frontend/src/app/login/page.tsx
- 커밋: feat(ui): redesign the login page around Google sign-in
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT

### T2 로그인 상태면 홈으로 보낸다
- AC: AC-2
- 테스트: unit — frontend/src/app/login/page.test.tsx ("redirects signed-in users home")
- 수정 파일: frontend/src/app/login/page.tsx
- 커밋: feat(ui): redirect signed-in users away from the login page
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT

### T3 확인 중엔 확인 중 문구를 보여준다
- AC: AC-3
- 테스트: unit — frontend/src/app/login/page.test.tsx ("shows a checking message before the auth check resolves")
- 수정 파일: frontend/src/app/login/page.tsx
- 커밋: feat(ui): show a checking state on the login page
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT

### T4 로그인 화면에 텍스트 입력 칸이 없다
- AC: AC-4
- 유형: 확인 테스트 — T1 이후 처음부터 통과할 수 있다
- 테스트: unit — frontend/src/app/login/page.test.tsx ("has no email or password inputs")
- 수정 파일: frontend/src/app/login/page.test.tsx
- 커밋: test(ui): guard against credential inputs on the login page
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT

### T5 로그아웃 상태 브라우저가 Google 버튼을 본다
- AC: AC-5
- 테스트: e2e — frontend/e2e/login.spec.ts (빈 storage state, 기존 테스트 갱신)
- 수정 파일: frontend/e2e/login.spec.ts
- 커밋: test(e2e): cover the redesigned login page when signed out
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT

### T6 로그인 상태 브라우저는 `/login`에서 홈으로 간다
- AC: AC-6
- 유형: 확인 테스트 — T2 이후 처음부터 통과할 수 있다
- 테스트: e2e — frontend/e2e/login.spec.ts ("signed-in users are sent home")
- 수정 파일: frontend/e2e/login.spec.ts
- 커밋: test(e2e): send signed-in users home from the login page
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT
