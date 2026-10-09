# 010 태스크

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
| AC-10 | T10 |

## 태스크

### T1 `GET /jobs`가 내 작업을 최신순으로 필드와 함께 돌려준다
- AC: AC-1
- 테스트: integration — tests/test_job_list.py::test_list_jobs_returns_my_jobs_newest_first
- 수정 파일: src/setlister/api/routers/jobs.py, src/setlister/api/schemas.py
- 커밋: feat(api): list the current user's jobs
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT

### T2 목록은 20개로 자르고 전체 개수를 함께 준다
- AC: AC-2
- 테스트: integration — tests/test_job_list.py::test_list_jobs_caps_at_twenty_and_reports_total
- 수정 파일: src/setlister/api/routers/jobs.py
- 커밋: feat(api): cap the job list at twenty with a total count
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT

### T3 목록에 남의 작업을 넣지 않는다
- AC: AC-3
- 테스트: integration — tests/test_job_list.py::test_list_jobs_excludes_other_users_jobs
- 수정 파일: src/setlister/api/routers/jobs.py
- 커밋: fix(api): scope the job list to the current user
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT

### T4 비로그인 목록 요청은 401이다
- AC: AC-4
- 유형: 확인 테스트 — T1이 `get_current_user`를 쓰면 처음부터 통과할 수 있다
- 테스트: integration — tests/test_job_list.py::test_list_jobs_without_auth_returns_401
- 수정 파일: tests/test_job_list.py
- 커밋: test(api): require sign-in for the job list
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT

### T5 홈에 작업 행과 총 개수를 렌더한다
- AC: AC-5
- 테스트: unit — frontend/src/components/job-list.test.tsx ("renders a row per job with status and progress")
- 수정 파일: frontend/src/components/job-list.tsx, frontend/src/app/page.tsx
- 커밋: feat(ui): show recent jobs on the home page
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT

### T6 행을 누르거나 Enter로 결과 화면에 간다
- AC: AC-6
- 테스트: unit — job-list.test.tsx ("opens a job from its row")
- 수정 파일: frontend/src/components/job-list.tsx
- 커밋: feat(ui): open a job's result page from the list
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT

### T7 진행 중 작업이 있으면 5초마다 다시 불러오고 모두 끝나면 멈춘다
- AC: AC-7
- 테스트: unit — job-list.test.tsx ("refreshes every five seconds until all jobs finish", `vi.useFakeTimers()`)
- 수정 파일: frontend/src/components/job-list.tsx
- 커밋: feat(ui): refresh the job list while jobs are in progress
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT

### T8 비어 있음·비로그인·에러 상태를 구분해 보여준다
- AC: AC-8
- 테스트: unit — job-list.test.tsx ("shows empty, signed-out, and error states")
- 수정 파일: frontend/src/components/job-list.tsx
- 커밋: feat(ui): show empty, signed-out, and error states for the job list
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT

### T9 목록 아래에 복사 형식 안내를 보여준다
- AC: AC-9
- 테스트: unit — job-list.test.tsx ("explains the copy format")
- 수정 파일: frontend/src/components/job-list.tsx
- 커밋: feat(ui): explain the export format under the job list
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT

### T10 제출한 작업이 홈 목록 맨 위에 나온다 (e2e)
- AC: AC-10
- 유형: 확인 테스트 — T1·T5 이후 처음부터 통과할 수 있다
- 테스트: e2e — frontend/e2e/job-list.spec.ts
- 수정 파일: frontend/e2e/job-list.spec.ts
- 커밋: test(e2e): show a submitted job at the top of the home list
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT
