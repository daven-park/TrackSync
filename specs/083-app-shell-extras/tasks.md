# 083 태스크

규칙: 태스크 하나 = 한 문장 동작 하나 = 테스트 함수 1~2개 = 소스 파일 1~2개 = 커밋 하나
(CONTRIBUTING.md 5.1). 모든 수용 기준은 아래 표에서 태스크 하나 이상에 연결돼야 한다.

공통
- **구현은 Codex**(codex-relay). 문서(PRD FR-27·28, ERD `notifications`, 계약 색인, DESIGN.md 셸)는 스펙 정의 커밋에서 갱신했다.
- 백엔드 VERIFY: `uv run ruff check . && uv run ruff format --check . && uv run mypy && uv run pytest`(커버리지 100%). 프런트 VERIFY: `pnpm --dir frontend lint && pnpm --dir frontend typecheck && pnpm --dir frontend test`(Node 22).
- 백엔드 테스트는 `tests/test_job_list.py`의 `authed_client`를 쓴다(077·081 방식). 아키텍처 가드: 새 최상위 패키지를 만들지 않는다(알림 함수는 `ingest/notifications.py`).
- 값·문구·클래스는 [contract.md](contract.md)에서 **그대로 복사**. 프런트 응답은 가드로(`as` 없음).
- 기존 셸 이름("로그아웃"·"로그인"·이메일·"업로드 & 분석"·"분석 결과"·"주 메뉴"·`banner`)과 375px 두 줄 배치(`e2e/shell.spec.ts`)는 그대로 통과해야 한다.

## 기존 테스트 변경
- T8: `frontend/src/components/topbar.test.tsx` — 상단바가 이제 `fetchServerStatus`·`fetchNotifications`도 부른다. 기존 fetch 흉내(모든 요청에 `/auth/me` 본문)와 섞이지 않게
  파일 맨 위에 `vi.mock("@/lib/server-status", () => ({ fetchServerStatus: vi.fn().mockResolvedValue("connected") }))`와 `vi.mock("./notification-bell", () => ({ NotificationBell: () => <button type="button">알림</button> }))`를 더한다. 기존 기대값은 바꾸지 않는다.
- T9: `frontend/src/components/sidebar.test.tsx` — 사이드바가 `UsageCard`를 그리므로 `vi.mock("./usage-card", () => ({ UsageCard: () => null }))`를 더한다(T10 전이면 이 흉내는 T10에서). 아이콘 반복 테스트(`:73-81`)는 메뉴 4개 모두에 적용되도록 늘려도 된다.

## 수용 기준 → 태스크

| AC | 태스크 |
|---|---|
| AC-1 | T1 |
| AC-2 | T2 |
| AC-3 | T2 |
| AC-4 | T3 |
| AC-5 | T4 |
| AC-6 | T8 |
| AC-7 | T7 |
| AC-8 | T7 |
| AC-9 | T9 |
| AC-10 | T10 |
| AC-11 | T11 |
| AC-12 | T8, T9, T12, T11 (VERIFY와 spec-verify) |
| AC-13 | (문서 — 스펙 정의 커밋에서 갱신, spec-verify에서 확인) |
| AC-14 | T13, (설계 대조 점검·spec-verify 스크린샷) |

## 태스크

### T1 작업이 끝 상태가 되면 주인에게 알림이 생긴다
- 담당: Codex
- AC: AC-1
- 테스트: integration — tests/test_notifications.py (새 파일. `test_notify_job_finished_adds_a_notice_per_terminal_status`: done·partial·failed 각각 kind가 맞고 끝 상태가 아니면 없음; `test_pipeline_notifies_on_finish_and_on_failure`: `finalize_source`(기존 `tests/test_upload_pipeline.py`의 준비 방식)와 `process_upload_job` 예외 경로에서 알림 하나씩)
- 수정 파일: src/setlister/db/models.py, src/setlister/ingest/notifications.py, src/setlister/ingest/pipeline.py
- 메모: 계약 "데이터"·"알림 만들기". 호출 위치 세 곳(`finalize_source`, 두 `except`). 기존 파이프라인 테스트는 그대로 통과해야 한다. `pytestmark = pytest.mark.integration`.
- 커밋: feat(ingest): notify the owner when a job finishes
- [x] RED (알림 없음)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (11eec4b)

### T2 내 알림을 조회하고 모두 읽음으로 바꾼다
- 담당: Codex
- AC: AC-2, AC-3
- 테스트: integration — tests/test_notifications_api.py (새 파일. `test_list_notifications_newest_first_with_unread_count`: AC-2; `test_read_all_marks_only_my_notifications`: AC-3; 비로그인 401)
- 수정 파일: src/setlister/api/routers/notifications.py, src/setlister/api/schemas.py, src/setlister/api/main.py
- 메모: 계약 "API" 알림 두 경로.
- 커밋: feat(api): list notifications and mark them read
- [x] RED (알림 API 없음)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (92d63b2)

### T3 이번 달 사용량을 준다
- 담당: Codex
- AC: AC-4
- 테스트: integration — tests/test_job_usage.py (새 파일. `test_usage_sums_this_months_finished_jobs`: AC-4 — 지난달 작업은 `created_at`을 직접 지난달로 넣는다; `test_usage_requires_login`)
- 수정 파일: src/setlister/api/routers/jobs.py, src/setlister/api/schemas.py
- 메모: 계약 "`GET /jobs/usage`". `/{job_id}` 위에 둔다(077 `/stats`와 같은 이유). 달의 시작은 `datetime.now(UTC)`의 1일 0시.
- 커밋: feat(api): report this month's analysed length
- [x] RED (usage 경로 없음)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (1bf4cf1)

### T4 서버 상태 확인을 홈 머리와 상단바가 함께 쓴다
- 담당: Codex
- AC: AC-5
- 테스트: unit — frontend/src/lib/server-status.test.ts (새 파일. 200 `{status:"ok"}` → "connected", 500·모양 다름·예외 → "down", 호출 URL `${API_URL}/health`), frontend/src/components/home-header.test.tsx (기존 테스트 그대로 통과)
- 수정 파일: frontend/src/lib/server-status.ts, frontend/src/components/home-header.tsx
- 메모: 계약 "`lib/server-status.ts`". home-header의 호출 수(2번)·기대는 그대로.
- 커밋: refactor(ui): share the server status check
- [x] RED (server-status 없음)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (3520087)

### T5 프런트가 알림을 조회하고 모두 읽음을 보낸다
- 담당: Codex
- AC: AC-7
- 테스트: unit — frontend/src/lib/notifications.test.ts (새 파일. 200 계약 예시 → 목록, 401·모양 다름·예외 → null, `markAllRead` 204 → true 그 밖 false, `credentials: "include"`, `NOTIFICATION_TEXT`가 계약과 같다)
- 수정 파일: frontend/src/lib/notifications.ts
- 메모: 계약 "`lib/notifications.ts`".
- 커밋: feat(ui): call the notifications API
- [x] RED (lib 없음)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (8316115)

### T6 프런트가 이번 달 사용량을 조회한다
- 담당: Codex
- AC: AC-10
- 테스트: unit — frontend/src/lib/usage.test.ts (새 파일. 200 `{monthSeconds: 4200}` → 4200, 401·모양 다름·예외 → null)
- 수정 파일: frontend/src/lib/usage.ts
- 메모: 계약 "`lib/usage.ts`".
- 커밋: feat(ui): fetch this month's usage
- [x] RED (lib 없음)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (f290950)

### T7 알림 종이 목록을 열고 읽음 처리한다
- 담당: Codex
- AC: AC-7, AC-8
- 테스트: unit — frontend/src/components/notification-bell.test.tsx (새 파일. `vi.mock("@/lib/notifications", …)`. `it("shows unread notices and marks them read", …)`: AC-7 — 종 이름·점, 열면 "알림 목록"의 링크 `href="/jobs/12"`·문구·제목, "모두 읽음" → `markAllRead` 호출·점 사라짐, Escape로 닫히고 포커스가 종으로;
  `it("shows an empty list", …)`: AC-8, 바깥 `mousedown`으로 닫힘)
- 수정 파일: frontend/src/components/notification-bell.tsx
- 메모: 계약 "`NotificationBell`". 아이콘 `Bell`. `next/link`는 081~080 테스트처럼 `<a>`로 흉내 내도 된다.
- 커밋: feat(ui): add the notification bell
- [x] RED (종 없음)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (beb19bb)

### T8 상단바에 서버 상태·PRO 업그레이드·알림·프로필이 있다
- 담당: Codex
- AC: AC-6, AC-12
- 테스트: unit — frontend/src/components/topbar.test.tsx (`it("shows the server status, upgrade link, bell and profile when signed in", …)`: AC-6 — "분석 서버 연결됨"(`role="status"`·`hidden md:inline-flex`), 링크 "PRO 업그레이드" `href="/pricing"`(안 글자 span `hidden sm:inline`), 버튼 "알림", 아바타 글자 "U"(user@example.com), "Free 플랜", 기존 "로그아웃"; 비로그인이면 "로그인"만)
- 수정 파일: frontend/src/components/topbar.tsx
- 메모: 계약 "상단바". 아이콘 `Sparkles`. "기존 테스트 변경" T8 항목. 이메일 숨김 규칙(375px)·로그아웃 동작 그대로.
- 커밋: feat(ui): add status, upgrade, bell and profile to the top bar
- [x] RED (상단바 요소 없음)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (dd4b429)

### T9 사이드바에 메뉴 4개가 있고 좁은 화면에서 가로로 넘긴다
- 담당: Codex
- AC: AC-9, AC-12
- 테스트: unit — frontend/src/components/sidebar.test.tsx (`it("lists four menus and marks pricing and monitor current", …)`: 경로 `/pricing`·`/monitor`에서 각 메뉴 `aria-current="page"`·아이콘, 메뉴 줄 `overflow-x-auto`·`md:overflow-visible`, 링크 `shrink-0`)
- 수정 파일: frontend/src/components/sidebar.tsx
- 메모: 계약 "사이드바"(UsageCard 자리는 T10). 아이콘 `CreditCard`·`Radio`. "기존 테스트 변경" T9 항목.
- 커밋: feat(ui): add pricing and monitor menus to the sidebar
- [x] RED (메뉴 2개)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (aecbf0c)

### T10 사이드바 아래에 이번 달 사용량 카드가 있다
- 담당: Codex
- AC: AC-10
- 테스트: unit — frontend/src/components/usage-card.test.tsx (새 파일. `vi.mock("@/lib/usage", …)`. 4200 → 영역 "이번 달 사용량"에 "1시간 10분"·안내 문구·아이콘, null → 비어 있음), frontend/src/components/sidebar.test.tsx (사이드바 nav 안에 `UsageCard` 자리(`hidden md:block md:mt-auto` 감싸개) 확인, 흉내 유지)
- 수정 파일: frontend/src/components/usage-card.tsx, frontend/src/components/sidebar.tsx
- 메모: 계약 "`UsageCard`"와 사이드바 마지막 줄. 아이콘 `Gauge`.
- 커밋: feat(ui): show this month's usage in the sidebar
- [x] RED (사용량 카드 없음)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (afad15f)

### T12 fix: 상단바 서버 상태가 다른 status와 겹치지 않고 없는 페이지를 미리 불러오지 않는다
- 담당: Codex
- AC: AC-12
- 테스트: unit — frontend/src/components/topbar.test.tsx (서버 상태 기대를 `getByRole("status")` 대신 `getByTestId("server-status")`로 찾고, 그 요소에 `role` 속성이 없다; 링크 "PRO 업그레이드"에 prefetch 끔 — `next/link`를 흉내 내 받은 `prefetch` prop이 false), frontend/src/components/sidebar.test.tsx (메뉴 "요금제 & 멤버십"·"실시간 스트림 모니터"의 `prefetch`가 false — 같은 흉내 방식)
- 수정 파일: frontend/src/components/topbar.tsx, frontend/src/components/sidebar.tsx
- 메모: 계약 "상단바"의 `ServerStatusBadge`(role 없음, `data-testid="server-status"`)와 "사이드바"의 prefetch 줄(2026-12-05 T11 STOPPED 뒤 보완). 기존 테스트 변경: topbar.test.tsx `:29-32`의 `getByRole("status")` → `getByTestId("server-status")`.
  T11이 찾은 회귀: 전역 `getByRole("status")`를 쓰는 e2e 4개(home-extras·manual-tracklist 2·result-layout)와 콘솔 오류 0을 기대하는 e2e 6개 — 이 수정 뒤 VERIFY에 전체 `pnpm --dir frontend test:e2e`를 돌려 통과를 확인한다(포트가 쓰이고 있으면 STOPPED). 그래도 콘솔 404가 남으면 어떤 주소인지 보고서에 적고 멈춘다.
