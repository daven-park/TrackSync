# 010 태스크

공통
- 백엔드 테스트는 `tests/test_job_list.py`, `pytestmark = pytest.mark.integration`, 인메모리 SQLite + `get_db` 오버라이드 + 세션 쿠키 (`tests/test_job_status.py`의 `authed_client` 패턴; 엔진을 쓰는 fixture는 파일 안에 둔다 — `tests/conftest.py`는 건드리지 않는다).
- 프론트 테스트는 `fetch`를 `vi.stubGlobal`로, `next/navigation`의 `useRouter`를 `vi.mock`으로 목 처리한다. 시각은 `new Date(2026, 9, 10, 12, 0).toISOString()`처럼 로컬 시각에서 만들어 표시 문자열이 시간대와 무관하게 한다.
- 스펙 갱신(`docs(spec): update 010 …`)에서 계약을 현재 코드에 맞췄다: 응답 시각은 UTC `Z`(T1이 단언), 청크 집계 N+1 금지(T1의 쿼리 수 테스트), 행 마크업·길이 내림·갱신 실패 처리, 홈 테스트의 `fetch` 목.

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
- 테스트: integration — tests/test_job_list.py::test_list_jobs_returns_my_jobs_newest_first (필드 전부, `createdAt`이 `Z`로 끝남, 청크 없는 작업은 `progress: null`), ::test_list_jobs_counts_chunk_progress_without_a_query_per_job (작업 3개에 청크가 있어도 SELECT 3개 이하)
- 수정 파일: src/setlister/api/routers/jobs.py, src/setlister/api/schemas.py
- 커밋: feat(api): list the current user's jobs
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T2 목록은 20개로 자르고 전체 개수를 함께 준다
- AC: AC-2
- 유형: 확인 테스트 — T1이 `LIMIT 20`과 `total`을 함께 구현했다 (한도 없이 내보내는 중간 커밋을 만들지 않으려고). `.limit(...)`을 빼면 이 테스트가 실패함을 확인했다
- 테스트: integration — tests/test_job_list.py::test_list_jobs_caps_at_twenty_and_reports_total
- 수정 파일: tests/test_job_list.py (소스 변경 없음)
- 커밋: feat(api): cap the job list at twenty with a total count
- [x] RED N/A (T1에서 구현)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T3 목록에 남의 작업을 넣지 않는다
- AC: AC-3
- 유형: 확인 테스트 — T1이 `user_id` 조건을 처음부터 구현했다 (남의 작업이 새는 중간 커밋을 만들지 않으려고). 조건을 빼면 이 테스트가 실패함을 확인한다
- 테스트: integration — tests/test_job_list.py::test_list_jobs_excludes_other_users_jobs
- 수정 파일: tests/test_job_list.py (소스 변경 없음)
- 커밋: fix(api): scope the job list to the current user
- [x] RED N/A (T1에서 구현)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T4 비로그인 목록 요청은 401이다
- AC: AC-4
- 유형: 확인 테스트 — T1이 `get_current_user`를 쓰면 처음부터 통과할 수 있다
- 테스트: integration — tests/test_job_list.py::test_list_jobs_without_auth_returns_401
- 수정 파일: tests/test_job_list.py
- 커밋: test(api): require sign-in for the job list
- [x] RED N/A (T1에서 구현)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T5 홈에 작업 행과 총 개수를 렌더한다
- AC: AC-5
- 테스트: unit — frontend/src/components/job-list.test.tsx ("renders a row per job with status and progress"; 100% 분기 커버리지를 위해 같은 파일에 "falls back for a missing title, platform, progress and duration, and labels partial and failed jobs", "keeps the loading text when the body is not a job list"를 함께 둔다 — 마지막 것은 T8에서 에러 상태 테스트로 바뀐다)
- 기존 테스트 변경: frontend/src/app/page.test.tsx — `JobList`가 마운트 시 `fetch`를 부르므로 이 태스크에서 `fetch`를 목 처리한다 (그대로 두면 실제 네트워크로 나간다). 로딩 문구 "작업 목록을 불러오는 중"은 첫 렌더에서 이 테스트가 단언한다.
- 수정 파일: frontend/src/components/job-list.tsx, frontend/src/app/page.tsx
- 커밋: feat(ui): show recent jobs on the home page
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T6 행을 누르거나 Enter로 결과 화면에 간다
- AC: AC-6
- 테스트: unit — job-list.test.tsx ("opens a job from its row")
- 수정 파일: frontend/src/components/job-list.tsx
- 커밋: feat(ui): open a job's result page from the list
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T7 진행 중 작업이 있으면 5초마다 다시 불러오고 모두 끝나면 멈춘다
- AC: AC-7
- 테스트: unit — job-list.test.tsx ("refreshes every five seconds until all jobs finish", `vi.useFakeTimers()`; 같은 파일의 "stops refreshing and ignores a late answer after unmounting", "clears its refresh timer when unmounted"가 정리를 검증한다)
- 수정 파일: frontend/src/components/job-list.tsx
- 커밋: feat(ui): refresh the job list while jobs are in progress
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T8 비어 있음·비로그인·에러 상태를 구분해 보여준다
- AC: AC-8
- 테스트: unit — job-list.test.tsx ("shows empty, signed-out, and error states" — 200이지만 모양이 다른 본문과 네트워크 예외도 에러 상태; "switches to the error state and stops refreshing when a refresh fails"). T5의 임시 테스트 "keeps the loading text when the body is not a job list"는 이 태스크에서 위 테스트로 대체해 지운다
- 수정 파일: frontend/src/components/job-list.tsx
- 커밋: feat(ui): show empty, signed-out, and error states for the job list
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T9 목록 아래에 복사 형식 안내를 보여준다
- AC: AC-9
- 테스트: unit — job-list.test.tsx ("explains the copy format")
- 수정 파일: frontend/src/components/job-list.tsx
- 커밋: feat(ui): explain the export format under the job list
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T10 제출한 작업이 홈 목록 맨 위에 나온다 (e2e)
- AC: AC-10
- 유형: 확인 테스트 — T1·T5 이후 처음부터 통과할 수 있다
- 테스트: e2e — frontend/e2e/job-list.spec.ts ("shows the file just submitted at the top of the list"). 파일 이름을 실행마다 다르게 하고(`data/e2e.db`에 이전 작업이 쌓여 있다), 목록 영역(`section`) 안에서 첫 행을 단언한다 — 작업이 끝 상태에 도달하는지에는 기대지 않는다 (처리 중에 테스트가 끝나도 재시작 복구(003)가 마무리한다).
- 수정 파일: frontend/e2e/job-list.spec.ts, frontend/e2e/silent-wav.ts (submit.spec.ts의 `silentWav`를 옮겨 두 스펙이 공유 — 스펙 파일끼리 import하면 Playwright가 막는다), frontend/e2e/submit.spec.ts (import로 교체)
- 커밋: test(e2e): show a submitted job at the top of the home list
- [x] RED N/A (T1·T5에서 구현)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT
