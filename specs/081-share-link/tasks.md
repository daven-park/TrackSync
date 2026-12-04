# 081 태스크

규칙: 태스크 하나 = 한 문장 동작 하나 = 테스트 함수 1~2개 = 소스 파일 1~2개 = 커밋 하나
(CONTRIBUTING.md 5.1). 모든 수용 기준은 아래 표에서 태스크 하나 이상에 연결돼야 한다.

공통
- **구현은 Codex**(codex-relay). 문서(PRD FR-25, ERD `share_links`, 계약 색인, DESIGN.md 11장)는 스펙 정의 커밋 `94758cb`에서 갱신했다. `담당: Claude` 태스크는 없다.
- 백엔드 VERIFY: `uv run ruff check . && uv run ruff format --check . && uv run mypy && uv run pytest`(커버리지 100%).
  프런트 VERIFY: `pnpm --dir frontend lint && pnpm --dir frontend typecheck && pnpm --dir frontend test`(Node 22 `PATH=$HOME/.nvm/versions/node/v22.21.1/bin:$PATH`).
- 백엔드 테스트는 `tests/test_job_list.py`의 `authed_client` 픽스처(로그인 클라이언트·세션·엔진)를 가져다 쓰고, 다른 사용자 작업은 그 세션으로 직접 만든다(077 `tests/test_job_stats.py` 방식). 실제 `data/`를 건드리지 않는다.
- 값·문구·클래스·오류 본문은 [contract.md](contract.md)에서 **그대로 복사**한다. 401 본문은 기존 `get_current_user` 그대로(`"not authenticated"`).
- 프런트 응답은 가드로 좁힌다(`as` 없음).

## 기존 테스트 변경
- T8: `frontend/src/components/result-area.test.tsx`와 `frontend/src/components/job-view.test.tsx`는 결과 영역을 그리므로 새 `ShareCard`가 마운트 때 `fetch`를 부른다.
  두 파일의 fetch 흉내(`job-view.test.tsx:48`은 timeline이 아니면 job 본문을 준다)와 호출 횟수 기대가 깨지지 않게, 두 파일 맨 위에
  `vi.mock("./share-card", () => ({ ShareCard: () => null }))`를 더한다. 기대값은 바꾸지 않는다.
- T8: `frontend/e2e/result-layout.spec.ts`의 "분석 결과" 안 영역 개수 3 → 4, 순서 기대
  `["유튜브 댓글용 타임스탬프", "트랙 목록", "유튜브 댓글 미리보기"]` → `["유튜브 댓글용 타임스탬프", "공유 링크", "트랙 목록", "유튜브 댓글 미리보기"]`(공유 카드가 복사 카드 다음에 온다).

## 수용 기준 → 태스크

| AC | 태스크 |
|---|---|
| AC-1 | T1 |
| AC-2 | T2 |
| AC-3 | T1, T2 |
| AC-4 | T3 |
| AC-5 | T3 |
| AC-6 | T4, T6 |
| AC-7 | T6 |
| AC-8 | T5 |
| AC-9 | T9 |
| AC-10 | T9 |
| AC-11 | T7 |
| AC-12 | T10 |
| AC-13 | T8, T10 (VERIFY와 spec-verify) |
| AC-14 | (문서 — 스펙 정의 커밋에서 갱신, spec-verify에서 확인) |
| AC-15 | T11, (설계 대조 점검·spec-verify 스크린샷) |

## 태스크

### T1 주인이 작업의 공유 링크를 만들고 조회한다
- 담당: Codex
- AC: AC-1, AC-3
- 테스트: integration — tests/test_shares.py (새 파일. `test_create_share_is_idempotent_and_readable`: AC-1 — `POST` 두 번 같은 토큰(길이 32, `re.fullmatch(r"[A-Za-z0-9_-]{32}", token)`), 그 전 `GET`은 `{"token": None}`, 뒤 `GET`은 그 토큰;
  `test_share_routes_require_owner`: 비로그인 `GET`·`POST` 401, 남의 작업·없는 id 404 `{"detail": "no job with that id"}`)
- 수정 파일: src/setlister/db/models.py, src/setlister/api/schemas.py, src/setlister/api/routers/shares.py, src/setlister/api/main.py
- 메모: 계약 "데이터"·"API"의 `GET`·`POST`(`DELETE`는 T2, 공개 경로는 T3). `ShareLinkRecord`는 `TrackRecord` 근처. 라우터는 `APIRouter(tags=["shares"])` 하나, 경로는 `/jobs/{job_id}/share`. `owned_job` 의존성.
- 커밋: feat(api): create and read a job's share link
- [x] RED (공유 경로 없음 → 404)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (7cbf10a)

### T2 주인이 공유 링크를 취소한다
- 담당: Codex
- AC: AC-2, AC-3
- 테스트: integration — tests/test_shares.py (`test_delete_share_revokes_and_a_new_share_gets_a_new_token`: AC-2; `test_delete_share_requires_owner`: 비로그인 401, 남의 작업 404)
- 수정 파일: src/setlister/api/routers/shares.py
- 메모: 계약 "API"의 `DELETE`(204, `Response(status_code=204)`, 없어도 204).
- 커밋: feat(api): revoke a job's share link
- [x] RED (DELETE 없음)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (386b493)

### T3 누구나 공유 토큰으로 곡명 있는 트랙 목록을 본다
- 담당: Codex
- AC: AC-4, AC-5
- 테스트: integration — tests/test_shares.py (`test_shared_timeline_shows_titled_tracks_only`: AC-4 — 쿠키를 지운 클라이언트(`client.cookies.clear()`)로 200, `tracks`가 곡명 있는 3개(챕터 포함) 시작 시각 순, 각 트랙 키가 정확히 `{"kind","startTime","endTime","title","artist","note"}`, 응답 최상위 키가 정확히 `{"sourceTitle","platform","channelName","durationSeconds","tracks"}`;
  `test_shared_timeline_404s_for_unknown_or_revoked_tokens`: AC-5)
- 수정 파일: src/setlister/api/routers/shares.py, src/setlister/api/schemas.py
- 메모: 계약 "`GET /shared/{token}`". 트랙은 `tracklist.service.list_tracks`로 가져와 `title is not None`만. 인증 의존성 없음.
- 커밋: feat(api): serve a shared read-only timeline
- [x] RED (공개 경로 없음)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (bc11ff3)

### T4 프런트가 주인 공유 API를 부르고 공유 주소를 만든다
- 담당: Codex
- AC: AC-6
- 테스트: unit — frontend/src/lib/share.test.ts (새 파일. `it("reads, creates and deletes a share", …)`: `fetchShare` 200 `{token:"t"}` → `{kind:"ok",token:"t"}`, `{token:null}` → `token:null`, 500·모양 다름·예외 → `failed`, URL·`credentials: "include"`·메서드 확인, `createShare`는 POST, `deleteShare`는 204면 true 그 밖 false;
  `it("builds the share url from the origin", …)`: `shareUrl("abc")` === `${window.location.origin}/shared/abc`)
- 수정 파일: frontend/src/lib/share.ts
- 메모: 계약 "프런트 `lib/share.ts`"의 주인 함수와 `shareUrl`(공개 조회는 T5). 주소는 `lib/auth.ts`의 `API_URL`.
- 커밋: feat(ui): call the share API
- [x] RED (lib/share 없음)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (1d5fa48)

### T5 프런트가 공유 타임라인을 조회한다
- 담당: Codex
- AC: AC-8
- 테스트: unit — frontend/src/lib/share.test.ts (`it("fetches a shared timeline without credentials", …)`: AC-8 — 200 계약 예시 본문 → `ok`, 404 → `notFound`, 500·모양 다름(`title: null` 트랙 포함)·예외 → `failed`, 호출에 `credentials`가 없고 토큰은 `encodeURIComponent`)
- 수정 파일: frontend/src/lib/share.ts
- 메모: 계약의 `SharedTrack`·`SharedTimeline`·`fetchSharedTimeline`. `Platform` 가드는 `components/platform-badge.tsx`의 `isPlatform`.
- 커밋: feat(ui): fetch a shared timeline
- [x] RED (fetchSharedTimeline 없음)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (6c0d1a5)

### T6 공유 카드가 링크를 만들고 보여 주고 취소한다
- 담당: Codex
- AC: AC-6, AC-7
- 테스트: unit — frontend/src/components/share-card.test.tsx (새 파일. `vi.mock("@/lib/share", …)`로 함수 흉내. `it("creates a link and shows it", …)`: AC-6 — "불러오는 중" → "공유 링크 만들기" → 클릭 → 입력칸 "공유 링크 주소" 값이 `shareUrl` 결과, "링크 복사"·"공유 취소" 버튼;
  `it("revokes the link and reports failures", …)`: AC-7 — "공유 취소" → "공유 링크 만들기"로 복귀, `deleteShare`가 false면 `role="alert"` "공유 링크를 바꾸지 못했어요", 처음 조회 `failed`면 "공유 링크를 불러오지 못했어요")
- 수정 파일: frontend/src/components/share-card.tsx
- 메모: 계약 "공유 카드". 아이콘 `Share2`·`Link2`·`Copy`·`Link2Off`. 취소 버튼 클래스는 `BUTTON_OUTLINE_SM.replace("text-on-surface", "text-error")`.
- 커밋: feat(ui): add the share card
- [x] RED (share-card 없음)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (f7e64ea)

### T7 공유 화면은 앱 셸 없이 그린다
- 담당: Codex
- AC: AC-11
- 테스트: unit — frontend/src/components/app-shell.test.tsx (`it("renders shared pages without the shell", …)`: 경로 `/shared/abc` → "주 메뉴" 내비게이션 없음, `/jobs/1` → 있음)
- 수정 파일: frontend/src/components/app-shell.tsx
- 메모: 계약 "앱 셸". `usePathname` 흉내는 기존 app-shell.test.tsx 방식.
- 커밋: feat(ui): render shared pages without the app shell
- [x] RED (/shared/에도 셸)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (4e64252)

### T8 결과 화면 복사 카드 아래에 공유 카드가 놓인다
- 담당: Codex
- AC: AC-13
- 테스트: unit — frontend/src/components/result-area.test.tsx (`it("puts the share card after the copy card", …)`: 이 테스트만 `ShareCard` 흉내가 `<section aria-label="공유 링크" />`를 그리게 해(`vi.mocked`나 흉내 안의 표식) 오른쪽 칸 순서 "유튜브 댓글용 타임스탬프" → "공유 링크" → 트랙 카드 확인), frontend/src/components/job-view.test.tsx (흉내 추가만), frontend/e2e/result-layout.spec.ts (기대 수정만)
- 수정 파일: frontend/src/components/result-area.tsx
- 메모: 계약 "결과 영역". "기존 테스트 변경" T8 항목 두 개. VERIFY에 `pnpm --dir frontend test:e2e e2e/result-layout.spec.ts`(백엔드는 T1~T3로 이미 공유 API가 있다). 포트 8000·3000이 쓰이고 있으면 STOPPED.
- 커밋: feat(ui): place the share card on the result page
- [x] RED (공유 카드 배치 없음)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (cfa68ae)

### T9 공유 화면이 로그인 없이 트랙 목록과 복사를 보인다
- 담당: Codex
- AC: AC-9, AC-10
- 테스트: unit — frontend/src/components/shared-view.test.tsx (새 파일. `vi.mock("@/lib/share", …)`. `it("shows the shared tracks with copy and format", …)`: AC-9 — 머리 줄 문구, 영역 "공유된 작업"의 제목·채널·"총 2곡", "댓글 형식"·"전체 복사", 영역 "트랙 목록"의 카드(시각·곡명·아티스트)와 버튼 없음(`queryAllByRole("button")`이 "전체 복사"뿐), 형식 "bracket" 선택 → `pre` "댓글 미리보기"가 `[`로 시작;
  `it("shows loading, then a missing-link notice", …)`: AC-10 — "불러오는 중" → `notFound` → "공유가 끝났거나 없는 링크예요"와 링크 "TrackSync 홈으로"(`href="/"`), `failed` → "타임라인을 불러오지 못했어요")
