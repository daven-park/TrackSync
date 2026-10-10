# 011 태스크

공통
- 백엔드 테스트는 `pytestmark = pytest.mark.integration`, 인메모리 SQLite + `get_db` 오버라이드 + 세션 쿠키 (`tests/test_job_status.py`의 `authed_client` 패턴 — fixture는 파일 안에 둔다, `tests/conftest.py`·`api/auth.py`·`api/main.py`는 건드리지 않는다).
- 컴포넌트 테스트: `frontend/src/components/job-view.test.tsx` (`fetch`를 URL별로 응답하는 목으로, 폴링은 `vi.useFakeTimers()`), `result-header.test.tsx`. `next/link`는 그대로 쓴다.
  시각은 `new Date(2026, 9, 10, 12, 5).toISOString()`처럼 로컬 시각에서 만들어 표시 문자열이 시간대와 무관하게 한다 (포매터 시간대 테스트만 `TZ`를 바꿨다 되돌린다).
- 커버리지 100%를 태스크마다 유지한다. 한 태스크가 새로 만드는 분기는 그 태스크의 테스트가 덮는다 — 그래서 `JobView`는 `{조건 && <…/>}` 렌더링과 작은 태스크 단위로 키운다.
- VERIFY: 백엔드 `uv run ruff check . && uv run ruff format --check . && uv run mypy && uv run pytest -q`, 프론트 `pnpm --dir frontend lint && pnpm --dir frontend typecheck && pnpm --dir frontend test` (pnpm은 node 22 PATH).
- 스펙 갱신(`docs(spec): update 011 …`)에서 상태 문구 한 벌(R7·R9)·UTC 시각(R8)·로컬 시각 포매터(R10)·불러오기 실패 상태(R6)·`failed`는 완료 시각 없음(R2)을 계약에 넣었다.

## 기존 테스트 변경

| 태스크 | 파일 | 바꾸는 것 | 왜 |
|---|---|---|---|
| T1 | `tests/test_job_status.py::test_get_job_status_reports_progress_from_completed_chunk_count` | `progressText` 기대값 `처리 중 (2/3)` → `분석 중 (2/3)` | 의도한 API 문구 변경 — `segmenting`의 상태 문구를 "분석 중"으로 통일 (R7). RED는 이 단언이 실패하는 것으로도 확인한다 |
| T3 | `frontend/src/components/job-list.test.tsx` | 바꾸는 단언 없음 (010의 "분석 중 2/5"·"대기 중"(queued, progress 없음)은 그대로 성립). 010의 "progress null이면 대기 중" 규칙만 폐기 — 새 테스트가 `downloading` 등으로 확인한다 | 상태마다 고유 문구 (R9) |
| T4·T5·T7 | `job-list.test.tsx` | 없음 (리팩터링 — 같은 화면 문자열을 그대로 단언) | |
| (문서) | `specs/001-ingestion-core/tasks.md` ING-9.5 | 설명 속 `처리 중 (2/3)` → `분석 중 (2/3)` | 같은 문구 변경을 기록에 맞춘다 |

## 수용 기준 → 태스크

| AC | 태스크 |
|---|---|
| AC-1 | T6 |
| AC-2 | T11 |
| AC-3 | T12 |
| AC-4 | T13 |
| AC-5 | T14 |
| AC-6 | T16 |
| AC-7 | T8 |
| AC-8 | T10 |
| AC-9 | T17, T18 |
| AC-10 | T1 |
| AC-11 | T2 |
| AC-12 | T3 |
| AC-13 | T4 |
| AC-14 | T9 |
| AC-15 | T15 |
| AC-16 | T17 |

## 태스크

### T1 `progressText`가 상태마다 공통 문구를 쓴다
- AC: AC-10
- 테스트: integration — tests/test_job_status.py::test_get_job_status_uses_the_shared_status_words (7가지 상태를 파라미터로: `queued` 대기 중 / `downloading` 다운로드 중 / `extracting_audio` 오디오 추출 중 / `segmenting` 분석 중 / `done` 완료 / `partial` 부분 완료 / `failed` 실패, 문구는 테스트에 리터럴로 적는다), ::test_get_job_status_reports_progress_from_completed_chunk_count (기존, 기대값 변경)
- 수정 파일: src/setlister/api/routers/jobs.py (`_STATUS_TEXT`의 `SEGMENTING`)
- 커밋: feat(api): use the shared status words in job progress text
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T2 모든 API 날짜시간이 UTC 표기를 가진다
- AC: AC-11
- 테스트: integration — tests/test_utc_datetimes.py::test_job_status_and_job_list_timestamps_end_with_a_utc_marker (`GET /jobs/{id}`의 `updatedAt`, `GET /jobs`의 `createdAt`·`updatedAt`이 `Z` 또는 `+00:00`으로 끝남), unit — tests/test_schema_datetimes.py::test_every_datetime_field_in_response_schemas_uses_utc_datetime (`api/schemas.py`의 모든 응답 모델에서 datetime 필드는 `UtcDateTime` — 타임라인 응답 모델에는 날짜시간 필드가 없어 통과하고, 나중에 생기면 여기서 걸린다)
- 수정 파일: src/setlister/api/schemas.py (`JobStatusOut.updated_at: UtcDateTime`)
- 커밋: fix(api): mark the job status timestamp as UTC
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T3 홈 목록이 상태마다 자기 문구를 보여준다
- AC: AC-12
- 테스트: unit — frontend/src/components/job-list.test.tsx ("labels every in-progress stage with its own word": `queued` 대기 중 / `downloading` 다운로드 중 / `extracting_audio` 오디오 추출 중 / `segmenting`+진행 2/5 "분석 중 2/5"와 진행 바 / `segmenting`+진행 null "분석 중"과 바 없음)
- 수정 파일: frontend/src/lib/job-status.ts (새 파일: `JOB_STATUSES`·`JobStatus`·`JOB_STATUS`·`isJobStatus`·`isFinished`), frontend/src/components/job-list.tsx (정의를 옮기고 `StatusCell`을 매핑으로)
- 커밋: feat(ui): name every job stage the same way in the job list
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T4 시각과 길이 포매터를 한 곳으로 모은다
- AC: AC-13
- 테스트: unit — frontend/src/lib/format.test.ts ("formats a UTC timestamp in the viewer's local time": `TZ`를 `Asia/Seoul`·`America/Los_Angeles`로 바꿔 `2026-10-10T03:05:00Z`가 `2026.10.10 12:05` / `2026.10.09 20:05`; "formats durations": 15158 → "4시간 12분", 2700 → "45분", null → "—")
- 수정 파일: frontend/src/lib/format.ts (새 파일: `formatDateTime`, `formatDuration` — `job-list.tsx`의 `formatCreated`·`formatDuration`을 옮긴다), frontend/src/components/job-list.tsx
- 커밋: refactor(ui): share the time and duration formatters
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T5 타입 가드 도우미 `isRecord`를 공유한다
- AC: — (선행 리팩터링: 결과 화면의 응답 가드가 목록의 `isRecord`를 그대로 써야 한다 — 복제 금지, CONTRIBUTING.md 3.1)
- 테스트: unit — frontend/src/lib/guards.test.ts ("accepts objects and rejects null and primitives")
- 수정 파일: frontend/src/lib/guards.ts (새 파일), frontend/src/components/job-list.tsx
- 커밋: refactor(ui): share the isRecord type guard
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T6 진행 중이면 진행 문구·단계·진행 바를 보여준다
- AC: AC-1
- 테스트: unit — frontend/src/components/job-view.test.tsx ("shows progress while the job runs": 처음엔 "불러오는 중", `segmenting` 응답 뒤 `progressText`·단계 4개(완료 둘은 `aria-label` "완료", 나머지는 "대기")·`role="progressbar"`의 `aria-valuenow`/`aria-valuemax`, `GET {API_URL}/jobs/7`을 `credentials: "include"`로 부름)
- 수정 파일: frontend/src/components/job-view.tsx, frontend/src/components/job-progress.tsx, frontend/src/app/jobs/[jobId]/page.tsx (3개 — 라우트·화면·패널이 하나의 수직 조각이다. 라우트 래퍼는 `v8 ignore`, e2e T17이 검증)
- 커밋: feat(ui): show job progress on the result page
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T7 플랫폼 배지를 목록과 헤더가 함께 쓴다
- AC: — (선행 리팩터링: 헤더가 목록의 플랫폼 배지(문구 "YouTube"/"파일"·모양)와 `platform` 타입 가드를 그대로 써야 한다 — 복제 금지)
- 테스트: unit — frontend/src/components/platform-badge.test.tsx ("labels YouTube and file platforms": `PlatformBadge`가 "YouTube"/"파일"을 보이고, `isPlatform`이 두 값만 받는다)
- 수정 파일: frontend/src/components/platform-badge.tsx (새 파일: `PlatformBadge`·`Platform`·`isPlatform`), frontend/src/components/job-list.tsx
- 커밋: refactor(ui): share the platform badge
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T8 헤더에 제목·플랫폼·길이를 보여준다
- AC: AC-7
- 테스트: unit — frontend/src/components/result-header.test.tsx ("shows title, platform, and length": 제목·"YouTube"/"파일" 배지·"4시간 12분"/"45분"; 제목 null이면 "제목 없음", platform null이면 배지 없음, 길이 null이면 길이 없음), job-view.test.tsx ("loads the timeline for the header": 타임라인 응답이 오면 헤더가 나오고, 그 전엔 없다)
- 수정 파일: frontend/src/components/result-header.tsx, frontend/src/components/job-view.tsx (타임라인 가드 + 첫 호출)
- 커밋: feat(ui): show video title and length in the result header
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T9 헤더에 목록과 같은 상태 문구를 보여준다
- AC: AC-14
- 테스트: unit — result-header.test.tsx ("shows the shared status word for every status": 7가지 상태에서 `JOB_STATUS`와 같은 문구·색 클래스), job-view.test.tsx (실제 응답 `downloading`이면 헤더에 "다운로드 중")
- 수정 파일: frontend/src/components/result-header.tsx, frontend/src/components/job-view.tsx (`status` prop 전달)
- 커밋: feat(ui): show the shared status word in the result header
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T10 끝난 작업은 헤더에 분석 완료 시각을 보여준다
- AC: AC-8
- 테스트: unit — result-header.test.tsx ("shows when analysis finished": `finishedAt`이 있으면 "분석 완료 2026.10.10 12:05", null이면 없음), job-view.test.tsx ("shows the finish time for done and partial jobs only": `done`·`partial`은 보이고 `failed`·`segmenting`은 안 보임)
- 수정 파일: frontend/src/components/result-header.tsx, frontend/src/components/job-view.tsx
- 커밋: feat(ui): show the finish time in the result header
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T11 진행 중이면 4초마다 상태를 다시 부른다
- AC: AC-2
- 테스트: unit — job-view.test.tsx ("polls every four seconds until the job finishes": 가짜 타이머로 3999ms엔 1번, 4000ms에 2번, 새 응답이 화면에 반영됨, 응답이 `done`이 되면 더 부르지 않음; "stops polling and ignores a late answer after unmounting": 언마운트 뒤 타이머 0개·늦은 응답 무시)
- 수정 파일: frontend/src/components/job-view.tsx
- 커밋: feat(ui): poll job status every four seconds
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T12 `done`이 되면 폴링을 멈추고 타임라인을 다시 불러 결과 영역을 보여준다
- AC: AC-3
- 테스트: unit — job-view.test.tsx ("stops polling and shows results when done": 첫 응답 `segmenting` → 다음 `done`, 이후 `GET /jobs/7` 더 안 부름, 타임라인 총 2번, "처리가 끝났어요", 진행 패널 사라짐; "does not reload the timeline for a job that was already finished": 처음부터 `done`이면 타임라인 1번)
- 수정 파일: frontend/src/components/job-view.tsx, frontend/src/components/result-area.tsx
- 커밋: feat(ui): show the result area when a job finishes
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T13 `partial`이면 결과 영역에 일부 실패 안내를 붙인다
- AC: AC-4
- 테스트: unit — job-view.test.tsx ("notes partial results": 결과 영역 + "일부 구간을 처리하지 못했어요. 나머지 결과는 그대로 쓸 수 있어요", `done`에는 안내 없음)
- 수정 파일: frontend/src/components/job-view.tsx
- 커밋: feat(ui): explain partially processed jobs
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T14 `failed`면 폴링을 멈추고 실패 안내를 보여준다
- AC: AC-5
- 테스트: unit — job-view.test.tsx ("shows failed jobs": 진행 중 → `failed`로 바뀌면 "분석에 실패했어요. 다른 링크나 파일로 다시 시도해 주세요"와 "홈으로" 링크(`/`), 더 부르지 않음, 결과 영역·진행 패널 없음)
- 수정 파일: frontend/src/components/job-view.tsx
- 커밋: feat(ui): show failed jobs on the result page
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T15 응답을 읽지 못하면 불러오기 실패를 알리고 멈춘다
- 순서: 요청 한 개를 분류하는 `fetchBody`가 `try/catch`·`res.ok`·타입 가드 분기를 모두 가지므로, 그 분기를 테스트가 전부 덮는 이 태스크가 404·401 분류(T16)보다 먼저다 (분기마다 테스트 없이 커밋하지 않기 위해)
- AC: AC-15
- 테스트: unit — job-view.test.tsx ("shows a load failure when the response is unusable": 형식이 틀린 본문·모르는 상태값·500·네트워크 오류 → "작업 상태를 불러오지 못했어요", 타임라인만 500이어도 같음; "stops polling when a refresh fails": 폴링 도중 500이 오면 그 화면으로 바뀌고 더 부르지 않음)
- 수정 파일: frontend/src/components/job-view.tsx
- 커밋: feat(ui): report when the job status cannot be loaded
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T16 404와 401을 구분해 안내한다
- AC: AC-6
- 테스트: unit — job-view.test.tsx ("handles missing jobs and signed-out users": 404 → "작업을 찾을 수 없어요" + "홈으로" 링크(`/`), 401 → "로그인이 필요해요" + "로그인하기" 링크(`/login`) — 작업 요청이 그 응답일 때와 타임라인 요청이 그 응답일 때 둘 다; "stops polling when a refresh says the job is gone": 폴링 도중 404가 오면 그 화면으로 바뀌고 더 부르지 않음)
- 수정 파일: frontend/src/components/job-view.tsx
- 커밋: feat(ui): handle missing jobs and signed-out users on the result page
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T17 제출한 wav가 결과 화면에서 처리 완료까지 보이고, 숫자가 아닌 id는 404다 (e2e)
- AC: AC-9, AC-16
- 유형: 확인 테스트 — 002·T3 이후 처음부터 통과할 수 있다 (라우트와 화면은 T6~T16, 파이프라인은 002). 테스트 2개: 제출 → 결과 화면, `/jobs/abc` → 404
- 테스트: e2e — frontend/e2e/job-progress.spec.ts ("follows a submitted job until it finishes": 실행마다 다른 파일 이름, 제목 `heading`에 그 이름, "처리가 끝났어요"를 타임아웃 60초로 기다림, 헤더에 "완료"와 "분석 완료"; "shows not found for a non-numeric job id": 응답 상태 404). `data/e2e.db`에 이전 작업이 쌓여 있으므로 이 작업의 화면만 단언한다
- 수정 파일: frontend/e2e/job-progress.spec.ts (소스 변경 없음)
- 커밋: test(e2e): follow a submitted job until it finishes
- [x] RED N/A (T6~T16에서 구현)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T18 fix: 업로드를 제출하는 e2e가 서로 끼어들지 않게 한 번에 하나씩 돈다 (spec-verify 중 발견)
- AC: AC-9 (결과 화면 e2e가 010 AC-10의 "목록 맨 위" e2e를 깨뜨리지 않는다)
- 발견: 전체 `pnpm test:e2e`에서 `job-list.spec.ts`("shows the file just submitted at the top of the list")가 실패했다 — 같은 시각에 `job-progress.spec.ts`가 올린 파일이 맨 위로 올라왔다 (병렬 워커, 010 검증 기록의 "알려진 잔여"가 업로드 e2e 둘에서 셋이 되며 현실화). 같은 e2e 사용자·DB를 쓰는 스펙끼리 순서가 뒤바뀐다
- 테스트: e2e — 전체 `pnpm test:e2e`를 반복 실행해 통과 (frontend/e2e/job-list.spec.ts, job-progress.spec.ts, submit.spec.ts)
- 수정 파일: frontend/playwright.config.ts (`workers: 1`, 사유 주석)
- 커밋: fix(e2e): run e2e tests one at a time so submissions do not reorder each other
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT
