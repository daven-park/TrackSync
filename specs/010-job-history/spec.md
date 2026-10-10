---
id: "010"
title: 최근 작업 목록
status: Done
milestone: M2
domains: [ING, UI]
prd: [FR-10]
depends_on: ["005", "009"]
---

# 010 최근 작업 목록

## 배경
제출한 작업을 다시 찾아갈 방법이 없다(결과 화면 주소를 외워야 한다). 와이어프레임 홈 하단의 "최근 분석 작업 및
히스토리" 표에 해당한다. 백엔드엔 목록 API가 없다.

## 사용자 스토리
- 사용자로서 내가 맡긴 영상들의 처리 상태를 한눈에 보고, 끝난 것의 결과로 바로 가고 싶다.

## 요구사항
- R1. `GET /jobs`는 내 작업을 최신순으로 최대 20개, 그리고 내 작업 전체 개수를 준다.
- R2. 각 항목: 작업 ID, 제목, 플랫폼, 상태, 진행(완료/전체 청크), 길이, 제출 시각, 마지막 변경 시각.
- R3. 남의 작업은 포함하지 않는다. 로그인 필요.
- R4. 홈의 목록: 행마다 제목(없으면 "제목 없음"), 플랫폼 배지, 상태 + 진행, 길이, 제출 시각. 머리에 "총 N건".
- R5. 행을 누르거나 Enter를 누르면 그 작업의 결과 화면으로 간다.
- R6. 끝나지 않은 작업이 있으면 5초마다 다시 불러오고, 모두 끝나면 멈춘다.
- R7. 비어 있음·비로그인·에러 상태를 구분해 보여준다.
- R8. 목록 아래에 복사 형식 안내 "결과는 `00:14:32 아티스트 - 곡명` 형식으로 복사할 수 있어요".

## 수용 기준

| ID | 수용 기준 | 요구사항 | 티어 |
|---|---|---|---|
| AC-1 | Given 내 작업 3개, When `GET /jobs`, Then 최신순 3개와 `total: 3`, 각 항목에 계약의 필드가 있다 | R1, R2 | integration |
| AC-2 | Given 내 작업 25개, Then `jobs`는 20개, `total`은 25다 | R1 | integration |
| AC-3 | Given 남의 작업, Then 목록에 없다 | R3 | integration |
| AC-4 | Given 비로그인, Then 401이다 | R3 | integration |
| AC-5 | Given 진행 중 작업 1개(2/5 청크)와 완료 작업 1개, When 목록 렌더, Then 두 행에 제목·플랫폼 배지·상태·진행·길이가 보이고 "총 2건"이 보인다 | R4 | unit |
| AC-6 | When 행을 클릭하거나 행에서 Enter, Then `/jobs/{jobId}`로 이동한다 | R5 | unit |
| AC-7 | Given 진행 중 작업이 있음, Then 5초 뒤 다시 불러오고, 다시 불러온 결과가 모두 끝 상태면 더 부르지 않는다 | R6 | unit |
| AC-8 | Given 작업 0개 / 401 / 500, Then 각각 "아직 분석한 영상이 없어요" / "로그인하면 최근 작업이 여기에 보여요" / "작업 목록을 불러오지 못했어요" | R7 | unit |
| AC-9 | Given 목록, Then 복사 형식 안내 문구가 보인다 | R8 | unit |
| AC-10 | Given 로그인 상태에서 파일을 제출함, When 홈으로 돌아오면, Then 그 작업 행이 목록 맨 위에 있다 | R1, R4 | e2e |

## 계약
[contract.md](contract.md).

## 데이터 변경
없음.

## 범위 밖
- 썸네일, 소요 시간·예상 남은 시간, 대기열 순번, 우선 분석, 전체 히스토리 페이지·페이지네이션 (Post-MVP)
- 곡 수 표시 — 트랙이 생기는 012에서 `trackCount` 추가, 013에서 표시

## 미결 사항
없음.

## 검증 기록
- 날짜: 2026-10-10. 커밋 범위 `22a2a50..0eda1fc` (문서 갱신 1개 + 구현 T1~T10 10개). 시작 커밋 `22a2a50`.
- 백엔드: `ruff check`·`ruff format --check`·`mypy` 통과, unit `139 passed`, integration `48 passed`(010 추가 5), 전체 게이트 `187 passed`
  (라인·브랜치 TOTAL 875 stmts / 124 branches, Miss 0, 파일 전부 100% — `api/routers/jobs.py` 89/0/16/0, `api/schemas.py` 63/0/0/0),
  e2e(`pytest -m e2e`) `3 passed`.
- 프론트엔드: `pnpm lint`·`pnpm typecheck` 통과, Vitest `12 files, 63 passed`, 라인·브랜치·함수·구문 100%
  (Statements 152/152, Branches 133/133, Functions 40/40, Lines 137/137; `job-list.tsx` 51/51·59/59·17/17·44/44),
  `pnpm build` 통과 (`/` 정적 페이지), Playwright `10 passed` (auth 2·data-root 2·job-list 1·login 2·shell 2·submit 1, 연속 4회 실행 모두 통과).

| AC | 테스트 | 결과 |
|---|---|---|
| AC-1 | test_job_list.py::test_list_jobs_returns_my_jobs_newest_first, ::test_list_jobs_counts_chunk_progress_without_a_query_per_job | PASSED |
| AC-2 | test_job_list.py::test_list_jobs_caps_at_twenty_and_reports_total | PASSED |
| AC-3 | test_job_list.py::test_list_jobs_excludes_other_users_jobs | PASSED |
| AC-4 | test_job_list.py::test_list_jobs_without_auth_returns_401 | PASSED |
| AC-5 | job-list.test.tsx › renders a row per job with status and progress, …falls back for a missing title, platform, progress and duration, and labels partial and failed jobs / page.test.tsx › shows the intro, the submit panel and the recent jobs without a song table | PASSED |
| AC-6 | job-list.test.tsx › opens a job from its row | PASSED |
| AC-7 | job-list.test.tsx › refreshes every five seconds until all jobs finish, …stops refreshing and ignores a late answer after unmounting, …clears its refresh timer when unmounted | PASSED |
| AC-8 | job-list.test.tsx › shows empty, signed-out, and error states, …switches to the error state and stops refreshing when a refresh fails | PASSED |
| AC-9 | job-list.test.tsx › explains the copy format | PASSED |
| AC-10 | e2e/job-list.spec.ts › shows the file just submitted at the top of the list | PASSED |

- 계약 대조: `GET /jobs`(`@router.get("")`, `JobListOut`·`JobSummaryOut`·`JobProgressOut`, camelCase alias, `status: SourceStatus`, `platform: Platform | None`,
  `createdAt`·`updatedAt` UTC `Z`, `created_at DESC, id DESC LIMIT 20`, 청크 집계는 `IN (…) GROUP BY source_id` 한 번 — 요청당 쿼리 3개),
  `JobList`(로딩·401·실패·0개·정상 문구, 행 `role="link"`·`tabIndex=0`·클릭/Enter, 플랫폼 배지, 상태·진행 바(`role="progressbar"`), 길이 내림, 5초 `setTimeout`
  갱신·언마운트 정리, 복사 형식 안내), 홈의 `<JobList />` — 코드와 일치. 도메인 계약·ERD 변경 없음. CONTRIBUTING.md 3.1: diff에 `Any`·`any`·`@ts-ignore`·
  `type: ignore`·hex 색·문자열 상태 리터럴(백엔드는 enum) 없음, `as const`만 있음(단언 아님). 응답 본문은 `isJobListBody` 가드로 좁힘. 새 추상화 없음.
- 구현 중 보정: (1) SQLite가 시간대 없는 UTC를 돌려줘 `createdAt`이 `Z` 없이 나가면 브라우저가 로컬 시각으로 잘못 읽는다 — 계약에 "UTC `Z`"를 명시하고
  `UtcDateTime`(응답 스키마 전용)으로 맞췄다. (2) T1이 `LIMIT`·`user_id` 조건을 처음부터 구현해 T2·T3·T4는 확인 테스트(RED N/A)다 — `.limit(...)`을 빼거나
  `user_id` 조건을 바꾸면 각각 실패함을 확인했다. (3) 홈 `page.test.tsx`는 `JobList`가 `fetch`를 부르므로 `fetch` 목을 추가했다. (4) e2e의 `silentWav`는
  `frontend/e2e/silent-wav.ts`로 옮겨 두 스펙이 공유한다.
- 데이터 격리: e2e·백엔드 e2e 전체 실행 전후 `data/sources`(및 `1`, `1/upload`) 수정 시각이 그대로다 (Sep 7 14:18 / Oct 10 14:17). 실행 전 `data/setlister.db`에 작업 행 없음.
- 화면 확인 (Playwright Chromium 스크립트, 로그인 쿠키는 e2e CLI 토큰, 백엔드는 임시 DB에 작업 6개를 직접 넣어 띄움 — 진행 중 2/5·대기 중(제목·플랫폼 없음)·
  파일 업로드 추출 중·완료·부분 완료·실패): 라이트 1280px(`home-list-light.png`), 다크 1280px(`home-list-dark.png`), 375px(`home-list-375.png`, 가로 스크롤 0,
  행이 제목 → 배지·상태·길이 줄로 쌓임), 빈 상태(`home-empty.png`, 라우트 mock `{total:0,jobs:[]}`), 비로그인·500 상태도 확인(라우트 mock). 시각은 로컬(UTC+9) 표시.
  콘솔: 로그인 상태 화면 error·warning 없음. 비로그인·500 화면의 "Failed to load resource … 401/500"은 의도한 응답에 대한 브라우저 네트워크 로그.
  스크린샷은 커밋하지 않음(`/private/tmp/…/scratchpad/010/`). 확인 못 함: 실제 YouTube 작업이 목록에서 진행 바가 올라가는 모습(e2e는 네트워크를 쓰지 않고, 진행 중 행은 DB에 직접 넣은 값),
  행을 실제로 눌러 `/jobs/N`에 가는 화면(그 화면은 011 범위라 아직 없다 — 단위 테스트의 `router.push` 호출만 검증).
- 알려진 잔여: AC-10 e2e는 같은 e2e 사용자·DB를 쓰는 `submit.spec.ts`와 병렬로 돈다. 두 스펙이 1초 안에 겹치면 "맨 위"가 뒤바뀔 수 있다(연속 4회 통과).