- 커밋: fix(ui): keep the top bar status out of the live region and skip prefetching unbuilt pages
- [x] RED (testid·prefetch 없음)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (70327ec)

### T11 실제 서버로 끝난 작업 알림을 받고 사용량을 본다
- 담당: Codex
- AC: AC-11, AC-12
- 테스트: e2e — frontend/e2e/shell-extras.spec.ts (새 파일. 시작 전 `POST /notifications/read-all`(e2e 쿠키로 `page.request`)로 비운 뒤 `finishedJob`으로 파일 작업 하나를 끝낸다 → 종 이름 "알림 (안 읽음 1개)" 이상, 열면 "알림 목록"에 그 작업 제목, 누르면 `/jobs/{id}`, 다시 열어 "모두 읽음" → 종 이름 "알림"; 1280px에서 영역 "이번 달 사용량" 보임)
- 수정 파일: frontend/e2e/shell-extras.spec.ts
  - 유형: 확인 테스트 — T1~T10·T12 뒤 처음부터 통과한다. 가드 확인: "모두 읽음" 뒤 기대 이름을 "알림 (안 읽음 1개)"로 바꿔 실패를 확인하고 되돌린다(보고서에 적기).
- 메모: e2e DB에는 다른 스펙이 남긴 작업이 많다 — 개수 대신 "그 작업 제목이 목록에 있다"로 확인. VERIFY에 이 스펙과 전체 `pnpm --dir frontend test:e2e`(셸 배치 `shell.spec.ts` 포함), 백엔드 `uv run pytest`. 포트가 쓰이고 있으면 STOPPED.
- 커밋: test(e2e): receive a job notification and see usage
- [x] RED N/A (확인 테스트, 가드: 모두 읽음 뒤 기대 '알림 (안 읽음 1개)' → 1 failed)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (ea8763e)

### T13 fix: 375px에서 알림 목록이 화면 안에 있고 로고 글자가 잘리지 않는다
- 담당: Codex
- AC: AC-14
- 테스트: unit — frontend/src/components/notification-bell.test.tsx (목록 클래스 `fixed`·`inset-x-4`·`top-16`·`sm:absolute`·`sm:inset-x-auto`·`sm:right-0`·`sm:top-full`·`sm:mt-2`·`sm:w-80`), frontend/src/components/topbar.test.tsx (아바타 `hidden`·`sm:grid`이고 `grid`만 있지 않다)
- 수정 파일: frontend/src/components/notification-bell.tsx, frontend/src/components/topbar.tsx
- 메모: 계약 "`NotificationBell`" 목록 줄과 "상단바" 아바타 줄(2026-12-05 설계 대조 점검). 기존 테스트 변경: notification-bell.test.tsx `:38`의 목록 클래스 기대(`"absolute", "right-0", "top-full", "mt-2", "w-80", "max-w-[calc(100vw-2rem)]"`) → 위 새 클래스, topbar.test.tsx `:52`의 아바타 `"grid"` → `"hidden", "sm:grid"`(같은 스펙 T7·T8이 고정한 기대).
  VERIFY에 `pnpm --dir frontend test:e2e e2e/shell.spec.ts e2e/shell-extras.spec.ts`. 포트가 쓰이고 있으면 STOPPED.
- 커밋: fix(ui): keep the notification list and logo inside narrow screens
- [x] RED (목록 absolute·아바타 항상 보임)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (b9fe7d3)
