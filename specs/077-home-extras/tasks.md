# 077 태스크

규칙: 태스크 하나 = 한 문장 동작 하나 = 테스트 함수 1~2개 = 소스 파일 1~2개 = 커밋 하나
(CONTRIBUTING.md 5.1). 모든 수용 기준은 아래 표에서 태스크 하나 이상에 연결돼야 한다.

공통
- **구현은 Codex**(codex-relay). 문서(PRD FR-23·24, DESIGN.md 11장·아이콘 규칙, 계약 색인)는 스펙 정의 커밋 `f58c055`에서 이미 갱신했다. `담당: Claude` 태스크는 없다.
- 백엔드 VERIFY: `uv run ruff check . && uv run ruff format --check . && uv run mypy && uv run pytest` (커버리지 100% 게이트 포함).
- 프런트 VERIFY: `pnpm --dir frontend lint && pnpm --dir frontend typecheck && pnpm --dir frontend test`
  (Node 22: 명령 앞에 `PATH=$HOME/.nvm/versions/node/v22.21.1/bin:$PATH`). e2e 태스크(T13)는 `pnpm --dir frontend test:e2e e2e/home-extras.spec.ts`도.
- 값·문구·클래스·아이콘 이름은 [contract.md](contract.md)에서 **그대로 복사**한다. 색은 토큰 클래스만(hex 금지 — `no-color-literals.test.ts`).
  버튼·입력칸·링크 클래스는 `frontend/src/components/ui.ts` 상수를 쓴다(`ui-classes.test.ts`가 `bg-primary`+`text-on-primary` 복사본을 막는다).
- 아이콘 확인은 `container.querySelector(...)` 대신 이름으로 찾은 요소 안의 `svg[aria-hidden="true"]`로 한다(예: `within(button).getByRole(...)`이 아니라
  `button.querySelector('svg[aria-hidden="true"]')`가 not null). 아이콘이 이름을 바꾸지 않는지는 `getByRole("button", { name: "붙여넣기" })`처럼 **정확한 이름**으로 찾아서 확인한다.
- 백엔드 테스트는 기존 `tests/test_job_list.py`의 픽스처·헬퍼(로그인 클라이언트, 작업·트랙 만들기)를 그대로 쓴다. 실제 `data/`를 건드리지 않는다.
- 접근 가능한 이름은 계약이 바꾸라고 한 것 말고는 바꾸지 않는다. 기존 e2e 셀렉터: 탭 "YouTube 링크"·"파일 업로드", 버튼 "분석 시작"·"붙여넣기", 라벨 "파일 선택",
  영역 "최근 작업"·"분석 결과", 텍스트 `/^총 \d+건$/`, `heading level 1`, `getByText("분석 결과")`(셸).

## 기존 테스트 변경
- T7: `frontend/src/components/submit-panel.test.tsx:343` `getByText("최대 500MB · 영상 또는 오디오 파일")` 기대 → 없어야 한다(겹친 옛 문구를 지움, R6).
- T9: `frontend/src/components/job-list.test.tsx:100` 격자 클래스 `…_11rem_7rem_6rem]` → `…_11rem_8rem_6rem]`, `:104` 머리 칸 "길이" → "길이 / 걸린 시간"(R5).
- T10: 같은 파일 `:75` `toHaveBeenCalledWith("http://localhost:8000/jobs", …)` → `"http://localhost:8000/jobs?limit=5&offset=0"`(R7). 자동 갱신 표시 주변 기대(`:376` 근처)가
  점 span(`rounded-full bg-secondary`)을 확인한다면 `RefreshCw` 아이콘(`svg[aria-hidden]`)으로 바꾼다.
  - (2026-12-04 Codex STOPPED 뒤 보완) 머리 줄에 `next/link`가 늘 생기면서, Next `Link`가 jsdom에서 만드는 내부 타이머 때문에
    "clears its refresh timer when unmounted"의 `vi.getTimerCount()` 기대(1 → 0)가 2가 된다. **기대값은 바꾸지 않는다.** 대신 job-list.test.tsx 맨 위에
    `vi.mock("next/link", () => ({ default: ({ href, children, ...rest }: ComponentProps<"a">) => <a href={href} {...rest}>{children}</a> }))` 식으로
    `next/link`를 평범한 `<a>`로 흉내 낸다(이 파일은 Link의 프리페치가 아니라 목록 동작을 검사한다). 타입은 `any` 없이.
  - `getAllByRole("link")`로 작업 행을 세는 기존 테스트는 "전체 기록" 링크까지 세게 되므로, 행을 찾는 셀렉터를 좁혀도 된다(예: 이름에 `#<jobId>`가 들어간 링크, 또는 `name: /결과 보기/`가 아닌 행 `role="link"` 중 `tabIndex=0`). 기대하는 행 수·순서는 바꾸지 않는다.
- T12: `frontend/src/components/sidebar.test.tsx`의 "marks the result menu as the current page on a result page"(링크가 없다는 기대)와
  "disables the result menu with a tooltip outside result pages"(비활성·title 기대) → `/jobs` 링크이고 결과·목록 경로에서 현재, 그 밖에선 현재 아님(R8).

## 수용 기준 → 태스크

| AC | 태스크 |
|---|---|
| AC-1 | T1 |
| AC-2 | T1 |
| AC-3 | T2 |
| AC-4 | T2 |
| AC-5 | T5 |
| AC-6 | T5 |
| AC-7 | T6 |
| AC-8 | T9 |
| AC-9 | T4 |
| AC-10 | T7 |
| AC-11 | T10 |
| AC-12 | T11 |
| AC-13 | T11 |
| AC-14 | T12 |
| AC-15 | T3, T6, T7, T8, T10, T11, T12 |
| AC-16 | T13 |
| AC-17 | (기존 Playwright 전체 — T13 VERIFY와 spec-verify) |
| AC-18 | (문서 — 스펙 정의 커밋에서 갱신, spec-verify에서 확인) |
| AC-19 | T14, (설계 대조 점검·spec-verify 스크린샷) |

## 태스크

### T1 `GET /jobs/stats`가 내 영상 수·곡 수·분석 중 작업 수를 준다
- 담당: Codex
- AC: AC-1, AC-2
- 테스트: integration — tests/test_job_stats.py (새 파일. `test_stats_count_only_my_jobs`: AC-1의 작업·트랙 구성(A: done 2·partial 1·failed 1·segmenting 1, song 4·chapter 1, B의 작업·트랙도 만듦)에서 `{"videoCount":3,"songCount":4,"activeCount":1}`; `test_stats_require_login`: 비로그인 401)
- 수정 파일: src/setlister/api/routers/jobs.py, src/setlister/api/schemas.py
- 메모: 계약 "`GET /jobs/stats`". 라우트는 `@router.get("/{job_id}")`보다 **위**. `JobStatsOut`은 `JobListOut` 근처에, camelCase alias + `populate_by_name=True`.
  끝나지 않은 상태 묶음은 이미 있는 `_PIPELINE_STAGES`를 쓴다. 곡 수는 `TrackRecord`를 `SourceRecord`와 join해 `user_id`로 거른다.
- 커밋: feat(api): add job stats for the home overview
- [x] RED (라우트 없음 → 422)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (3011bbe)

### T2 `GET /jobs`가 `limit`·`offset`으로 페이지를 나눈다
- 담당: Codex
- AC: AC-3, AC-4
- 테스트: integration — tests/test_job_list.py (`test_list_pages_with_limit_and_offset`: 작업 25개, `?limit=10&offset=20` → total 25·jobs 5개가 최신순 21~25번째, 매개변수 없이 20개; `test_list_rejects_out_of_range_paging`: `limit=0`·`limit=101`·`offset=-1` 각각 422)
- 수정 파일: src/setlister/api/routers/jobs.py
- 메모: 계약 "`GET /jobs` (변경)". `JOB_LIST_LIMIT`를 `JOB_LIST_DEFAULT_LIMIT = 20`·`JOB_LIST_MAX_LIMIT = 100`으로 바꾸고, 그 이름을 쓰는 다른 곳(테스트 포함)이 있으면 `grep`으로 찾아 함께 고친다(테스트 파일은 이 태스크의 테스트 파일만 허용 — 다른 파일이 쓰면 STOPPED로 보고).
  `from fastapi import Query`. 청크·트랙 집계는 지금처럼 가져온 행의 id로만.
- 커밋: feat(api): page the job list with limit and offset
- [x] RED (페이지 매개변수 무시·422 대신 200)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (15a9044)

### T3 아이콘 라이브러리와 아이콘 크기 상수가 있다
- 담당: Codex
- AC: AC-15
- 테스트: unit — frontend/src/components/ui.test.ts (`it("has an icon size class", …)`: `ICON === "size-4 shrink-0"`)
- 수정 파일: frontend/src/components/ui.ts, frontend/package.json
- 메모: `PATH=… pnpm --dir frontend add --save-exact lucide-react`로 추가한다(`pnpm-lock.yaml`은 자동 갱신, 함께 커밋). 버전 범위 기호(`^`)가 없어야 한다. 계약 "`ui.ts` 추가 상수".
  이 태스크에서는 아이콘을 아직 화면에 붙이지 않는다.
- 커밋: build(frontend): add lucide-react and an icon size class
- [x] RED (ICON 없음)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (9697638)

### T4 `formatElapsed`가 걸린 시간을 초·분·시간으로 쓴다
- 담당: Codex
- AC: AC-9
- 테스트: unit — frontend/src/lib/format.test.ts (`it("formats an elapsed time", …)`: 45 → "45초", 78 → "1분 18초", 3725 → "1시간 2분", 77.6 → "1분 18초")
- 수정 파일: frontend/src/lib/format.ts
- 메모: 계약 "`lib/format.ts` 추가". 기존 `formatDuration`은 바꾸지 않는다.
- 커밋: feat(ui): format elapsed times
- [x] RED (formatElapsed 없음)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (f9eefe0)

### T5 홈 머리의 서버 배지가 `/health` 결과와 분석 중 작업 수를 보인다
- 담당: Codex
- AC: AC-5, AC-6
- 테스트: unit — frontend/src/components/home-header.test.tsx (새 파일. `it("shows the server as connected with the active job count", …)`: `/health` 200 `{status:"ok"}`, 통계 `activeCount` 2 → "분석 서버 연결됨"·"· 분석 중 2개", 다른 렌더에서 0 → "· 진행 중인 작업 없음";
  `it("shows checking, then a connection error", …)`: 응답 전 "분석 서버 확인 중", `/health` 예외 또는 500 → "분석 서버에 연결할 수 없어요"가 `text-error`)
- 수정 파일: frontend/src/components/home-header.tsx
- 메모: 계약 "`HomeHeader`". `fetch`는 URL로 나눠 흉내 낸다(`vi.fn((url) => url.endsWith("/health") ? … : …)`). 통계 가드 `isJobStats`는 이 파일 안에(`isRecord` 사용).
  이 태스크에서는 배지와 `children`만 — 통계 카드는 T6. 배지 `p`는 `role="status"`.
- 커밋: feat(ui): show the analysis server status on the home header
- [x] RED (home-header 없음)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (0a3866e)

### T6 홈 히어로 오른쪽에 내 기록 카드가 실제 집계로 보인다
- 담당: Codex
- AC: AC-7, AC-15
- 테스트: unit — frontend/src/components/home-header.test.tsx (`it("shows my totals in a card", …)`: 통계 `songCount` 1234·`videoCount` 7 → 영역 "내 기록" 안에 "지금까지 정리한 곡"·"1,234"·"분석한 영상"·"7", 두 라벨 앞 `svg[aria-hidden="true"]`;
  `it("hides the card and job count when stats are unavailable", …)`: 통계 401 → 영역 "내 기록" 없음, 배지에 "분석 중"·"진행 중인 작업 없음" 없음), frontend/src/app/page.test.tsx (기존 `h1`·설명 테스트가 그대로 통과 — `HomeHeader` 안으로 옮겨도)
- 수정 파일: frontend/src/components/home-header.tsx, frontend/src/app/page.tsx
- 메모: 계약 "`HomeHeader`" 트리와 "홈". `page.tsx`의 `<header className="flex flex-col gap-4">`를 `<HomeHeader>`로 바꾸고 `h1`·`p`는 그대로 children. 아이콘 `Music`·`Film`.
  page.test.tsx는 fetch가 영원히 응답하지 않게 이미 흉내 내므로 고치지 않아도 될 것이다(고쳐야 하면 STOPPED).
- 커밋: feat(ui): show my totals beside the home hero
- [x] RED (영역 "내 기록" 없음)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (76cdc00)

### T7 제출 패널이 다른 플랫폼 칩과 가창 구간 안내를 보이고 겹친 문구가 없다
- 담당: Codex
- AC: AC-10, AC-15
- 테스트: unit — frontend/src/components/submit-panel.test.tsx (`it("shows the coming-soon platforms and the singing detection note", …)`: 링크 탭에 "치지직·트위치 지원 예정"이 `aria-disabled="true"`, "가창 구간 자동 감지 · 기본 적용"·"토크·BGM 구간을 나눠 노래 구간만 트랙 후보로 만들어요" 보임, 파일 탭에서도 안내 보임;
  `it("puts icons on the tabs and buttons without changing their names", …)`: 탭 "YouTube 링크"·"파일 업로드", 버튼 "붙여넣기"·"분석 시작"을 정확한 이름으로 찾고 각각 안에 `svg[aria-hidden="true"]`)
- 수정 파일: frontend/src/components/submit-panel.tsx
- 메모: 계약 "제출 패널"과 아이콘 표(탭 `Link2`/`Upload` — `TABS` 배열에 아이콘 컴포넌트를 더해도 된다, `ClipboardPaste`, `AudioLines`, `Lock`, `AudioWaveform`). 탭 버튼 클래스에 `inline-flex items-center justify-center gap-2` 추가.
  "기존 테스트 변경" T7 항목(옛 문구 기대 → 없음). 칩은 `span`이고 `tabIndex` 없음.
- 커밋: feat(ui): add the platform chip and singing detection note to the submit panel
- [x] RED (안내·칩·아이콘 없음)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (3e69995)

### T8 분석 모델 카드 제목 앞에 아이콘이 있다
- 담당: Codex
- AC: AC-15
- 테스트: unit — frontend/src/components/analysis-model-card.test.tsx (`it("puts an icon before the heading", …)`: `getByRole("heading", { name: "분석 모델" })` 안에 `svg[aria-hidden="true"]`, h2가 `flex items-center gap-2`)
- 수정 파일: frontend/src/components/analysis-model-card.tsx
- 메모: 아이콘 표 `SlidersHorizontal` `size-5 shrink-0 text-secondary`. 나머지 카드는 그대로.
- 커밋: feat(ui): add an icon to the model card heading
- [x] RED (제목 아이콘 없음)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (874427c)

### T9 작업 행에 작업 번호와 끝난 작업의 걸린 시간이 보인다
- 담당: Codex
- AC: AC-8
- 테스트: unit — frontend/src/components/job-list.test.tsx (`it("shows the job number and how long finished jobs took", …)`: `jobId` 12 행 날짜 줄에 "#12"; `done` 작업 `createdAt` "2026-12-01T00:00:00Z"·`updatedAt` "2026-12-01T00:01:18Z" → "걸린 시간 1분 18초"; `segmenting`·`failed` 행엔 "걸린 시간" 없음)
- 수정 파일: frontend/src/components/job-list.tsx
- 메모: 계약 "작업 목록"의 `updatedAt`·격자·머리 칸·날짜 줄·길이 칸 항목. 테스트 픽스처 작업들에 `updatedAt`을 더해야 가드를 통과한다(같은 파일 안). "기존 테스트 변경" T9 항목.
- 커밋: feat(ui): show job numbers and elapsed times in the job list
- [x] RED (#번호·updatedAt 검증 없음)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (beb6ed9)

### T10 홈 목록이 최근 5개만 부르고 전체 기록 링크와 아이콘을 보인다
- 담당: Codex
- AC: AC-11, AC-15
- 테스트: unit — frontend/src/components/job-list.test.tsx (`it("asks for five jobs and links to the full history", …)`: `JobList`(기본 variant)가 `http://localhost:8000/jobs?limit=5&offset=0`을 부르고 링크 "전체 기록"의 `href`가 `/jobs`이며 링크 안 `svg[aria-hidden="true"]`;
  `it("marks the refresh note and the copy note with icons", …)`: "5초마다 자동 갱신"·안내 줄 각각 옆에 `svg[aria-hidden="true"]`)
- 수정 파일: frontend/src/components/job-list.tsx
- 메모: 계약 "작업 목록" 표의 `recent` 열. `variant` prop을 이 태스크에서 도입하되 `all` 동작은 T11. "기존 테스트 변경" T10 항목.
- 커밋: feat(ui): limit the home job list and link to the full history
- [x] RED (limit·offset·아이콘 없음)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (f4d0b6d)

### T11 `/jobs` 전체 작업 기록 화면이 20개씩 페이지를 넘긴다
- 담당: Codex
- AC: AC-12, AC-13, AC-15
- 테스트: unit — frontend/src/components/job-list.test.tsx (`it("pages through all jobs", …)`: `variant="all"`, total 45 → 영역 "전체 작업", "1 / 3 페이지", "이전" 비활성, "다음" 누르면 `…/jobs?limit=20&offset=20` 호출과 "2 / 3 페이지";
  `it("disables next on the last page", …)`), frontend/src/app/jobs/page.test.tsx (새 파일. `heading level 1` "전체 작업 기록"과 영역 "전체 작업")
- 수정 파일: frontend/src/components/job-list.tsx, frontend/src/app/jobs/page.tsx
- 메모: 계약 "작업 목록"의 `all` 열·페이지 이동, "전체 기록 화면". `app/jobs/[jobId]/page.tsx`와 함께 쓰는 방식은 `frontend/node_modules/next/dist/docs/`에서 확인.
  page.test.tsx는 `next/navigation`의 `useRouter`를 기존 job-list 테스트처럼 흉내 내고 fetch는 응답하지 않게 둔다.
  T10 검토 보완: "5초마다 자동 갱신"을 감싼 `span`에 `inline-flex items-center gap-1.5`를 더한다(계약 "작업 목록" 자동 갱신 항목). T10이 남긴 `void variant;` 자리를 실제 `all` 동작으로 바꾼다. 테스트에 `inline-flex` 클래스 확인 한 줄을 더한다.
- 커밋: feat(ui): add the full job history page
- [x] RED (전체 작업 영역·/jobs page 없음)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (5165df0)

### T12 사이드바 "분석 결과"가 전체 기록 링크이고 메뉴에 아이콘이 있다
- 담당: Codex
- AC: AC-14, AC-15
- 테스트: unit — frontend/src/components/sidebar.test.tsx (`it("links the result menu to the job history and marks it current there", …)`: 경로 `/jobs`·`/jobs/3`에서 링크 "분석 결과" `href="/jobs"`·`aria-current="page"`, `/`에서 현재 아님;
  `it("puts icons on the menu items", …)`: 링크 "업로드 & 분석"·"분석 결과" 각각 안에 `svg[aria-hidden="true"]`)
- 수정 파일: frontend/src/components/sidebar.tsx
- 메모: 계약 "사이드바". "기존 테스트 변경" T12 항목(옛 두 테스트를 새 동작으로 바꾼다). 클래스는 "업로드 & 분석" 링크와 같게.
- 커밋: feat(ui): link the result menu to the job history
- [x] RED (링크·메뉴 아이콘 없음)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (091f09a)

### T13 실제 서버로 홈 배지·내 기록 카드와 전체 기록 이동이 된다
- 담당: Codex
- AC: AC-16
- 테스트: e2e — frontend/e2e/home-extras.spec.ts (새 파일. 로그인한 e2e 사용자로 홈: "분석 서버 연결됨"과 영역 "내 기록"; 링크 "전체 기록" 클릭 → URL `/jobs`, `heading level 1` "전체 작업 기록", 영역 "전체 작업"에 행(작업이 없으면 기존 e2e 헬퍼로 파일 작업을 하나 만든다 — `e2e/home.spec.ts` 방식))
- 수정 파일: frontend/e2e/home-extras.spec.ts, frontend/e2e/job-list.spec.ts
  - 기존 테스트 변경(AC-17 예외): `frontend/e2e/job-list.spec.ts:19` `list.getByRole("link").first()` → `list.getByRole("link").filter({ hasNotText: "전체 기록" }).first()`. "전체 기록" 링크가 영역 안 행들보다 앞에 있어 첫 링크가 되기 때문이다. 기대(`toContainText(name)`)와 주석의 뜻은 그대로, 주석에 "전체 기록 링크는 뺀다"를 덧붙인다.
  - 유형: 확인 테스트 — T5·T6·T10·T11 뒤 처음부터 통과한다. 가드 확인: "전체 작업 기록" 기대 문구를 한 글자 바꿔 실패를 확인하고 되돌린다(보고서에 적기).
- 메모: 로그인·작업 만들기는 `e2e/home.spec.ts`·`e2e/finished-job.ts`의 방식을 그대로 쓴다. VERIFY에 `pnpm --dir frontend test:e2e e2e/home-extras.spec.ts`와 전체 `pnpm --dir frontend test:e2e`(기존 스펙 셀렉터 변경 없이 통과, AC-17).
  8000·3000 포트가 다른 프로세스에 쓰이고 있으면 STOPPED로 보고한다(끄지 않는다).
- 커밋: test(e2e): check the home overview and the job history page
- [x] RED N/A (확인 테스트, 가드: 기대 문구 한 글자 변경 → 1 failed)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (d66e909)

### T14 fix: 작업 목록 안내 줄이 좁은 화면에서 한 문장으로 이어진다
- 담당: Codex
- AC: AC-19
- 테스트: unit — frontend/src/components/job-list.test.tsx (`it("keeps the copy note as one sentence beside its icon", …)`: 안내 `p`의 자식이 정확히 두 개(`svg[aria-hidden="true"]`와 `span`)이고, `span`의 글자가 "결과는 00:14:32 아티스트 - 곡명 형식으로 복사할 수 있어요"이며 그 안에 `code`가 있다; `p`가 `flex`·`items-start`·`gap-2`)
- 수정 파일: frontend/src/components/job-list.tsx
- 메모: 계약 아이콘 표 "작업 목록 안내 줄 앞" 행(2026-12-04 설계 대조 점검 보완). 375px 스크린샷에서 flex가 "결과는"·코드·"형식으로…"를 세 칸으로 나눴다. 문구·`code` 클래스는 그대로. 기존 "explains the copy format" 테스트는 통과해야 한다.
- 커밋: fix(ui): keep the job list copy note on one line flow
- [x] RED (자식이 글자 조각으로 나뉨)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (ca1b301)
