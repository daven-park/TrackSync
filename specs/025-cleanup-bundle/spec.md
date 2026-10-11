---
id: "025"
title: 정리 묶음 — 소유권 확인 공유 · hoursFor 이름 · 업로드 단계 · 로그인 화면 셸
status: Done
milestone: M2
domains: [IDN, ING, UI]
prd: [FR-01, FR-06, NFR-03, NFR-09, NFR-11]
depends_on: ["001", "006", "008", "011", "013", "014", "024"]
---

# 025 정리 묶음

## 배경
스펙 하나로 만들 만큼 크지 않은 어긋남 네 개를 한 스펙으로 묶어 고친다. 1·2는 동작을 바꾸지 않는 리팩터링(NFR-11)이고, 3·4만 사용자에게 보이는 동작이 바뀐다.

1. **소유권 확인이 세 곳에 복사돼 있다.** `if source is None or source.user_id != user.id: raise HTTPException(404, …)`가
   `api/routers/jobs.py`(`get_job_status`), `api/routers/timeline.py`(`get_timeline`), `api/routers/tracks.py`(`_owned_job`, 라우트 3개가 씀)에 있다.
   한 곳만 고치면 나머지가 어긋나는 보안 규칙(NFR-03)인데 복사본이다.
2. **`useHoursFor`는 훅이 아닌데 이름이 `use`로 시작한다.** `frontend/src/lib/timecode.ts`의 순수 함수인데 `react-hooks/rules-of-hooks`가 훅으로 읽는다.
   그래서 `lib/export.ts`가 `useHoursFor as hoursFor`로 별칭을 붙이고 사유 주석을 달고 있다.
3. **업로드 작업의 `steps`에 "다운로드"가 있다.** 업로드는 다운로드를 거치지 않는다 (`queued` → `extracting_audio`, `ingest/pipeline.py`의 `run_upload_job`).
   그런데 `GET /jobs/{id}`의 `steps`(`api/routers/jobs.py`의 `_steps`)는 플랫폼을 구분하지 않아, 결과 화면이 업로드 작업에도 "다운로드"를 보여주고
   `extracting_audio`부터 ✓를 준다 (024 "범위 밖"에 적어 둔 것).
4. **로그인 화면이 앱 셸 안에 그려진다.** `RootLayout`(`frontend/src/app/layout.tsx`)이 모든 라우트를 사이드바 + 상단바로 감싼다. `/login`에서도 로고가
   두 번(사이드바, 소개 패널) 나오고, 상단바가 지금 보고 있는 페이지로 가는 "로그인" 링크를 보여준다.

## 사용자 스토리
- 개발자로서 작업 소유권 규칙이 한 곳에 있길 원한다. 규칙을 바꿀 때 라우트마다 찾아다니지 않도록.
- 영상을 업로드한 사용자로서 내 작업에 하지 않는 "다운로드" 단계가 보이지 않길 원한다.
- 로그인하러 온 사용자로서 메뉴 없는 깔끔한 로그인 화면을 보길 원한다.

## 요구사항
- R1. 작업 소유권 확인(없거나 남의 작업이면 404)은 api 계층의 FastAPI 의존성 하나로 구현하고, `GET /jobs/{id}`·`GET /timeline/{id}`·`POST /jobs/{id}/tracks`·
  `PATCH`·`DELETE /jobs/{id}/tracks/{trackId}`가 그것을 쓴다. 모든 라우트의 상태 코드와 `detail` 문자열은 그대로다 (NFR-03, NFR-11).
- R2. 소유권 비교(`.user_id != user.id`)가 그 의존성 밖에 다시 생기면 테스트가 실패한다 (NFR-11).
- R3. `frontend/src/lib/timecode.ts`의 `useHoursFor`는 `hoursFor`로 이름을 바꾸고, 호출하는 곳 전부와 `lib/export.ts`의 별칭·주석을 정리한다. 동작은 그대로다 (NFR-11).
- R4. `GET /jobs/{id}`의 `steps`는 `platform`이 `upload`면 3개(대기열 등록, 오디오 추출, 세그먼트 생성), `youtube`와 `platform`이 null인 작업(005 이전)은 지금처럼 4개다.
  `done`은 024와 같은 규칙(그 단계가 끝났을 때만 true)이다 (FR-06).
- R5. 결과 화면의 진행 바는 받은 `steps` 개수를 그대로 분모로 쓴다 — 업로드의 3단계에서 `finished / 3`이다. 프론트엔드 변경은 없다 (FR-06).
- R6. `/login`은 사이드바와 상단바 없이 그려진다. 소개 패널의 로고는 남는다 (FR-01).
- R7. `/login` 이외의 모든 라우트는 지금과 같은 셸(사이드바 + 상단바)과 같은 배치(375px·데스크톱)를 가진다 (FR-01, NFR-09).

## 수용 기준
수용 기준 하나 = 테스트 하나 이상. 티어는 CONTRIBUTING.md 5.2 기준.

| ID | 수용 기준 (Given / When / Then) | 요구사항 | 티어 |
|---|---|---|---|
| AC-1 | Given 로그인했고 작업이 없는 id와 다른 사용자의 작업 id, When `GET /jobs/{id}`·`POST·PATCH·DELETE /jobs/{id}/tracks…`, Then 둘 다 404이고 `detail`은 `no job with that id`다 | R1 | integration |
| AC-2 | Given 같은 상황, When `GET /timeline/{id}`, Then 둘 다 404이고 `detail`은 `no video with that id`다 | R1 | integration |
| AC-3 | Given 비로그인, When 위 라우트 5개를 부르면, Then 소유권 판단 전에 401이다 (없는 id여도) | R1 | integration |
| AC-4 | Given `src/setlister` 소스, When `.user_id != ` 비교를 찾으면, Then `api/ownership.py` 한 파일에만 있다 | R2 | unit |
| AC-5 | Given `frontend/src`, When 훅 이름이 아닌 `useHoursFor` 식별자를 찾으면, Then 없고 `timecode.ts`는 `hoursFor`를 내보내며 `lint`(react-hooks 규칙 포함)가 통과한다 | R3 | unit |
| AC-6 | Given `hoursFor`, When 기간이 있거나 없는 입력 다섯 가지를 넣으면, Then 값은 013의 `useHoursFor` 때와 같다 | R3 | unit |
| AC-7 | Given `platform = upload`인 작업의 상태 7가지, When `GET /jobs/{id}`, Then `steps`의 라벨은 `[대기열 등록, 오디오 추출, 세그먼트 생성]`이고 `done`은 `queued` `[F,F,F]`·`downloading` `[T,F,F]`·`extracting_audio` `[T,F,F]`·`segmenting` `[T,T,F]`·`done`/`partial` `[T,T,T]`·`failed` `[F,F,F]`이다 | R4 | integration |
| AC-8 | Given `platform = youtube`인 작업과 `platform`이 null인 작업, When `GET /jobs/{id}`, Then `steps` 라벨은 4개 그대로이고 `done`은 024 표 그대로다 | R4 | integration |
| AC-9 | Given `extracting_audio`, 단계 3개 중 1개 완료인 응답, Then 진행 바는 `aria-valuenow=1`·`aria-valuemax=3`·너비 33.3…%이고 목록은 3줄이며 "다운로드"가 없다 | R5 | unit |
| AC-10 | Given 경로 `/login`, When 앱 셸을 그리면, Then 자식만 그려지고 "주 메뉴" 내비게이션·상단바(banner)·로그인/로그아웃 동작이 없다 | R6 | unit |
| AC-11 | Given 경로 `/`와 `/jobs/1`, When 앱 셸을 그리면, Then 사이드바·상단바·자식이 모두 그려진다 | R7 | unit |
| AC-12 | Given 비로그인으로 1280px에서 `/login`을 열면, Then "주 메뉴" 내비게이션·banner·"로그인" 링크가 없고, 로고(`img` "TrackSync")는 하나이며, 제목과 "Google 계정으로 계속하기"가 보인다 | R6 | e2e |
| AC-13 | Given 375px에서 `/login`을 열면, Then AC-12와 같고 가로 넘침(`scrollWidth - innerWidth`)이 0이다 | R6 | e2e |
| AC-14 | Given 로그인 상태로 `/`에서 "로그아웃"을 누르면, Then `/login`으로 가고 셸이 사라진다 | R6 | e2e |
| AC-15 | Given 로그인 상태, When `/`를 375px·1280px로 열면, Then 008의 셸 e2e(`shell.spec.ts`)가 기대값 변경 없이 통과한다 | R7 | e2e |

## 계약
[contract.md](contract.md). 도메인 계약: [identity.md](../../docs/contracts/domains/identity.md#소유권-규칙-모든-도메인이-지킴),
[ingestion.md](../../docs/contracts/domains/ingestion.md#진행-표현-규칙-화면이-의존), [export.md](../../docs/contracts/domains/export.md).

## 데이터 변경
없음.

## 범위 밖
- 소유권 확인을 `GET /jobs` 목록 쿼리(`SourceRecord.user_id == user.id` 조건)까지 합치는 것 — 목록은 한 행의 판단이 아니라 쿼리 조건이다.
- 트랙(`_job_track`)·정정 기록 소유권 확인의 일반화. 한 곳에서만 쓴다.
- 로그인 외 다른 라우트를 셸에서 빼는 것. 셸 없는 라우트가 둘째로 생기면 Next.js 라우트 그룹으로 옮긴다 (contract.md의 "기법 선택").
- 업로드 작업의 목록(홈) 표시 변경. 목록은 `steps`를 쓰지 않는다.
- 이미 끝난 업로드 작업의 `failed` 상태에서 어느 단계까지 갔는지 기록하는 것 (024와 같음).

## 미결 사항
없음.

## 검증 기록
- 날짜: 2026-10-11. 커밋 범위 `ac87fb6..HEAD` (스펙·계획 문서 2개 + 구현 T1~T7 7개). 구현 시작 커밋 `ac87fb6`.
- 백엔드: `ruff check`·`ruff format --check`·`mypy` 통과, unit `187 passed`, integration `135 passed`, 전체 게이트 `322 passed, 4 deselected`
  (라인·브랜치 TOTAL 1156 stmts / 158 branches, Miss 0, 파일 전부 100% — `api/ownership.py` 16/0/2/0, `api/routers/jobs.py` 92/0/16/0, `timeline.py` 13/0/0/0, `tracks.py` 34/0/2/0),
  e2e(`pytest -m e2e`) `4 passed`.
- 프론트엔드: `pnpm lint`·`pnpm typecheck` 통과, Vitest `27 files, 163 passed`, 라인·브랜치·함수·구문 100%
  (Statements 453/453, Branches 405/405, Functions 137/137, Lines 394/394), `pnpm build` 통과, Playwright `19 passed` (29.2초; `login.spec.ts` 5개, `shell.spec.ts` 2개 포함).

| AC | 테스트 | 결과 |
|---|---|---|
| AC-1 | test_job_ownership.py::test_job_routes_answer_404_with_their_detail_for_missing_and_foreign_jobs[GET jobs, POST·PATCH·DELETE tracks] | PASSED |
| AC-2 | test_job_ownership.py::test_job_routes_answer_404_with_their_detail_for_missing_and_foreign_jobs[GET timeline] | PASSED |
| AC-3 | test_job_ownership.py::test_job_routes_answer_401_before_looking_at_the_job[5개 라우트] | PASSED |
| AC-4 | test_architecture.py::test_job_ownership_is_checked_in_one_dependency | PASSED |
| AC-5 | timecode.test.ts › hoursFor (RED에서 확인) + `rg useHoursFor frontend/src src` 결과 없음 + `pnpm lint`·`typecheck` 통과 | PASSED |
| AC-6 | timecode.test.ts › hoursFor › picks the hour format from the duration or the latest start | PASSED |
| AC-7 | test_job_status.py::test_get_job_status_lists_three_steps_for_an_upload[7개 상태] | PASSED |
| AC-8 | test_job_status.py::test_get_job_status_keeps_four_steps_for_youtube_and_unknown_platform[youtube, None] | PASSED |
| AC-9 | job-view.test.tsx › bars finished steps out of three for an upload job | PASSED |
| AC-10 | app-shell.test.tsx › renders only its children on the login page | PASSED |
| AC-11 | app-shell.test.tsx › wraps %s in the sidebar and the top bar (`/`, `/jobs/1`) | PASSED |
| AC-12 | e2e/login.spec.ts › login page has no sidebar, top bar or sign-in link and one logo at 1280px | PASSED |
| AC-13 | e2e/login.spec.ts › login page has no shell and no horizontal overflow at 375px | PASSED |
| AC-14 | e2e/login.spec.ts › logging out lands on a login page without the shell | PASSED |
| AC-15 | e2e/shell.spec.ts › 375px 배치, 1280px 사이드바 (기대값 변경 없음) | PASSED |

- 계약 대조: `api/ownership.py`의 `owned_source(missing_detail)`·`owned_job`·`owned_video`, 라우트 5개가 사용(`get_job_status`, `get_timeline`, `create_track`·`patch_track`·`remove_track`), `_owned_job` 삭제,
  timeline의 경로 매개변수 `job_id`(URL 그대로), `_steps(status, platform)`(업로드면 다운로드 제외), `hoursFor`, `AppShell`(`LOGIN_PATH`만 셸 없음), `RootLayout`의 `<body className="flex min-h-full flex-col">` — 계약과 일치.
  도메인 계약(identity·ingestion·export)·001·006·008·011·013·014·024 계약·PRD 갱신 확인. ERD 변경 없음. CONTRIBUTING.md 3.1: diff에 `Any`·`any`·`@ts-ignore`·`type: ignore`·hex 색 없음, 새 추상화는 `owned_source` 팩토리 하나(구현 하나, 호출 둘 — detail 문자열 때문).
- 알려진 동작 차이 하나(계약에 적음): `POST`·`PATCH /jobs/{id}/tracks…`가 본문도 틀리고 작업도 없거나 남의 것이면 이전 422가 이제 404다 (의존성이 본문 검증보다 먼저 풀린다). 테스트가 고정하던 값은 아니다.
- 기법(항목 4): pathname 검사(`AppShell`). 라우트 그룹은 `page.tsx`·`jobs/`를 옮겨야 해서 옛 스펙 문서 경로 표기 10곳가량이 어긋나는데 셸 없는 화면이 하나뿐이라 득이 없다. 둘째 셸 없는 라우트가 생기면 라우트 그룹으로 옮긴다.
- 데이터 격리: `data/setlister.db`의 `sources`는 실행 전후 비어 있다. e2e는 `data/e2e.db`·`data/e2e-sources`만 썼다. 화면 확인은 임시 DB `…/scratchpad/025/verify.db`(백엔드 기동 뒤 업로드 작업 1개를 직접 넣음, 임시 비밀키는 그 프로세스 환경에만).
- 화면 확인 (Playwright Chromium 스크립트, 임시 시드 DB, `pnpm build && pnpm start` 프로덕션 빌드): `login-light.png`·`login-dark.png`(1280px)·`login-375.png` — 사이드바·상단바 없음(`nav` 0, `header` 0), 로고 1개, 가로 넘침 0.
  `home-desktop.png` — 사이드바·상단바 그대로(`nav` 1, `header` 1). `upload-job-steps.png` — `extracting_audio` 업로드 작업: 단계 3줄(✓ 대기열 등록, ○ 오디오 추출, ○ 세그먼트 생성), 바 `aria-valuenow=1`·`aria-valuemax=3`, "다운로드" 없음.
  콘솔: 홈·작업 화면은 error·warning 없음. 로그인 화면은 비로그인 `GET /auth/me`의 401 때문에 브라우저가 콘솔 error 한 줄(`Failed to load resource … 401`)을 남긴다 — 008부터 있던 동작이고 이 스펙과 무관.
  확인 못 함: 홈·결과 화면의 다크·375px (이 스펙은 셸 클래스를 body에서 래퍼 div로 옮기기만 했고 `shell.spec.ts`가 375px·1280px 배치를 기대값 변경 없이 통과시킨다), 실제 업로드가 처리되며 단계가 바뀌는 모습(상태는 DB에 직접 넣은 값).
  스크린샷은 커밋하지 않음(`/private/tmp/claude-501/-Users-buschanny-toy-setlister/e6ffdbf3-799c-48db-877b-bd0e501cf4e1/scratchpad/025/`).