- 수정 파일: frontend/src/components/shared-view.tsx, frontend/src/app/shared/[token]/page.tsx
- 메모: 계약 "공유 화면". page.tsx는 계약 코드 그대로(async 서버 컴포넌트라 `/* v8 ignore start/stop */`, `app/jobs/[jobId]/page.tsx`와 같은 주석). 형식 선택은 CopyCard와 같은 클래스·`COMMENT_FORMATS.find` 좁히기.
  Logo는 `components/logo.tsx`. Next 16의 `params` Promise·`metadata.robots`는 `frontend/node_modules/next/dist/docs/`에서 확인.
- 커밋: feat(ui): add the shared timeline page
- [x] RED (shared-view 없음)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (17d385c)

### T10 실제 서버로 공유 링크를 만들어 로그인 없이 열고 취소한다
- 담당: Codex
- AC: AC-12, AC-13
- 테스트: e2e — frontend/e2e/share-link.spec.ts (새 파일. `finishedJob` + `addTrack`으로 곡 하나 → 영역 "공유 링크"의 "공유 링크 만들기" → 입력칸 "공유 링크 주소"의 값 읽기 →
  `browser.newContext({ storageState: { cookies: [], origins: [] } })`로 쿠키 없는 페이지에서 그 주소를 열어 영역 "트랙 목록"에 그 곡, "주 메뉴" 없음, 그 페이지에 "로그아웃"·"공유 링크 만들기" 없음 →
  주인 페이지에서 "공유 취소" → 쿠키 없는 페이지 새로고침 → "공유가 끝났거나 없는 링크예요")
- 수정 파일: frontend/e2e/share-link.spec.ts
  - 유형: 확인 테스트 — T1~T9 뒤 처음부터 통과한다. 가드 확인: 취소 뒤 기대 문구를 한 글자 바꿔 실패를 확인하고 되돌린다(보고서에 적기).
- 메모: VERIFY에 이 스펙과 전체 `pnpm --dir frontend test:e2e`, 백엔드 `uv run pytest`(AC-13). 포트 8000·3000이 쓰이고 있으면 STOPPED(끄지 않는다).
- 커밋: test(e2e): share a result link and revoke it
- [x] RED N/A (확인 테스트, 가드: 취소 뒤 문구 한 글자 변경 → 1 failed)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (ac8eab5)

### T11 fix: 공유 카드의 버튼이 늘어나지 않고 좁은 화면에서 주소가 한 줄을 쓴다
- 담당: Codex
- AC: AC-15
- 테스트: unit — frontend/src/components/share-card.test.tsx (`it("keeps the create button compact and gives the url a full row on narrow screens", …)`: "공유 링크 만들기"가 `self-start`, 입력칸 "공유 링크 주소"가 `w-full`·`sm:w-auto`·`sm:flex-1`을 갖고 기본 `flex-1`은 없다)
- 수정 파일: frontend/src/components/share-card.tsx
- 메모: 계약 "공유 카드" 트리의 두 줄(2026-12-05 설계 대조 점검). 클래스만 바꾼다.
  기존 테스트 변경: 같은 파일 "creates a link and shows it"의 주소 칸 기대 `toHaveClass(...INPUT.split(" "), "min-w-0", "flex-1", "font-mono", "text-sm")`에서 `"flex-1"`을 빼고 `"w-full", "sm:w-auto", "sm:flex-1"`을 더한다(T6 때 계약을 고정한 기대라 이 태스크에서 함께 바꾼다).
- 커밋: fix(ui): lay out the share card on narrow screens
- [x] RED (self-start·반응형 클래스 없음)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (bbd9b96)
