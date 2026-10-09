# 009 태스크

컴포넌트 테스트 파일: `frontend/src/components/submit-panel.test.tsx` (`fetch`·`next/navigation` mock).

## 수용 기준 → 태스크

| AC | 태스크 |
|---|---|
| AC-1 | T1 |
| AC-2 | T2 |
| AC-3, AC-4 | T3 |
| AC-5 | T4 |
| AC-6 | T5 |
| AC-7 | T6 |
| AC-8 | T7 |
| AC-9 | T8 |
| AC-10, AC-11 | T9 |
| AC-12 | T10 |
| AC-13 | T11 |
| AC-14 | T12 |

## 태스크

### T1 홈의 카탈로그 화면을 소개 문구 + 제출 패널 자리로 바꾼다
- AC: AC-1
- 테스트: unit — frontend/src/app/page.test.tsx (카탈로그 테스트 제거, 새 화면 테스트)
- 수정 파일: frontend/src/app/page.tsx, frontend/e2e/catalog.spec.ts(삭제)
- 커밋: refactor(ui): replace the catalog home page with the upload page
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT

### T2 탭으로 링크 입력과 파일 업로드를 전환한다
- AC: AC-2
- 테스트: unit — submit-panel.test.tsx ("switches between link and file inputs")
- 수정 파일: frontend/src/components/submit-panel.tsx, frontend/src/app/page.tsx
- 커밋: feat(ui): switch between YouTube link and file upload inputs
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT

### T3 링크를 넣고 분석 시작을 누르면 YouTube 작업을 제출한다 (빈 링크면 비활성)
- AC: AC-3, AC-4
- 테스트: unit — submit-panel.test.tsx ("submits a YouTube link", "disables submit for an empty link")
- 수정 파일: frontend/src/components/submit-panel.tsx
- 커밋: feat(ui): submit YouTube links for analysis
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT

### T4 고른 파일을 multipart로 제출한다
- AC: AC-5
- 테스트: unit — submit-panel.test.tsx ("uploads the chosen file")
- 수정 파일: frontend/src/components/submit-panel.tsx
- 커밋: feat(ui): upload a chosen file for analysis
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT

### T5 드롭 영역에 놓은 파일을 선택하고 이름·크기를 보여준다
- AC: AC-6
- 테스트: unit — submit-panel.test.tsx ("selects a dropped file")
- 수정 파일: frontend/src/components/submit-panel.tsx
- 커밋: feat(ui): accept files by drag and drop
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT

### T6 파일 여러 개를 놓으면 거절한다
- AC: AC-7
- 테스트: unit — submit-panel.test.tsx ("rejects dropping multiple files")
- 수정 파일: frontend/src/components/submit-panel.tsx
- 커밋: feat(ui): reject multiple dropped files
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT

### T7 500MB 초과 파일은 요청 없이 거절한다
- AC: AC-8
- 테스트: unit — submit-panel.test.tsx ("rejects files over 500MB without uploading")
- 수정 파일: frontend/src/components/submit-panel.tsx
- 커밋: feat(ui): reject oversized files before uploading
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT

### T8 제출이 성공하면 결과 화면으로 이동한다
- AC: AC-9
- 테스트: unit — submit-panel.test.tsx ("navigates to the job page after submitting")
- 수정 파일: frontend/src/components/submit-panel.tsx
- 커밋: feat(ui): open the result page after a successful submission
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT

### T9 용량 초과(413)와 읽을 수 없는 링크(422)를 알려준다
- AC: AC-10, AC-11
- 테스트: unit — submit-panel.test.tsx ("explains 413 and 422 responses")
- 수정 파일: frontend/src/components/submit-panel.tsx
- 커밋: feat(ui): explain oversized and unreadable submissions
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT

### T10 401이면 로그인 안내를 보여준다
- AC: AC-12
- 테스트: unit — submit-panel.test.tsx ("prompts sign-in on 401")
- 수정 파일: frontend/src/components/submit-panel.tsx
- 커밋: feat(ui): prompt sign-in when a submission is unauthorized
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT

### T11 네트워크 오류를 알리고 버튼을 다시 활성화한다
- AC: AC-13
- 테스트: unit — submit-panel.test.tsx ("recovers from a network error")
- 수정 파일: frontend/src/components/submit-panel.tsx
- 커밋: feat(ui): recover from network errors on submit
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT

### T12 로그인 사용자가 wav를 올리면 결과 화면으로 간다 (e2e)
- AC: AC-14
- 유형: 확인 테스트 — T4·T8 이후 처음부터 통과할 수 있다
- 테스트: e2e — frontend/e2e/submit.spec.ts (3초 무음 wav를 테스트 안에서 버퍼로 생성해 `setInputFiles` — 바이너리 픽스처를 커밋하지 않는다)
- 수정 파일: frontend/e2e/submit.spec.ts
- 커밋: test(e2e): cover uploading a file and opening its result page
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT
