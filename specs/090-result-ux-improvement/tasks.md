# 090 태스크 — 결과 UX와 반응형 개선

> **status: Done** (2026-12-23 spec-verify 통과, 검증 HEAD `0bf8b8f`, 근거 spec.md "검증 기록") — spec.md 미결 사항 없음(결정 D1~D8). **첫 인계 범위는 T1~T3 → T18 → T4 → T19**(작업 목록 배치·썸네일·헤더 제목 → 상단바 md~lg → 폭 e2e → 상단바 끝 정렬).
> T1 `c40f42c`, T2 `cb8efa8`, T3 `8fbf45e`, T18 `c479b32`, T4 `49c8608`, T19 `b3236ca`, T5 `604c8bd`, T6 `41ceaf2`, T7 `cf758db`, T8 `21da402`, T9 `a8c7392`, T10 `000f29b`, T11 `7b408f7`, T12 `5bab443`, T13 `bb65e87`, T14 `4fee434`, T15 `e9a0deb`, T16 `0a55bde`, T17 `b4acf53`, T20 `5a04c06` 완료(검토 근거는 spec.md "태스크별 중간 기록"). Codex 태스크와 아래 "Claude 검증(spec-verify)"까지 모두 끝났다.
> T18·T19는 숫자 번호여야 `scripts/agent_scope.py`의 `Task: 090-T<n>` 트레일러가 통과한다(T4a 같은 번호는 거부된다). 기존 번호는 그대로다.
> T5~T17은 같은 계약으로 확정했지만 총괄이 구현 위임을 따로 지시할 때 인계한다. `recognitionEnabled` 실제 값 연결은 조율 항목(spec.md)이라 이 목록에 없다.

## 공통

- 기준: 브랜치 `feature/result-ux-improvement`, 기준 HEAD `9d066fbbc4e8d1fcd07220c77a544a9f455d6b22`. 모든 경로는 저장소 루트 기준.
- 프론트 VERIFY: `pnpm --dir frontend lint && pnpm --dir frontend typecheck && pnpm --dir frontend test` (커버리지 라인·브랜치·함수·구문 100%).
  e2e 태스크는 여기에 `pnpm --dir frontend exec playwright test <그 spec 파일>`을 더한다.
- Node 22 확인(`node --version`). Windows Git Bash에서는 `$HOME/.nvm` 대신 설치된 Node 22 경로를 쓴다. 설치는 `pnpm --dir frontend install --frozen-lockfile`.
- e2e는 8000·3000 고정 포트를 쓴다. **총괄이 직렬 실행 창을 열어 줄 때만** 돌린다. 다른 세션 서버를 끄지 않는다.
- YouTube 스텁은 `frontend/e2e/video-player.spec.ts:21-56`의 `addInitScript` 클래스를 따라 하고, 새 e2e는 `pauseVideo()`(상태 2 보냄)를 더한다.
- 단위 테스트의 YT 스텁은 `frontend/src/components/video-player.test.tsx`의 `stubYt()`를 따라 한다(`pauseVideo: vi.fn()` 추가).
- 새 의존성 없음. `any`·`@ts-ignore` 금지. 문구·클래스는 contract.md에서 복사.

## AC → 태스크

| AC | 태스크 |
|---|---|
| AC-1, AC-2, AC-3 | T2 |
| AC-4 | T1 |
| AC-5 | T4 |
| AC-6 | T9 |
| AC-7 | T10 |
| AC-8 | T11 |
| AC-9 | T12 |
| AC-10, AC-12 | T13 |
| AC-11 | T13(플레이어 호출·지금 재생 카드·행 강조), T15("일시정지됨" 배지·접근성 이름) |
| AC-13 | T14 |
| AC-14 | T15 (+ AC-11 표시) |
| AC-15 | T5(행 배지), T6(헤더·지금 재생 카드) |
| AC-16, AC-17 | T7, T8 |
| AC-18 | T5 |
| AC-19, AC-20 | T16 |
| AC-21 | T17 |
| R2(헤더 전체 제목) | T3 |
| AC-22 (R13 상단바) | T18 — AC-5의 768px 전제 |
| AC-23 (R14 상단바 끝 정렬) | T19 (+ 아래 "T19 브라우저 확인") |
| R1 표형 경계(기존 홈 e2e `frontend/e2e/home.spec.ts`) | T20 — AC-1의 `@5xl` 경계를 실제 컨테이너 너비로 확인 |

## 기존 테스트 변경 (어느 태스크에서)

| 파일·위치 | 바꿀 것 | 태스크 |
|---|---|---|
| `frontend/src/components/job-list.test.tsx:251-276` "draws the jobs as a table…" | `md:grid-cols-[…]`·`md:grid`·`md:inline` 기대 → `@5xl:` 접두사, 카드에 `@container` | T2 |
| `frontend/e2e/home.spec.ts:22-26` "shows the new home and opens a job from its row"의 `row.getByText("결과 보기 →")` `toBeVisible()` | T2에서 이 표에 빠졌다. 기본 뷰포트(Desktop Chrome 1280×720)에서 목록 카드 내용 폭 934px < `@5xl`(1024px)이라 `hidden @5xl:inline` 장식 문구가 숨는다(097-T14 통합 실행에서 실패). 1280에서 "있되 숨음", 1440(내용 폭 1086px)에서 "보임"으로 나눠 단언한다. 제목·Pro 비활성·업로드·행 보임·클릭·이동 단언은 그대로 | T20 |
| `frontend/src/components/job-list.test.tsx:312-366` 썸네일 테스트 | 행 썸네일이 `fluid` 클래스(`aspect-video w-full`)로 바뀐 것 반영 | T2 |
| `frontend/src/components/result-header.test.tsx` (제목 `line-clamp-2` 기대가 있으면) | `line-clamp-2` 없음, `[overflow-wrap:anywhere]` | T3 |
| `frontend/src/components/track-list.test.tsx:105,108,138-153,225,236,239,251,282` | "가창 N%" → "가창 감지"(method 조건), "곡명 입력 필요" → "곡명 미확인" | T5 |
| `frontend/src/components/result-header.test.tsx:42,114,117,125`, `job-view.test.tsx:419,427` | "곡명 미정 N개" → "곡명 미확인 N개" | T6 |
| `frontend/src/components/now-playing-card.test.tsx:37`, `result-area.test.tsx:331` | "곡명 미정" → "곡명 미확인" | T6 |
| `frontend/src/components/video-player.test.tsx` 전체 | props `seekRequest`·`onTimeUpdate` → `command`·`onPlaybackChange` | T11, T12 |
| `frontend/src/components/result-area.test.tsx:36`·`job-view.test.tsx:88` player 대역, `frontend/e2e/{video-player,segment-timeline,segment-waveform,submit}.spec.ts` `Player` 클래스 | `pauseVideo` 메서드 한 줄씩 추가(필수 `YtPlayer.pauseVideo` typecheck). 다른 줄 그대로 | T11 |
| `frontend/src/components/result-area.test.tsx:184,233,324,327,341` 상태 이벤트 호출, `:329` `getCurrentTime` 횟수 | 상태 이벤트 호출을 `act(() => …)`로 감싸기, `:329` `toHaveBeenCalledOnce()` → `toHaveBeenCalledTimes(3)`(AC-8: playing 즉시·500ms·paused 즉시). 다른 단언 그대로 | T11 |
| `frontend/src/components/topbar.test.tsx:41` 서버 상태 배지, `:60` 이메일·플랜 블록 | `"md:inline-flex"` → `"lg:inline-flex"`, `"md:flex"` → `"lg:flex"` | T18 |
| `frontend/src/components/topbar.test.tsx:63`·`:91` 동작 묶음 `toHaveClass("flex", "items-center", "gap-2", "md:gap-3")` | 바꾸지 않는다(`toHaveClass`는 부분 일치라 `ms-auto`가 더해져도 통과) | T19 |
| `frontend/src/components/result-area.test.tsx:298-331` (같은 트랙 두 번 클릭이 다시 seek, 일시정지 뒤 "재생 중" 유지) | **T13에서는 바꾸지 않는다** — 두 클릭 모두 상태 이벤트 전(`loading`)이라 `trackPressAction`이 `start`를 내고, `TrackList`가 아직 상태를 받지 않아 일시정지 뒤에도 "재생 중"이 남는다(이 회귀 단언은 T15까지 유지) | T13 |
| 같은 테스트 `:330` `expect(screen.getByText("재생 중")).toBeInTheDocument()` | `expect(screen.getByText("일시정지됨")).toBeInTheDocument()` + `expect(screen.queryByText("재생 중")).not.toBeInTheDocument()` 두 줄로. 이 테스트의 다른 줄·이름은 그대로(`:314`·`:319` 두 클릭은 상태 이벤트 전 `loading` → 행 `idle`이라 이름 "사건의 지평선 재생" 그대로. `:330` 시점은 상태 2 + `nowPlaying` A → `paused`) | T15 |
| `frontend/src/components/track-list.test.tsx:187` `rerender(<TrackList {...props} nowPlayingTrackId={SONGS[0].id} />)` | 같은 줄에 `playbackStatus="playing"` 한 속성만 더한다 | T15 |
| 같은 파일 `:188` `getByRole("button", { name: "사건의 지평선 재생" })` | 이름 `"사건의 지평선 일시정지"` | T15 |
| 같은 파일 `:195` `…querySelector('svg[aria-hidden="true"]')).toHaveClass("lucide-audio-lines", …ICON)` | 이 한 줄을 세 줄로: `expect(playing.firstElementChild).toHaveAttribute("data-state", "playing")`, `expect(within(playing).getByTestId("equalizer").parentElement).toBe(playing.firstElementChild)`, `expect(playing.firstElementChild?.querySelector('svg[aria-hidden="true"]')).toHaveClass("lucide-pause", ...ICON.split(" "))` (타일 상자·색 `:192-194`, 배지 `:196`은 그대로 통과) | T15 |
| 같은 파일 `:197` `"Hype Boy 재생"` | **바꾸지 않는다** — Hype Boy는 `nowPlaying`이 아니라 `idle` | T15 |
| 같은 파일 `:273` `nowPlayingTrackId={SONGS[0].id}` | 다음 줄에 `playbackStatus="playing"` 한 속성 추가 | T15 |
| 같은 파일 `:286` `getByRole("button", { name: "사건의 지평선 재생" })` | 이름 `"사건의 지평선 일시정지"`. 단언(`focus-visible:outline-secondary`)은 그대로. `:283` "재생 중"·`:280-282`·`:284-285`·`:287` 이하는 그대로 | T15 |
| 같은 파일 `:740` `nowPlayingTrackId={SONGS[0].id}` | 다음 줄에 `playbackStatus="playing"` 한 속성 추가 | T15 |
| 같은 파일 `:744` `getByRole("button", { name: "사건의 지평선 재생" })` | 이름 `"사건의 지평선 일시정지"`. `toHaveTextContent("재생 중")`·`:743` 그대로 | T15 |
| 같은 파일 `:745` `"Hype Boy 재생"` | **바꾸지 않는다** — `idle` 행 | T15 |

---

### T1 썸네일이 `fluid`이면 부모 폭을 채우고 16:9를 유지한다
- 담당: Codex
- AC: AC-4
- 테스트: unit — frontend/src/components/thumbnail.test.tsx (`it("fills its box at 16:9 when fluid, for an image and a placeholder", …)`: `fluid` https 이미지 → `style` 속성 없음, `width`·`height` 속성 유지, 클래스 `aspect-video h-auto w-full rounded-md object-cover`; `fluid` 자리 표시(url null) → `style` 속성 없음, `aspect-video w-full rounded-md bg-surface-container-highest`; `fluid` 없는 기존 테스트 3개는 그대로 통과)
- 수정 파일: frontend/src/components/thumbnail.tsx
- 메모: contract.md 2.1 표 그대로. `fluid`일 때 `style` 속성이 없어야 한다(`not.toHaveAttribute("style")`). `width`·`height` HTML 속성은 유지하고 `h-auto`로 그 표현 힌트를 덮는다. 자리 표시는 `aria-hidden="true"` 그대로. `isHttpsUrl` 분기·`loading="lazy"`·eslint 주석 그대로. 이 태스크에서는 호출부(job-list·result-header)를 바꾸지 않는다.
- 커밋: `feat(frontend): let a thumbnail fill its box at 16:9`
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T2 작업 목록이 뷰포트가 아니라 자기 컨테이너 너비로 카드형·행형·표형을 고른다
- 담당: Codex
- AC: AC-1, AC-2, AC-3
- 테스트: unit — frontend/src/components/job-list.test.tsx (`it("lays the list out by its own container width", …)`: 카드에 `@container`, 열 머리 `hidden @5xl:grid @5xl:grid-cols-[7rem_minmax(0,1fr)_6rem_11rem_8rem_6rem]`, 행 `flex flex-col @sm:flex-row @5xl:grid` + 같은 열, 결과 보기 `hidden @5xl:inline`, 열 머리·행·행 안 감싸개(썸네일 래퍼, 내용 감싸개, 메타 줄, 결과 보기)의 `className`에 `md:`로 시작하는 클래스가 없음; `it("clamps a long title to two lines and keeps the full title reachable", …)`: 공백 없는 120자 한글, `line-clamp-2`·`[overflow-wrap:anywhere]`·`title` 속성·`getByRole("link", { name: new RegExp(전체 제목) })`) + 위 "기존 테스트 변경" 표의 두 줄
- 수정 파일: frontend/src/components/job-list.tsx
- 메모: contract.md 2절. 썸네일은 `<Thumbnail fluid … />`를 `relative w-full shrink-0 @sm:w-28` 래퍼 안에. 행형에서 오른쪽 감싸개 `flex min-w-0 flex-1 flex-col gap-2 @5xl:contents`(지금 `md:contents` 자리), 메타 줄 `flex flex-wrap items-center gap-x-4 gap-y-1 @5xl:contents`. 문구·폴링·Enter 이동 그대로. jsdom은 컨테이너 쿼리를 계산하지 않으므로 클래스만 검증한다(실제 배치는 T4).
- 기존 테스트 변경(같은 파일): ① "draws the jobs as a table…"(251행~) — `grid` 상수를 `@5xl:grid-cols-[7rem_minmax(0,1fr)_6rem_11rem_8rem_6rem]`로, 열 머리 기대 `hidden md:grid` → `hidden @5xl:grid`, 결과 보기 `md:inline` → `@5xl:inline`, `card`(= `rows[0].parentElement?.parentElement`)에 `@container` 추가 기대. ② "overlays the video length…"(312행~) — `img`의 `width` 112·`height` 63 속성 기대는 유지, 배지 부모 `relative shrink-0` 기대는 유지(래퍼가 `relative w-full shrink-0 @sm:w-28`), 자리 표시 `toHaveStyle({ width: "112px", height: "63px" })` → `toHaveClass("aspect-video", "w-full")`. 그 밖 테스트는 문구·동작이 그대로라 바뀌지 않아야 한다.
- 커밋: `fix(frontend): lay out the job list by its container width`
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T3 결과 헤더 제목은 자르지 않고 공백 없는 제목도 줄바꿈한다
- 담당: Codex
- AC: R2 (AC-5의 결과 화면 쪽은 T17에서 확인)
- 테스트: unit — frontend/src/components/result-header.test.tsx (`it("shows the whole title, wrapping one without spaces", …)`: 공백 없는 120자 한글 제목의 h1에 `line-clamp-2` 없음, `[overflow-wrap:anywhere]` 있음, 텍스트 전체가 그대로; 기존 30행 `expect(title).toHaveClass("line-clamp-2")` → `not.toHaveClass("line-clamp-2")`)
- 수정 파일: frontend/src/components/result-header.tsx
- 메모: contract.md 2.2. h1의 다른 클래스(`text-xl font-bold tracking-tight break-words text-on-surface md:text-2xl`)는 그대로. 헤더 썸네일은 고정 160×90 그대로(`fluid` 아님).
- 커밋: `fix(frontend): show the whole video title on the result header`
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T18 상단바는 서버 상태 배지와 이메일·플랜을 lg부터 보여 768~1023px에서 넘치지 않는다 (T4의 선행 태스크)
- 담당: Codex
- AC: AC-22 (AC-5의 768px 전제)
- 순서: T3 다음, **T4 재실행 전**. T4는 T18 커밋 뒤에만 다시 돌린다.
- 테스트: unit — frontend/src/components/topbar.test.tsx (`it("keeps the server status and the email for lg and up so the top bar fits from 768px", …)`: 로그인 응답 뒤 `getByTestId("server-status")`가 `hidden`·`lg:inline-flex`를 갖고 `md:inline-flex`가 없음, `getByText("user@example.com").parentElement`가 `hidden`·`lg:flex`·`flex-col`·`leading-tight`를 갖고 `md:flex`가 없음, 두 요소의 `className`에 `md:`로 시작하는 클래스가 없음(`/(?:^|\s)md:/`), 바뀌지 않는 것: `getByText("PRO 업그레이드")` `hidden sm:inline`, 아바타 `getByText("U")` `hidden sm:grid`, `getByText("로그아웃")` `hidden sm:inline`, `upgrade.parentElement` `flex items-center gap-2 md:gap-3`) + "기존 테스트 변경" 표의 topbar 줄(41·60행)
- 수정 파일: frontend/src/components/topbar.tsx
- 메모: contract.md 2.3. **바꾸는 것은 정확히 두 개다** — `ServerStatusBadge`의 `hidden md:inline-flex` → `hidden lg:inline-flex`, 이메일·플랜 `<div>`의 `hidden md:flex` → `hidden lg:flex`. 다른 클래스·문구·순서는 그대로. `overflow-hidden`·`overflow-x-clip`·`truncate`·`whitespace-nowrap`·`min-w-0` 추가 금지(넘침을 가리지 않는다), header·`app-shell.tsx`·`sidebar.tsx`·`ui.ts` 변경 금지. RED는 새 it 하나가 `md:inline-flex`가 남아 실패하는 것을 본다(41·60행 기대 변경도 같은 RED에 들어간다). jsdom은 미디어 쿼리를 계산하지 않으므로 클래스만 검증한다 — 실제 폭 확인은 아래 "T18 브라우저 확인"과 T4.
- 커밋: `fix(frontend): show the server status and email in the top bar from lg`
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT — `c479b32`. 브라우저 확인은 통과했고, 정렬 결함은 T19로 넘겼다.

### T4 e2e — 8개 폭에서 작업 목록 제목이 두 줄 안에 읽히고 가로 스크롤이 없다
- 담당: Codex
- AC: AC-5
- 순서: **T18 커밋 뒤 재실행.** 처음 실행(8fbf45e)은 768px 문서 폭 800으로 멈췄다(`.agent-reports/090-T4.md`). 재실행은 보존된 `.agent-reports/090-T4-job-list-layout.spec.ts`를 내용 그대로 복원해 쓴다 — 폭 8종, `/jobs` 1024·1440, 제목 ≥160px·두 줄 이하, 16:9 ±1px, 문서 가로 스크롤 0 기준을 바꾸지 않는다.
- 테스트: e2e — frontend/e2e/job-list-layout.spec.ts (`test("keeps job titles readable at every width", …)`)
- 수정 파일: frontend/e2e/job-list-layout.spec.ts
- 유형: 확인 테스트 — T1·T2·T18 이후 통과(RED N/A). 가드 확인: 제목 최소 너비 기대를 잠시 2000으로 올려 실패를 한 번 보고 원복한다(커밋 이동·되돌리기 금지).
- 메모:
  - 로그인 세션은 `playwright.config.ts`의 `storageState`(global-setup)가 이미 준다. 서버는 config의 `webServer`가 띄운다(8000·3000 — 공통 절의 직렬 실행 창 규칙).
  - API 응답 교체: `page.route((url) => url.port === "8000" && url.pathname === "/jobs", …)`로 `{ total: 5, jobs: [...] }`를 `fulfill`(프론트 `/jobs` 화면 경로와 헷갈리지 않게 포트로 거른다). 작업 모양은 `frontend/src/components/job-list.tsx:18-29` `JobSummary` 그대로, 모두 `status: "done"`(폴링 없음), `thumbnailUrl: "https://i.ytimg.com/vi/e2e/hqdefault.jpg"` 하나는 `null`. 제목: ① 공백 있는 긴 한글 문장 80자 ② 공백 없는 한글 120자 ③ 공백 없는 영문·숫자 120자 ④ `null`("제목 없음") ⑤ 짧은 제목.
  - 썸네일 네트워크 차단: `page.route("https://i.ytimg.com/**", (r) => r.fulfill({ contentType: "image/png", body: Buffer.from(<1×1 PNG base64>, "base64") }))`.
  - 폭 `[320, 375, 390, 768, 1024, 1280, 1440, 1920]` × 높이 900, 각 폭에서 `page.setViewportSize` → `page.goto("/")` → 목록 `getByRole("region", { name: "최근 작업" })`:
    `document.documentElement.scrollWidth <= document.documentElement.clientWidth`; 행(`getByRole("link", { name: /#\d+/ })`)마다 제목 `<p>`의 `boundingBox().width >= 160`, 높이 ≤ `2 × parseFloat(getComputedStyle(p).lineHeight) + 1`; 이미지가 있는 행의 `img` `boundingBox` 너비/높이가 16/9 ±1px; 폭 ≥ 768이면 `getByRole("navigation", { name: "주 메뉴" })` 보임.
  - 같은 테스트에서 `/jobs`(전체 작업 기록, `region` 이름 "전체 작업")도 1024·1440 두 폭에서 같은 검사.
- 커밋: `test(e2e): check job list titles across widths`
- [x] RED(N/A, 2000px 가드 실패 확인)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT — `49c8608`. 커밋 blob이 보존본과 같다.

### T19 상단바 동작 묶음은 서버 상태 배지가 숨은 768~1023px에서도 header 끝에 붙는다
- 담당: Codex
- AC: AC-23 (R14). 실제 위치는 아래 "T19 브라우저 확인"에서 본다.
- 순서: T4(`49c8608`) 다음. T4 `frontend/e2e/job-list-layout.spec.ts`와 그 단언은 건드리지 않는다.
- 테스트: unit — frontend/src/components/topbar.test.tsx (새 `it("keeps the action group at the end of the top bar when the server status is hidden", …)` 하나) — 그 안에 다음을 넣는다:
  - 로그인 응답(`ME_RESPONSE`) 뒤 `const group = screen.getByRole("link", { name: "PRO 업그레이드" }).parentElement`가 `ms-auto`·`flex`·`items-center`·`gap-2`·`md:gap-3`를 갖는다.
  - `group.className`이 `/(?:^|\s)(?:ml-auto|mr-auto|me-auto|justify-\S+|overflow-\S+|truncate|whitespace-nowrap|min-w-0)(?:\s|$)/`에 맞지 않는다.
  - `screen.getByRole("banner")`의 `className`이 정확히 `"col-start-2 row-start-1 flex items-center justify-between gap-4 bg-surface px-3 pt-3 md:h-16 md:border-b md:border-outline-variant md:px-6 md:pt-0"`이다.
  - T18 클래스가 그대로다: 배지 `hidden lg:inline-flex`, 이메일·플랜 `hidden lg:flex`.
  - 같은 테스트 안에서 첫 렌더를 `unmount()`(기존 28행 테스트와 같은 방식)한 뒤, `fetch`를 401 응답으로 바꿔 다시 렌더한다. `getByRole("link", { name: "로그인" }).parentElement`도 `ms-auto`를 갖는다.
- 수정 파일: frontend/src/components/topbar.tsx
- 메모:
  - contract.md 2.4. **바꾸는 것은 정확히 하나다** — 동작 묶음 `<div className="flex items-center gap-2 md:gap-3">` → `<div className="ms-auto flex items-center gap-2 md:gap-3">`.
  - header·배지·이메일·버튼·문구·순서는 그대로다. `ml-auto`(물리 속성)·`justify-end`·넘침 가림 클래스·빈 자리 표시 요소·`invisible` 배지는 금지다. `app-shell.tsx`·`sidebar.tsx`·`ui.ts`·e2e 파일은 바꾸지 않는다.
  - RED: 새 it만 돌려 `ms-auto`가 없어 실패하는 것을 본다.
    `pnpm --dir frontend exec vitest run src/components/topbar.test.tsx -t "keeps the action group at the end of the top bar when the server status is hidden"`
  - GREEN: 같은 명령이 통과하고, `pnpm --dir frontend exec vitest run src/components/topbar.test.tsx` 전체도 통과한다(63·91행 기존 기대는 바꾸지 않는다).
  - VERIFY: 공통 절의 프론트 VERIFY(lint, typecheck, test, 커버리지 100%). 고정 포트 e2e는 돌리지 않는다. 총괄이 창을 열면 아래 브라우저 확인에서 본다.
  - jsdom은 배치를 계산하지 않으므로 클래스만 검증한다.
- 커밋: `fix(frontend): keep the top bar actions at the end when the server status is hidden` (트레일러 `Task: 090-T19`)
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT — `b3236ca`. 브라우저 확인 통과.

### T5 트랙 카드가 곡명 없는 후보를 "곡명 미확인", 분류기 후보를 "가창 감지"로 보인다
- 담당: Codex
- AC: AC-15(행 배지), AC-18
- 테스트: unit — frontend/src/components/track-list.test.tsx (`it("labels a detected singing candidate without a percentage", …)`: method segment+confidence 0.134 → "가창 감지", `/가창 \d+%/` 없음, method manual → "가창 감지" 없음, chapter → 없음; `it("calls an untitled track 곡명 미확인", …)`) + "기존 테스트 변경" 표의 track-list 줄
- 수정 파일: frontend/src/components/track-list.tsx
- 메모: contract.md 3절 첫 줄, 5절. 배지 클래스는 지금 그대로, "가창 감지"는 `tabular-nums`를 뺀다. 수정·삭제·추천 확정 버튼과 aria 이름("제목 없음 …") 불변 — 기존 편집 테스트가 그대로 통과해야 한다.
- 커밋: `feat(frontend): show detected singing without a score`
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT — `604c8bd`. Claude 독립 검토 통과(spec.md 중간 기록).

### T6 헤더와 지금 재생 카드도 곡명 없는 트랙을 "곡명 미확인"으로 부른다
- 담당: Codex
- AC: AC-15
- 테스트: unit — frontend/src/components/result-header.test.tsx (`it("counts untitled tracks as 곡명 미확인", …)`), frontend/src/components/now-playing-card.test.tsx (기존 37행 기대 변경), frontend/src/components/job-view.test.tsx (419·427행), frontend/src/components/result-area.test.tsx (331행)
- 수정 파일: frontend/src/components/result-header.tsx, frontend/src/components/now-playing-card.tsx
- 메모: contract.md 3절 표. 같은 낱말을 두 파일에서 바꾸는 한 동작이라 파일 2개.
- 커밋: `feat(frontend): call untitled tracks 곡명 미확인 everywhere`
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT — `41ceaf2`. Claude 독립 검토 통과(spec.md 중간 기록).

### T7 후보 안내가 후보·미확인 수와 입력·내보내기 규칙을 한 번 보인다
- 담당: Codex
- AC: AC-16, AC-17
- 테스트: unit — frontend/src/components/candidate-summary.test.tsx (`it("summarises candidates, untitled tracks and how export treats them", …)`, `it("says whether recognition ran, or that it was not recorded", …)` — true/false/null 세 문구(null → "자동 식별 여부 미기록"), `it("renders nothing without candidates or untitled tracks", …)`)
- 수정 파일: frontend/src/components/candidate-summary.tsx
- 메모: contract.md 4절 표 문구를 그대로 복사. `Track` 타입은 `@/lib/tracks`. 챕터는 셈에서 빠진다.
- 커밋: `feat(frontend): add a candidate summary for the tracklist`
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT — `cf758db`. Claude 독립 검토 통과(spec.md 중간 기록).

### T8 결과 화면 트랙 카드에 후보 안내를 제목 아래·검색 위에 놓는다
- 담당: Codex
- AC: AC-16, AC-17(전달 경로)
- 테스트: unit — frontend/src/components/result-area.test.tsx (`it("places the candidate summary between the track heading and the search box", …)`: DOM 순서, `recognitionEnabled` 미전달 시 "자동 식별 여부 미기록")
- 수정 파일: frontend/src/components/result-area.tsx
- 메모: contract.md 4절 마지막 줄. `ResultArea` props에 `recognitionEnabled?: boolean | null = null`. `job-view.tsx`는 바꾸지 않는다(실제 값 출처는 조율 항목).
- 커밋: `feat(frontend): show the candidate summary above the track search`
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT — `21da402`. Claude 독립 검토 통과(spec.md 중간 기록).

### T9 YouTube 상태 코드를 재생 상태 이름으로 바꾼다
- 담당: Codex
- AC: AC-6
- 테스트: unit — frontend/src/lib/player.test.ts (`it("names every YouTube player state and ignores unknown codes", …)`)
- 수정 파일: frontend/src/lib/player.ts
- 메모: contract.md 1.2의 타입 전부(`PlayerStatus`, `Playback`, `INITIAL_PLAYBACK`, `PlayerCommand`, `TrackPressAction`)와 `playerStatusFromYt`만. `trackPressAction`은 T10.
- 커밋: `feat(frontend): name youtube player states`
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT — `a8c7392`. Claude 독립 검토 통과(spec.md 중간 기록).

### T10 트랙 누름이 시작·일시정지·이어 재생 중 하나로 정해진다
- 담당: Codex
- AC: AC-7
- 테스트: unit — frontend/src/lib/player.test.ts (`it.each(...)("decides what pressing a track does", …)` — contract.md 1.2 표의 모든 칸)
- 수정 파일: frontend/src/lib/player.ts
- 메모: 순수 함수. `activeTrackId` 계산은 호출하는 쪽(T13).
- 커밋: `feat(frontend): decide what pressing a track does`
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT — `000f29b`. Claude 독립 검토 통과(spec.md 중간 기록).

### T11 플레이어가 모든 YouTube 상태 변화와 그 시각을 알린다
- 담당: Codex
- AC: AC-8
- 테스트: unit — frontend/src/components/video-player.test.tsx (`it("reports each state change with the current time and polls only while playing or buffering", …)`; 기존 "polls the current time only while playing…" 테스트를 이 계약으로 교체, 나머지 테스트는 새 props로 옮긴다)
  + 기존 YT 플레이어 대역에 `pauseVideo`만 추가(아래 메모 "대역 보강", typecheck용): frontend/src/components/result-area.test.tsx, frontend/src/components/job-view.test.tsx, frontend/e2e/video-player.spec.ts, frontend/e2e/segment-timeline.spec.ts, frontend/e2e/segment-waveform.spec.ts, frontend/e2e/submit.spec.ts
- 수정 파일: frontend/src/components/video-player.tsx, frontend/src/lib/youtube.ts, frontend/src/components/result-area.tsx
- 메모: contract.md 1.4. props를 `command`·`onPlaybackChange`로 바꾸되 명령 실행 확장은 T12 — 이 태스크에서는 `command`가 `seek`일 때 지금과 같은 `seekTo(s,true)+playVideo()`만 한다. 소스 3개인 이유: props 이름이 바뀌면 호출부 `result-area.tsx`(`currentTime`→`playback.time`, `seekRequest`→`command`)도 같은 커밋에서 바뀌어야 typecheck가 통과한다. `result-area.tsx`는 호출부 이름만 바꾸고 동작은 그대로. `youtube.ts`에 `pauseVideo(): void`.
- 대역 보강(2026-12-23 사전 검토 STOPPED `.agent-reports/090-T11.md` 반영): 필수 `pauseVideo(): void`를 더하면 `onReady`의 `target: YtPlayer`와 `window.YT.Player: new (…) => YtPlayer`에 묶인 기존 대역 여섯 곳이 typecheck에서 깨진다. 이 태스크에서 **메서드 한 줄씩만** 더한다 — 다른 줄·기대·테스트 이름·개수는 바꾸지 않는다. `pauseVideo`를 선택적(`?`)으로 완화하지 않는다.
  - `result-area.test.tsx:36` `stubYt()`의 `player`, `job-view.test.tsx:88` `player` 객체 → `pauseVideo: vi.fn()` 속성 추가.
  - `e2e/video-player.spec.ts`·`segment-timeline.spec.ts`·`segment-waveform.spec.ts`의 `Player` 클래스 → `pauseVideo() { this.options.events.onStateChange?.({ data: 2 }); }` (YT 일시정지 = 상태 2, `YtCall` 유니온·`__ytCalls` 기록은 건드리지 않는다).
  - `e2e/submit.spec.ts`의 `Player` 클래스(옵션을 보관하지 않음) → `pauseVideo() { this.iframe.dataset.playing = "false"; }`.
  - e2e는 이 태스크에서 실행하지 않는다(공통 절 포트 규칙). lint·typecheck가 이 여섯 파일을 검사한다.
- result-area 기대 보정(2026-12-23 두 번째 사전 검토 STOPPED `.agent-reports/090-T11.md` 반영): AC-8·contract 1.4로 상태 이벤트가 **그 자리에서** `getCurrentTime()`을 읽어 `onPlaybackChange`를 부르므로(지금은 폴링 틱에서만 읽음), `result-area.test.tsx`에서 아래만 바꾼다. 앞의 `pauseVideo: vi.fn()` 한 줄과 합쳐 이 파일에서 허용되는 변경 전부다.
  - 상태 이벤트 호출 다섯 곳(`:184`·`:233`·`:341`의 `getLastOptions()?.events.onStateChange?.({ data: 1 })`, `:324`의 `onStateChange?.({ data: 1 })`, `:327`의 `onStateChange?.({ data: 2 })`)을 `act(() => …)`로 감싼다 — 이벤트가 곧바로 React 상태를 바꾸기 때문. 인자·순서·뒤따르는 `act(() => vi.advanceTimersByTime(…))`·주석은 그대로. `act`는 이미 1행에서 가져온다.
  - `:329` `expect(player.getCurrentTime).toHaveBeenCalledOnce()` → `expect(player.getCurrentTime).toHaveBeenCalledTimes(3)`. 셈: playing 즉시 1 + 500ms 폴링 1 + paused 즉시 1, 그 뒤 1500ms 동안 0(폴링 멈춤). 314·319행 클릭은 `seekTo`·`playVideo`만 부르고 이 대역의 `playVideo`는 상태 이벤트를 보내지 않으므로 그 앞 호출은 0회다. 숫자를 바꾸는 것 말고 느슨하게(`toHaveBeenCalled` 등) 바꾸지 않는다.
  - 바꾸지 않는 것: 테스트 이름·개수, `mockReturnValue(150|250|300)` 순서, `:186` 커서 `25%`, `:235-237` NOW PLAYING·제목·아티스트, `:330` "재생 중" 유지(T11은 강조 규칙을 바꾸지 않는다 — 토글·"일시정지됨"은 T13), `:343-347` 곡명 미확인 → 트랙 밖에서 표시 사라짐. 즉시 보고는 폴링과 같은 값(150·300)을 읽으므로 이 단언들은 그대로 통과해야 한다. 통과하지 않으면 고치지 말고 STOPPED.
  - 다른 소비자는 바꿀 것 없음(정적 확인): `job-view.test.tsx`는 상태 이벤트를 보내지 않는다(`pauseVideo` 한 줄만). e2e 네 파일은 `__ytCalls`를 `toContainEqual`·`some`·`find`로만 보고 `getCurrentTime` 횟수를 세지 않으며, 대역 `playVideo`가 동기로 상태 1을 보내 즉시 `getCurrentTime` 기록이 하나 늘 뿐이다. `submit.spec.ts`는 상태 이벤트를 보내지 않는다.
  - `video-player.test.tsx`(T11 자기 파일): "destroys an unmounted player and ignores late ready and state events"의 `getCurrentTime` 0회 단언을 유지한다 — 언마운트 뒤 상태 이벤트는 `cancelled` 확인이 `getCurrentTime()`보다 먼저여야 한다. 새 RED 테스트의 이벤트 호출도 `act`로 감싸도 된다.
- 커밋: `feat(frontend): report every youtube player state change`
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT — `7b408f7`. Claude 독립 검토 통과(spec.md 중간 기록).

### T12 플레이어가 탐색·이어 재생·일시정지 명령을 한 번씩 실행한다
- 담당: Codex
- AC: AC-9
- 테스트: unit — frontend/src/components/video-player.test.tsx (`it.each(...)("runs each command once by nonce", …)`, `it("keeps only the latest command until the player is ready", …)`)
- 수정 파일: frontend/src/components/video-player.tsx
- 메모: contract.md 1.3 표의 플레이어 호출 열. `seek` = `seekTo(s,true)`+`playVideo()`, `resume` = `playVideo()`만(seekTo 호출 0회), `pause` = `pauseVideo()`만.
- 커밋: `feat(frontend): run seek, resume and pause player commands`
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT — `5bab443`. Claude 독립 검토 통과(spec.md 중간 기록).

### T13 결과 화면이 같은 트랙 재클릭을 일시정지·이어 재생으로 바꾼다
- 담당: Codex
- AC: AC-10, AC-12, AC-11 중 플레이어 쪽(seekTo 없는 이어 재생·지금 재생 카드·행 강조). AC-11의 "일시정지됨" 표시는 T15.
- 테스트: unit — `frontend/src/components/result-area.test.tsx`에 새 `it` 셋을 **마지막 기존 테스트("shows the untitled fallback…") 뒤**에 더한다(기존 줄 번호가 밀리지 않게):
  - `it("toggles the same track between pause and resume and starts another from its start", …)` (AC-10): 트랙 A(100~200)·B(200~300), 준비 뒤 A 누름 → `seekTo(100,true)`+`playVideo` 1회; `getCurrentTime` 150으로 상태 1 → A 누름 → `pauseVideo` 1회·`seekTo`·`playVideo` 늘지 않음; 상태 2 → A 누름 → `playVideo` 1회 더·`seekTo` 늘지 않음(여전히 1회); 상태 1 → B 누름 → `seekTo(200,true)`+`playVideo`. `seekTo`가 같은 명령의 `playVideo`보다 먼저.
  - `it("follows a seek and pause made inside the youtube player", …)` (AC-11 플레이어 쪽): A 누름 → `getCurrentTime` 150·상태 1 → YouTube 안 탐색을 `getCurrentTime` 250·상태 3 → 상태 2로 흉내 → "지금 재생 중" 영역에 B 제목, B 행 `<li>`(재생 블록의 `closest("li")`)가 강조 클래스 `border-secondary`, A 행은 아님 → B 누름 → `playVideo` 1회 더, `seekTo`는 A의 1회 그대로, `pauseVideo` 0회.
  - `it("keeps seeking and playing from the timeline", …)` (AC-12 + 낙관적 갱신): ① 상태 2(일시정지)에서 타임라인 막대 클릭(`:160` 테스트와 같은 `getBoundingClientRect` 400px 흉내) → `seekTo(초,true)`+`playVideo`, `pauseVideo` 0회, 이벤트 없이 곧바로 커서 `left`가 그 초 비율. ② A 재생 중(상태 1, 150)에 B 누름 → 이벤트·타이머 없이 곧바로 B 다시 누름 → 두 번째는 `pauseVideo` 1회이고 `seekTo(200,true)`는 1회뿐(낙관적 `time`이 없으면 A로 보고 다시 seek한다).
- 수정 파일: frontend/src/components/result-area.tsx
- 메모:
  - contract.md 6.1에서 `TrackList` `playbackStatus` 전달 줄만 빼고 전부: `send(c)`(nonce +1, `seek`이면 `setPlayback(p => ({ ...p, time: c.seconds }))`), `onPlay`는 `trackPressAction(track.id, nowPlaying?.id ?? null, playback.status)` → `start` seek(트랙 시작)·`pause`·`resume`, 타임라인 `onSeek={(s) => send({ kind: "seek", seconds: s })}`. 손댈 곳은 `result-area.tsx:54` `seek`, `:80` 타임라인, `:110-114` `onPlay`. `status`는 YouTube 이벤트로만 바뀐다.
  - **범위 경계(총괄 (가) 결정, 2026-12-23):** `TrackList`에 `playbackStatus`를 넘기지 않고 `track-list.tsx`·`track-list.test.tsx`를 바꾸지 않는다(T15). 그래서 T13 동안 재생 블록 이름은 늘 "{이름} 재생"이고, 지금 재생 트랙에는 상태와 상관없이 "재생 중" 배지가 붙는다.
  - 새 테스트의 재생 블록은 T15 뒤에도 그대로 통과하도록 정확한 이름 정규식으로 찾는다: `getByRole("button", { name: new RegExp(`^${제목} (?:재생|일시정지|이어서 재생)$`) })`(이 파일 안 작은 함수로 둬도 된다).
  - 새 테스트는 "재생 중"·"일시정지됨" 문구와 재생 블록의 정확한 이름을 단언하지 않는다 — 그것은 T15(AC-11 표시·AC-14). 강조는 `<li>`의 `border-secondary`, 지금 재생은 "지금 재생 중" 영역으로 본다.
  - 테스트 대역 `pauseVideo`·`playVideo`는 상태 이벤트를 보내지 않으므로 상태는 `getLastOptions()?.events.onStateChange?.({ data })`를 `act(() => …)`로 감싸 직접 보낸다. 폴링을 볼 때만 `vi.useFakeTimers()`.
  - **기존 테스트 변경 없음.** `result-area.test.tsx`의 기존 `it`(특히 `:160` 타임라인, `:298-331` 두 번 클릭·`:330` "재생 중" 유지)과 `job-view.test.tsx`는 한 글자도 바꾸지 않고 통과해야 한다 — 그 클릭들은 상태 이벤트 전(`loading` → `start`)이다. 통과하지 않으면 고치지 말고 STOPPED. `:330`은 T15에서 바꾼다.
  - e2e는 돌리지 않는다(공통 절). 정적 확인: `video-player.spec.ts:74`·`submit.spec.ts:98`은 트랙을 한 번만 누르므로 영향이 없다.
  - RED: 새 셋 모두 실패해야 한다 — 토글·YouTube 안 탐색은 지금 늘 seek하고, 타임라인 ①의 `seekTo`+`playVideo`는 지금도 맞지만(AC-12 "지금 동작 유지") 이벤트 없는 커서 갱신과 ②가 낙관적 갱신이 없어 실패한다.
- 커밋: `feat(frontend): pause and resume the playing track on a second press`
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT — `bb65e87`. Claude 독립 검토 통과(spec.md 중간 기록).

### T14 재생 타일이 상태에 따라 이퀄라이저·일시정지·재생 아이콘을 보인다
- 담당: Codex
- AC: AC-13
- 테스트: unit — frontend/src/components/track-play-indicator.test.tsx (`it.each(["idle","playing","buffering","paused"])("draws the %s tile", …)`: `data-state`, 이퀄라이저 막대 3개 `animate-equalizer motion-reduce:animate-none`, buffering의 `[animation-play-state:paused]`, Pause 아이콘의 `group-hover:block group-focus-visible:block [@media(hover:none)]:block`), frontend/src/app/globals.test.ts (`it("defines the equalizer animation in the theme", …)`: `--animate-equalizer`와 `@keyframes equalizer`)
- 수정 파일: frontend/src/components/track-play-indicator.tsx, frontend/src/app/globals.css
- 메모: contract.md 6.2. 아이콘은 `lucide-react`의 `Play`·`Pause`. 색 토큰만(`no-color-literals.test.ts`).
- 커밋: `feat(frontend): animate the playing track tile`
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT — `4fee434`. Claude 독립 검토 통과(spec.md 중간 기록).

### T15 트랙 행의 이름·배지·타일이 재생 상태를 따른다
- 담당: Codex
- AC: AC-14, AC-11의 "일시정지됨" 표시(T13에서 옮김)
- 순서: T13·T14 다음(타일은 T14의 `TrackPlayIndicator`).
- 테스트: unit — frontend/src/components/track-list.test.tsx (`it.each(...)("names and badges the row for %s", …)`, `it("toggles with Enter and Space like a click", …)`), frontend/src/components/result-area.test.tsx (`it("passes the playback status to the track list", …)` — 아래 메모의 AC-11 표시 포함) + "기존 테스트 변경" 표의 `:330` 줄
- 수정 파일: frontend/src/components/track-list.tsx, frontend/src/components/result-area.tsx
- 메모:
  - contract.md 6.3 표. 재생 블록에 `group`. `idle` 행은 지금 이름("{name} 재생") 그대로라 기존 e2e(`video-player.spec.ts:73`) 첫 클릭은 유지된다.
  - `result-area.tsx`는 `TrackList`에 `playbackStatus={playback.status}` 한 줄만 더한다(contract 6.1, T13이 남긴 줄).
  - `it("passes the playback status to the track list", …)`(AC-11 표시·AC-14 전달): 트랙 A(100~200)·B(200~300), A 누름 → `getCurrentTime` 150·상태 1 → A 행 "재생 중"·재생 블록 이름 "A 일시정지" → YouTube 안 탐색(`getCurrentTime` 250·상태 3 → 상태 2) → B 행에 "일시정지됨"(`text-sm font-semibold text-on-surface-variant`)·이름 "B 이어서 재생", "재생 중" 없음, A 행 이름 "A 재생"·배지 없음 → "B 이어서 재생" 누름 → `seekTo` 늘지 않고 `playVideo` 1회 더.
  - `result-area.test.tsx`에서 허용되는 기존 변경은 `:330` 한 줄을 표의 두 줄로 바꾸는 것뿐이다(그 테스트의 클릭은 상태 이벤트 전이라 이름 "… 재생" 그대로). T13이 더한 세 테스트는 이름 정규식으로 재생 블록을 찾으므로 바꾸지 않고 통과해야 한다. 통과하지 않으면 STOPPED.
  - `track-list.test.tsx`에서 허용되는 기존 변경은 "기존 테스트 변경" 표의 T15 줄(`:187`·`:188`·`:195`·`:273`·`:286`·`:740`·`:744`)뿐이다 — `playbackStatus` 기본값이 `"loading"`(→ `idle`)이라 `nowPlayingTrackId`만 주던 세 테스트에 `playbackStatus="playing"`을 더하고, `playing` 행 이름 "… 일시정지"와 T14 타일(이퀄라이저·`Pause`)을 반영한다. `idle` 행 단언(`:172-180` 반복, `:197`·`:745` "Hype Boy 재생", `:104`·`:110`, `:696`·`:713`·`:729`)과 그 밖 단언은 한 글자도 바꾸지 않는다. 표에 없는 기존 단언이 깨지면 고치지 말고 STOPPED.
  - `track-list.tsx`에서 타일이 `TrackPlayIndicator`로 바뀌면 `AudioLines` import가 쓰이지 않으므로 지운다(`Play`도 그 파일에서 더 쓰이지 않으면 함께 지운다 — lint 통과 조건). 다른 import·`ICON` 사용은 그대로.
- 커밋: `feat(frontend): show play, pause and resume state on track rows`
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT — `e9a0deb`. Claude 독립 검토 통과(spec.md 중간 기록).

### T16 e2e — 후보 121개에서 클릭·키보드 토글, 모션 감소·터치 표시
- 담당: Codex
- AC: AC-19, AC-20
- 테스트: e2e — frontend/e2e/result-playback-toggle.spec.ts (`test("toggles a candidate between play, pause and resume", …)`, `test("stills the equalizer for reduced motion and shows pause on touch", …)`)
- 수정 파일: frontend/e2e/result-playback-toggle.spec.ts
- 메모: `finishedJob()` + `/timeline/{id}` 응답을 `page.route`로 후보 121개(`method:"segment"`, `title:null`, `confidence` 0.07~0.21, 30초 간격)와 `sourceUrl` YouTube로 바꾼다(`segment-waveform.spec.ts`와 같은 방식). 스텁 `pauseVideo`는 상태 2, `playVideo`는 상태 1을 보낸다. 모션 감소: `page.emulateMedia({ reducedMotion: "reduce" })` 후 막대 `getComputedStyle(el).animationName === "none"`. 터치: `browser.newContext({ hasTouch: true, isMobile: true, viewport: { width: 390, height: 844 } })`에서 재생 중 Pause 아이콘 `toBeVisible()`. 콘솔 에러 0. **유형: 확인 테스트 — T15 이후 통과.**
- 커밋: `test(e2e): toggle playback across 121 candidates`
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT — `0a55bde`. RED N/A(확인 테스트). Claude 독립 검토 통과(spec.md 중간 기록).

### T17 e2e — 결과 화면이 8개 폭·두 테마·후보 121개에서 넘치지 않는다
- 담당: Codex
- AC: AC-21
- 테스트: e2e — frontend/e2e/result-layout-widths.spec.ts (`test("fits 121 candidates at every width in both themes", …)`: 폭 8종 × `colorScheme` light/dark, `scrollWidth <= clientWidth`, 첫·마지막 후보 카드의 수정·삭제 버튼 `boundingBox` 오른쪽 ≤ 카드 오른쪽, 안내 섹션 보임, 헤더 h1에 긴 공백 없는 제목이 넘치지 않음)
- 수정 파일: frontend/e2e/result-layout-widths.spec.ts
- 메모: T16과 같은 데이터 준비(공통 함수가 필요하면 이 파일 안에 둔다 — 공용 `finished-job.ts`는 바꾸지 않는다). **유형: 확인 테스트 — T2·T3·T5·T8 이후 통과.**
- 커밋: `test(e2e): check the result screen across widths and themes`
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT — `b4acf53`. RED N/A(확인 테스트). Claude 독립 검토 통과(spec.md 중간 기록).

### T20 e2e — 홈 작업 행은 좁은 컨테이너에서 "결과 보기 →"를 숨기고 넓은 컨테이너에서 보이고, 행을 눌러 결과로 간다
- 담당: Codex
- AC: R1·AC-1의 `@5xl`(64rem = 1024px) 경계를 실제 브라우저 컨테이너 너비로 확인한다(기존 홈 e2e 회귀 복구). contract.md 2절 표형 행 "결과 보기 →" `hidden @5xl:inline`.
- 테스트: e2e — frontend/e2e/home.spec.ts (`test("shows the new home and opens a job from its row", …)` 제목 그대로, 새 test 없음)
- 수정 파일: frontend/e2e/home.spec.ts
- 유형: 확인 테스트 — 제품 코드는 T2(`cb8efa8`) 그대로 맞고 이 파일의 기대만 계약과 어긋났다(RED N/A). **제품 코드(`job-list.tsx` 등)·다른 e2e·설정은 바꾸지 않는다.** 장식 문구를 1280에서 보이게 하려고 클래스·폭·`max-w`를 바꾸는 것은 금지.
- 배경(실측 근거): `playwright.config.ts`는 `devices["Desktop Chrome"]`(1280×720)만 쓴다. 앱 셸 사이드바 17.5rem(280px) → 내용 열 1000px, `app/page.tsx` `max-w-6xl md:p-8` → 카드 936px, 카드 테두리 1px×2 → `@container` 내용 폭 934px < 1024px → `결과 보기 →`가 `display:none`(spec.md 배경 1 표: 1280 → 936, 1440 → 1088 즉 내용 폭 1086px). 넓은 쪽 경계는 뷰포트 약 1370px이라 1440을 쓴다.
- 바꿀 범위: 기존 1~21행(import, 이름 `home-${Date.now()}.wav`, `page.goto("/")`, h1 이름·`exact: true` `toBeVisible()`, "분석 모델" 영역 Pro 라디오 `toBeDisabled()`, "파일 업로드" 탭, `setInputFiles`, "분석 시작", `toHaveURL(/\/jobs\/\d+$/)`, `resultUrl`)은 한 글자도 바꾸지 않는다. 단 test 본문 첫 줄(`const name …` 앞)에 `await page.setViewportSize({ width: 1280, height: 720 });` 한 줄을 더한다(지금 기본값과 같아 위 단언에는 영향 없음, 좁은 폭을 명시해 고정). 22~26행만 아래 모양으로 바꾼다.
  ```ts
  await page.goto("/");
  const row = page.getByRole("region", { name: "최근 작업" }).getByRole("link").filter({ hasText: name });
  const cue = row.getByText("결과 보기 →");
  const containerWidth = () => row.evaluate((el) => {
    const card = el.parentElement?.parentElement;
    if (!card?.classList.contains("@container")) throw new Error("job list card is not the @container");
    return card.clientWidth;
  });

  await expect(row).toBeVisible();
  const narrow = await containerWidth();
  expect(narrow).toBeGreaterThanOrEqual(384);
  expect(narrow).toBeLessThan(1024);
  await expect(cue).toHaveCount(1);
  await expect(cue).toBeHidden();

  await page.setViewportSize({ width: 1440, height: 900 });
  await expect.poll(containerWidth).toBeGreaterThanOrEqual(1024);
  await expect(row).toBeVisible();
  await expect(cue).toBeVisible();
  await row.click();
  await expect(page).toHaveURL(resultUrl);
  ```
- 메모:
  - 폭은 정확히 1280(좁음, 행형 384~<1024)과 1440(넓음, 표형 ≥1024) 두 개다. 다른 폭·`test.step`·스크린샷·픽스처·`page.route`를 더하지 않는다. 1440에서 다시 `goto`하지 않는다(컨테이너 쿼리는 크기 변경에 바로 따른다. 그래서 `expect.poll`로 너비를 기다린다).
  - `clientWidth`는 테두리를 뺀 폭이고 카드에 padding이 없어 컨테이너 쿼리가 보는 내용 폭과 같다. `@container` 클래스 확인은 측정 대상이 진짜 컨테이너인지 지키는 가드다 — 지우거나 `?? 0`으로 바꾸지 않는다. 경계 값(384·1024)을 느슨하게 하거나 `toBeHidden`·`toBeVisible`을 `toBeAttached`만으로 낮추지 않는다.
  - `cue`는 `aria-hidden` 장식이라 접근성 이름이 아니라 `getByText`로 찾는다(기존 줄과 같은 선택자). 행 클릭은 넓은 폭에서 한 번, 이동 단언은 기존 `resultUrl` 그대로.
  - `any`·`@ts-ignore` 금지. 새 의존성·헬퍼 파일 없음.
  - 가드 확인(커밋하지 않음): 넓은 쪽 `setViewportSize`의 width를 잠시 1280으로 바꿔 `expect.poll(...).toBeGreaterThanOrEqual(1024)`가 실패하는 것을 한 번 보고 1440으로 되돌린다. 이어서 좁은 쪽 `toBeHidden()`을 잠시 `toBeVisible()`로 바꿔 097-T14와 같은 실패(숨은 요소)를 한 번 보고 되돌린다. 커밋 이동·`git stash`·되돌리기 커밋 금지. 두 실패 출력은 보고서에 남긴다.
  - VERIFY: 공통 절 프론트 VERIFY(lint, typecheck, test, 커버리지 100%) + **총괄이 고정 포트 직렬 창을 열어 줄 때만** `pnpm --dir frontend exec playwright test e2e/home.spec.ts`(1 passed). 창이 없으면 e2e를 돌리지 않고 그렇다고 보고한다. 다른 세션 서버를 끄지 않는다.
  - 커밋 범위 확인: `python scripts/agent_scope.py --range HEAD~1..HEAD` 종료 0(이 파일 하나).
- 커밋: `test(e2e): check the home row cue across the job list container breakpoint` (트레일러 `Task: 090-T20`, `Co-Authored-By: Codex`)
- [x] RED(N/A, 가드 실패 2회 확인)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT — `5a04c06`. Claude 독립 검토 통과(spec.md 중간 기록).

---

## T18 브라우저 확인 (Claude, 총괄의 고정 포트 직렬 창에서만, Codex 태스크 아님)

T18 커밋 뒤, T4 재실행 전에 한 번. 코드·테스트 파일을 바꾸지 않고 `.agent-reports/090-T4-diag/` 진단 스크립트(같은 픽스처·인증·오프라인 글꼴 대체)를 HEAD 빌드에 다시 돌린다.

- 홈·`/jobs` × 768·800·900·1000·1023: 문서 `scrollWidth ≤ clientWidth`, 넘치는 요소 0개.
- 상단바 × 640·700·767·768·800·850·900·950·1000·1023·1024·1100·1280·1440: PRO 문구·"로그아웃" 문구 높이가 한 줄(진단 기준 20px), 문서 넘침 0. 640~1023에서 서버 상태 배지·이메일 블록 `display: none`, **1023px 숨김 / 1024px 보임** 경계, 1024px 이상에서 배지 높이 한 줄(26px)·이메일 블록 보임.
- 로그아웃 버튼 상자가 header 내용 오른쪽 안에 있다(버튼 `right ≤ header right − padding-right`).
- 기존 `frontend/e2e/shell.spec.ts`(375px 이메일 숨김, 1280px 이메일 보임) 통과.
- 결과와 스크린샷은 `.agent-reports/090-T18-browser/`(gitignore). 통과하면 T4 재실행, 실패하면 T4를 돌리지 않고 원인을 다시 보고한다.
- **결과(2026-12-22, `c479b32`):** 위 항목 모두 통과. 대신 768~1023px에서 로그아웃 right가 704로 고정되는 왼쪽 붙음을 찾았다(spec.md 배경 6) → T19.

## T19 브라우저 확인 (Claude, 총괄의 고정 포트 직렬 창에서만, Codex 태스크 아님)

T19 커밋 뒤 한 번. 코드·테스트 파일을 바꾸지 않는다. `.agent-reports/090-T18-browser/topbar.cjs`(같은 인증·외부 요청 차단, 글꼴 대체는 일반 빌드가 실패할 때만)와 `.agent-reports/090-T4-diag/diag.cjs`를 HEAD 빌드에 돌린다. 기준은 contract.md 2.4다.

- 상단바 × 640·700·767·768·800·850·900·950·1000·1023·1024·1100·1280·1440:
  - `|동작 묶음 right − (header right − padding-right)| ≤ 1px`, `|로그아웃 버튼 right − 같은 값| ≤ 1px`.
  - 문서 넘침 0, 넘침 요소 0. PRO·로그아웃 문구 20px 한 줄.
  - 배지·이메일은 1023 숨김 / 1024 보임(배지 26px). T18 결과와 같아야 한다.
  - 640·700·767·1024·1100·1280·1440의 로그아웃 right는 T18 값(628·688·755·1000·1076·1256·1416)과 ±1px.
  - 1024px 이상에서 배지 left는 header 내용 시작과 ±1px.
- 홈·`/jobs` × 768·800·900·1000·1023: `scrollWidth == clientWidth`, 넘침 요소 0.
- 로그아웃 상태(쿠키 없이 `/login`이 아닌 화면이 상단바를 그리면 그 화면)에서도 `로그인` 링크 right가 header 내용 끝과 ±1px. 상단바를 그리는 로그아웃 화면이 없으면 단위 테스트로 갈음하고 그렇게 기록한다.
- 기존 `frontend/e2e/shell.spec.ts` 2개와 T4 `frontend/e2e/job-list-layout.spec.ts`를 내용 그대로 다시 통과한다.
- 결과와 변경 전·후 스크린샷은 `.agent-reports/090-T19-browser/{before,after}/`(before는 `090-T18-browser/after` 복사). 실패하면 원인을 보고하고 다음 태스크로 넘어가지 않는다.
- **결과(2026-12-23, `b3236ca`):** 모두 통과. 14개 폭에서 묶음·로그아웃 right 차이 0px, 넘침 0, 1023 숨김 / 1024 보임(배지 26px, left 차이 0). T18 기준 7개 폭 값 그대로, 768~1023은 704 고정 → 내용 끝(744~999). 로그아웃 상태 `/`의 `로그인` 링크도 차이 0. 홈·`/jobs` 10개 조합 넘침 0. shell 2개·T4 1개 `3 passed`. 근거 `.agent-reports/090-T19-browser/README.md`.

## Claude 검증 (spec-verify, Codex 태스크 아님)

- test-pipeline 전체(백엔드 변경 없음 확인 포함).
- 실제 브라우저(Playwright, 고정 포트 직렬 창) 전후 스크린샷: 홈·전체 기록·결과 화면 × 320·375·390·768·1024·1280·1440·1920 × 라이트·다크.
  전(before)은 `9d066fb`, 후(after)는 마지막 커밋. 경로 `.agent-reports/090-screens/{before,after}/`.
- 키보드만으로: Tab으로 작업 행 → Enter 이동, 트랙 재생 블록 → Space 재생 → Space 일시정지 → Enter 이어 재생, 포커스 링과 일시정지 아이콘 표시.
- 실제 YouTube 임베드(네트워크 허용 창이 있을 때만): 플레이어 안 직접 재생·일시정지·탐색·끝까지 재생 → 트랙 표시·커서 동기화. 못 하면 사유를 기록.
- 121개에서 재생 중 500ms 갱신이 편집 폼 포커스·스크롤을 잃게 하지 않는지(편집 폼 열어 둔 채 10초 재생).
- 계약 대조 표(codex-relay 4절 3번).
- **결과(2026-12-23, `9d066fb..0bf8b8f`): 통과.** 상세 표는 spec.md "검증 기록 — spec-verify", 원본은 `.agent-reports/090-screens/VERIFY.md`(gitignore).
  - [x] test-pipeline: lint·typecheck 0, Vitest 82 files / 441 tests, 100%(1344/1251/393/1173), build 0, Playwright 전체 `46 passed`(home·stream-monitor 포함, WSL 백엔드). 백엔드 diff 0.
  - [x] 전후 스크린샷 96장씩(`before/screens/`·`after/screens/<화면>-<폭>-<테마>.png`): 후 넘침 0·테마 실제 전환·mono 96px; 전은 768px에서 32px 넘침.
  - [x] 키보드만: Tab 작업 행 → Enter → Tab 재생 블록 → Space 재생 → Space 일시정지 → Enter 이어 재생, 포커스 링·일시정지 아이콘 보임.
  - [x] 121개 재생 중 편집 10초: 포커스·값·캐럿·스크롤 불변, 폴링 21회.
  - [x] 계약 대조 표: 16항목 일치, 추가·다름·없음 0.
  - 실제 YouTube 임베드: **확인 못 함**(네트워크 허용 창 없음, 이 항목은 조건부라 Done을 막지 않는다). 로컬 대역·단위 테스트로만 확인.
  - 한계: JetBrains Mono는 오프라인 목 빌드 + 실제 woff2 교체로 확인, e2e는 Windows 프론트 + WSL 백엔드 혼합(spec.md 검증 기록 5).
