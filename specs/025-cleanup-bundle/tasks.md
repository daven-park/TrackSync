# 025 태스크

규칙: 태스크 하나 = 한 문장 동작 하나 = 테스트 함수 1~2개 = 소스 파일 1~2개 = 커밋 하나
(CONTRIBUTING.md 5.1). 모든 수용 기준은 아래 표에서 태스크 하나 이상에 연결돼야 한다.

공통
- 동작이 바뀌는 건 T4(업로드 steps)와 T6(로그인 셸)뿐이다. T2·T3은 리팩터링이라 기존 테스트가 동작을 고정한다 (RED는 `N/A (기존 테스트가 동작을 고정)`),
  단 T2·T3은 새 가드/이름 테스트가 있어 그 테스트의 RED는 실제로 본다.
- 백엔드 VERIFY: `uv run ruff check . && uv run ruff format --check . && uv run mypy && uv run pytest -q` (라인+브랜치 100%).
- 프론트엔드 VERIFY: `pnpm --dir frontend lint && pnpm --dir frontend typecheck && pnpm --dir frontend test` (100%). pnpm/node/git commit은 node 22 PATH로 실행한다.
- 백엔드 통합 테스트는 `authed_client` 픽스처(in-memory SQLite + `TestClient`)를 쓴다.
- 프론트 테스트: `next/navigation`은 `vi.mock`(`usePathname`·`useRouter`), 외부 호출은 `vi.stubGlobal("fetch", …)`.
- e2e는 T7에서만 돌린다 (포트 8000·3000이 비어 있어야 함, `data/setlister.db`에 끝나지 않은 작업이 없어야 함).

## 기존 테스트 변경 (의도한 계약 변경)

| 태스크 | 파일 · 테스트 | 무엇을 | 왜 |
|---|---|---|---|
| T3 | frontend/src/lib/timecode.test.ts › `describe("useHoursFor")` | 식별자 `useHoursFor` → `hoursFor` (import·describe 이름·호출). 기대값은 그대로 | 이름 변경 (R3) |
| T6 | `/login`의 셸 요소를 단언하는 기존 테스트 | **없음** — `login/page.test.tsx`는 페이지만 렌더하고, e2e `login.spec.ts`·`shell.spec.ts`·`auth.spec.ts`는 `/login`에서 사이드바·상단바를 단언하지 않는다 (grep으로 확인). `shell.spec.ts`는 `/`만 연다 | R6은 새 동작이고 기존 단언을 깨지 않는다 |
| T4 | tests/test_job_status.py 기존 테스트 | **없음** — `platform`이 null인 작업을 쓰는 기존 테스트는 4개 그대로라 변경 없이 통과한다 | R4는 업로드에만 적용 |

## 수용 기준 → 태스크

| AC | 태스크 |
|---|---|
| AC-1 | T1 |
| AC-2 | T1 |
| AC-3 | T1 |
| AC-4 | T2 |
| AC-5 | T3 |
| AC-6 | T3 |
| AC-7 | T4 |
| AC-8 | T4 |
| AC-9 | T5 |
| AC-10 | T6 |
| AC-11 | T6 |
| AC-12 | T7 |
| AC-13 | T7 |
| AC-14 | T7 |
| AC-15 | T7 |

## 태스크

### T1 작업 라우트 다섯 개의 소유권 오류(401·404와 본문)를 한 표로 고정한다
- AC: AC-1, AC-2, AC-3
- 테스트: integration — tests/test_job_ownership.py::test_job_routes_answer_401_before_ownership_and_404_with_their_detail (라우트 5개 × {비로그인, 없는 id, 남의 작업} 파라미터화)
- 유형: 확인 테스트 — 리팩터링(T2) 전의 동작을 고정한다. 지금 코드에서 통과해야 하고(RED `N/A (기존 동작을 고정)`), T2 이후에도 같은 단언으로 통과해야 한다
- 수정 파일: 없음 (테스트만)
- 커밋: test(api): pin the ownership errors of every job route
- [x] RED N/A (기존 동작을 고정)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T2 작업 소유권 확인을 의존성 하나로 모은다
- AC: AC-4
- 테스트: unit — tests/test_architecture.py::test_job_ownership_is_checked_in_one_dependency (`src/setlister`에서 `user_id != ` 비교를 가진 파일 목록 == `["setlister/api/ownership.py"]`). RED: 라우터 3개가 걸려 실패. GREEN 뒤 T1 테스트와 기존 jobs·timeline·tracks 테스트가 그대로 통과
- 수정 파일: src/setlister/api/ownership.py (새 파일), src/setlister/api/routers/jobs.py, routers/timeline.py (경로 매개변수 `video_id` → `job_id`), routers/tracks.py (`_owned_job` 삭제) — 4개: 복사본 셋을 한 번에 치워야 가드가 초록이 된다
- 커밋: refactor(api): check job ownership in one shared dependency
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T3 `useHoursFor`를 `hoursFor`로 바꾼다
- AC: AC-5, AC-6
- 테스트: unit — frontend/src/lib/timecode.test.ts › `describe("hoursFor")` (import를 `hoursFor`로 바꿔 RED: 아직 없는 export라 실패). 기대값 다섯 줄은 그대로. AC-5의 나머지는 VERIFY: `rg useHoursFor frontend/src` 결과 없음, `pnpm lint`·`typecheck` 통과
- 수정 파일: frontend/src/lib/timecode.ts, frontend/src/components/track-list.tsx, frontend/src/lib/export.ts (별칭·주석 삭제) — 3개: 이름 변경은 호출처 전부가 한 번에 바뀌어야 컴파일된다
- 커밋: refactor(ui): rename useHoursFor to hoursFor
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T4 업로드 작업의 steps에서 "다운로드"를 뺀다
- AC: AC-7, AC-8
- 테스트: integration — tests/test_job_status.py::test_get_job_status_lists_three_steps_for_an_upload (상태 7가지 파라미터화), ::test_get_job_status_keeps_four_steps_for_youtube_and_unknown_platform (youtube·null, 상태 `segmenting`/`queued`; 확인 테스트 — 이미 통과)
- 수정 파일: src/setlister/api/routers/jobs.py (`_steps(status, platform)`과 호출, docstring)
- 커밋: fix(api): leave the download step out of an upload job's steps
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T5 3단계 응답에서 진행 바 분모가 3이다
- AC: AC-9
- 테스트: unit — frontend/src/components/job-view.test.tsx › "bars finished steps out of three for an upload job"
- 유형: 확인 테스트 — 프론트엔드는 `steps.length`를 그대로 쓰므로 변경 없이 통과한다 (RED `N/A (steps.length를 이미 분모로 씀)`)
- 수정 파일: 없음 (테스트만)
- 커밋: test(ui): pin the three-step bar of an upload job
- [ ] RED N/A (기존 구현이 이미 만족)  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT

### T6 로그인 화면은 앱 셸 없이 그린다
- AC: AC-10, AC-11
- 테스트: unit — frontend/src/components/app-shell.test.tsx › "renders only its children on the login page", "wraps every other page in the sidebar and top bar" (경로 `/`·`/jobs/1`)
- 수정 파일: frontend/src/components/app-shell.tsx (새 파일), frontend/src/app/layout.tsx (`<body className="flex min-h-full flex-col">` + `<AppShell>`), frontend/src/components/sidebar.tsx (주석) — 3개: 셸을 body에서 래퍼로 옮기는 일은 쪼개면 중간에 화면이 깨진다. 1~2개 원칙의 예외, 주석 한 줄은 같은 이동의 일부
- 커밋: feat(ui): render the login page without the app shell
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT

### T7 실제 브라우저에서 /login에 셸이 없고 다른 화면의 셸은 그대로다
- AC: AC-12, AC-13, AC-14, AC-15
- 테스트: e2e — frontend/e2e/login.spec.ts › "has no sidebar, top bar or sign-in link and one logo at 1280px", "…at 375px without horizontal overflow", "logging out lands on a login page without the shell"; AC-15는 기존 frontend/e2e/shell.spec.ts 두 테스트가 변경 없이 통과 (실행해서 확인)
- 유형: 확인 테스트 — T6 이후 통과한다 (RED `N/A (T6에서 구현)`)
- 수정 파일: 없음 (테스트만)
- 커밋: test(e2e): pin the shell-less login page and the unchanged shell elsewhere
- [ ] RED N/A (T6에서 구현)  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT
