# 086 태스크

규칙: 태스크 하나 = 한 문장 동작 하나 = 테스트 함수 1~2개 = 소스 파일 1~2개 = 커밋 하나
(CONTRIBUTING.md 5.1). 모든 수용 기준은 아래 표에서 태스크 하나 이상에 연결돼야 한다.

공통
- **구현은 Codex**(codex-relay). 문서(PRD FR-32, ERD `user_settings`, 계약 색인, DESIGN.md)는 스펙 정의 커밋에서 갱신했다.
- 백엔드 VERIFY: `uv run ruff check . && uv run ruff format --check . && uv run mypy && uv run pytest`(커버리지 100%). 프런트 VERIFY: `pnpm --dir frontend lint && pnpm --dir frontend typecheck && pnpm --dir frontend test`(Node 22).
- 테스트에서 실제 yt-dlp·네트워크를 부르지 않는다(`subprocess.run` 흉내, 085까지와 같다). 새 의존성 없음. 아키텍처 가드(새 최상위 패키지 금지, `ingest`에 ML 라이브러리 금지).
- 값·문구·클래스는 [contract.md](contract.md)에서 **그대로 복사**. 프런트 응답은 가드로(`as` 없음).

## 기존 테스트 변경
- T7: `frontend/src/components/submit-panel.test.tsx` — 패널이 이제 `RecentLives`를 그리고 그것이 마운트 때 fetch를 한다. 기존 테스트의 fetch 흉내·`mock.calls[0]` 기대가 깨지지 않게
  파일 맨 위에 `vi.mock("./recent-lives", () => ({ RecentLives: ({ onPick }: { onPick: (url: string) => void }) => <button type="button" onClick={() => onPick("https://youtu.be/picked")}>최근 라이브 흉내</button> }))`를 더한다(새 테스트도 이 흉내를 쓴다). 기존 기대값은 바꾸지 않는다.
- T6: `frontend/src/components/topbar.test.tsx` — 로그인 상태 기대에 링크 "설정"이 더해진다(기존 기대는 그대로).

## 수용 기준 → 태스크

| AC | 태스크 |
|---|---|
| AC-1 | T2 |
| AC-2 | T1 |
| AC-3 | T3 |
| AC-4 | T5 |
| AC-5 | T6 |
| AC-6 | T7 |
| AC-7 | T8 |
| AC-8 | T9 |
| AC-9 | T10, T9 (VERIFY와 spec-verify) |
| AC-10 | (문서 — 스펙 정의 커밋에서 갱신, spec-verify에서 확인) |
| AC-11 | T11, T12, T13, (설계 대조 점검·spec-verify 스크린샷) |

## 태스크

### T1 채널 주소를 정규화하고 최근 다시보기를 한 번에 읽는다
- 담당: Codex
- AC: AC-2
- 테스트: unit — tests/test_channel.py (새 파일. `normalize_channel_url` 허용·거부 경우들(AC-1의 주소 포함), `recent_streams` AC-2 — `patch("subprocess.run", …)`로 `entries` JSON, 실패·JSON 아님·`TimeoutExpired` → `ChannelReadError`, `SETLISTER_FAKE_CHANNEL_STREAMS` 설정 시 yt-dlp를 부르지 않음)
- 수정 파일: src/setlister/ingest/channel.py
- 메모: 계약 "채널 목록". `pytestmark = pytest.mark.unit`.
- 커밋: feat(ingest): list a channel's recent live replays
- [x] RED (channel 모듈 없음)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (9678002)

### T2 내 YouTube 채널 설정을 저장하고 읽는다
- 담당: Codex
- AC: AC-1
- 테스트: integration — tests/test_settings_api.py (새 파일. AC-1)
- 수정 파일: src/setlister/db/models.py, src/setlister/api/schemas.py, src/setlister/api/routers/settings.py, src/setlister/api/main.py
- 메모: 계약 "데이터"·"API" `GET`·`PUT`. `authed_client` 픽스처. 검사기에서 `normalize_channel_url`이 None이면 `ValueError`(→422).
- 커밋: feat(api): store the user's YouTube channel setting
- [x] RED (설정 API 없음)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (76d03e8)

### T3 저장된 채널의 최근 다시보기를 준다
- 담당: Codex
- AC: AC-3
- 테스트: integration — tests/test_settings_api.py (`test_recent_lives_lists_the_channel_streams`·`…_404s_without_a_channel`·`…_502s_when_the_channel_cannot_be_read`, `monkeypatch`로 `recent_streams` 흉내)
- 수정 파일: src/setlister/api/routers/settings.py, src/setlister/api/schemas.py
- 메모: 계약 "API" `GET /settings/recent-lives`.
- 커밋: feat(api): list recent lives from the saved channel
- [x] RED (recent-lives 경로 없음)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (fcdca2b)

### T4 프런트가 설정과 최근 다시보기를 부른다
- 담당: Codex
- AC: AC-4, AC-6
- 테스트: unit — frontend/src/lib/settings.test.ts (새 파일. 세 함수의 상태 코드 → 결과, 가드 실패 → null/failed, `credentials: "include"`, `PUT` 본문)
- 수정 파일: frontend/src/lib/settings.ts
- 메모: 계약 "`lib/settings.ts`".
- 커밋: feat(ui): call the settings API
- [x] RED (lib 없음)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (51cb083)

### T5 설정 화면에서 채널을 저장하고 지운다
- 담당: Codex
- AC: AC-4
- 테스트: unit — frontend/src/components/settings-form.test.tsx (새 파일. `vi.mock("@/lib/settings", …)`. AC-4, 비로그인 안내), frontend/src/app/settings/page.test.tsx (새 파일. h1 "설정"과 영역 "YouTube 채널" — 폼 흉내)
- 수정 파일: frontend/src/components/settings-form.tsx, frontend/src/app/settings/page.tsx
- 메모: 계약 "설정 화면". 아이콘 `Youtube`(lucide 이름 확인 — 없으면 `Tv`로 하고 보고서에 적기).
- 커밋: feat(ui): add the settings page
- [x] RED (설정 화면 없음)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (c7b99e1)

### T6 상단바에 설정 링크가 있다
- 담당: Codex
- AC: AC-5
- 테스트: unit — frontend/src/components/topbar.test.tsx (로그인 상태에 링크 "설정" `href="/settings"`·아이콘, 비로그인엔 없음)
- 수정 파일: frontend/src/components/topbar.tsx
- 메모: 계약 "상단바". 아이콘 `Settings`. "기존 테스트 변경" T6.
- 커밋: feat(ui): link settings from the top bar
- [x] RED (설정 링크 없음)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (73fac7f)

### T7 제출 패널에서 최근 라이브를 고르면 바로 분석한다
- 담당: Codex
- AC: AC-6
- 테스트: unit — frontend/src/components/submit-panel.test.tsx (`it("analyses a picked recent live right away", …)`: 흉내 버튼 클릭 → 링크 칸 값 `https://youtu.be/picked`, `fetch`가 `…/jobs/youtube`로 `{url: "https://youtu.be/picked"}`를 보냄, 성공이면 `/jobs/<id>`로 이동)
- 수정 파일: frontend/src/components/submit-panel.tsx, frontend/src/components/recent-lives.tsx
- 메모: 계약 "제출 패널"(링크 제출을 `submitYoutube(url)`로 뽑기). `recent-lives.tsx`는 이 태스크에서 Props 타입과 자리만 갖는 **빈 껍데기**(`return null`)로 만들고 동작은 T8. "기존 테스트 변경" T7.
- 커밋: feat(ui): analyse a picked recent live from the submit panel
- [x] RED (고르기 연결 없음)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (808567b)

### T8 최근 내 라이브 줄이 상태별로 칩·안내를 보인다
- 담당: Codex
- AC: AC-7, AC-6
- 테스트: unit — frontend/src/components/recent-lives.test.tsx, frontend/src/components/submit-panel.test.tsx (T7이 빈 껍데기용으로 넣은 "keeps recent lives as an empty placeholder" 테스트 삭제만) (recent-lives.test.tsx는 새 파일. `vi.mock("@/lib/settings", …)`. 칩 2개(제목·길이·이름 "… 분석하기")·클릭 시 `onPick(url)`·`disabled` 반영, noChannel 링크 `/settings`, failed 문구, 0개 문구, signedOut → 비어 있음, 불러오는 중 문구)
- 수정 파일: frontend/src/components/recent-lives.tsx
- 메모: 계약 "최근 내 라이브". 아이콘 `History`. 기존 테스트 변경(T8 STOPPED 뒤 보완): T7이 빈 껍데기를 덮으려고 `submit-panel.test.tsx`에 넣은 "keeps recent lives as an empty placeholder"(`vi.importActual`로 실제 컴포넌트를 그려 비어 있고 fetch가 없다고 기대)는 이 태스크의 실제 동작과 반대이므로 지운다. 나머지 제출 패널 테스트는 그대로.
- 커밋: feat(ui): show recent lives as quick picks
- [x] RED (칩 없음)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (18b8723)

### T10 fix: 채널 미설정이 오류 응답이 아니다
- 담당: Codex
- AC: AC-3, AC-7, AC-9
- 테스트: integration — tests/test_settings_api.py (채널 없음 → 200 `{"channelSet": false, "items": []}`, 있음 → `channelSet: true`; 기존 404 기대를 이것으로 바꾼다), unit — frontend/src/lib/settings.test.ts (200 `channelSet: false` → noChannel, `channelSet: true` → ok, 404 기대는 지움)
- 수정 파일: src/setlister/api/routers/settings.py, src/setlister/api/schemas.py, frontend/src/lib/settings.ts
- 메모: 계약 "API" `GET /settings/recent-lives`와 "`lib/settings.ts`" 보완(2026-12-05 T9 STOPPED — 채널 미설정 404가 홈을 거치는 모든 e2e의 콘솔 오류가 됐다). 스키마 `RecentLivesOut`에 `channel_set: bool`(alias `channelSet`). 컴포넌트(`recent-lives.tsx`)는 결과 종류가 같아서 바꾸지 않는다.
- 커밋: fix(api): answer a missing channel with an empty list, not 404
- [x] RED (채널 없음 404)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (b4fe9c9)

### T9 실제 서버로 채널을 저장하고 최근 라이브를 골라 분석한다
- 담당: Codex
- AC: AC-8, AC-9
- 테스트: e2e — frontend/e2e/recent-lives.spec.ts (새 파일. `/settings`에서 채널 `https://www.youtube.com/@e2e` 저장 → 홈 링크 탭에 "최근 내 라이브"와 흉내 다시보기 칩 → 칩 클릭 → URL `/jobs/\d+`. **`afterEach`에서 `PUT /settings {youtubeChannelUrl: null}`로 되돌린다**(e2e 계정을 다른 스펙과 같이 쓴다)), frontend/e2e/e2e-env.ts (`E2E_ENV`에 `SETLISTER_FAKE_CHANNEL_STREAMS`: `JSON.stringify({ entries: [{ id: "e2e-live-1", title: "E2E 노래방송 다시보기", duration: 3, thumbnails: [] }] })`)
- 수정 파일: frontend/e2e/recent-lives.spec.ts, frontend/e2e/e2e-env.ts
  - 유형: 확인 테스트 — T1~T8·T10 뒤 처음부터 통과한다. 가드 확인: 칩 이름 기대를 한 글자 바꿔 실패를 확인하고 되돌린다(보고서에 적기).
- 메모: e2e 백엔드에서 실제 유튜브 제출은 yt-dlp가 네트워크를 타 실패한다 → 먼저 `finishedJob`(e2e/finished-job.ts)으로 끝난 업로드 작업 하나를 만들어 그 id를 얻고, `page.route`로 `POST http://localhost:8000/jobs/youtube`를 가로채 요청 본문의 `url`이 `https://www.youtube.com/watch?v=e2e-live-1`인지 확인한 뒤 `202 {jobId: <그 id>, status: "done"}`로 응답한다. 칩 클릭 → `/jobs/<그 id>`. VERIFY에 이 스펙과 전체 `pnpm --dir frontend test:e2e`, 백엔드 `uv run pytest`. 포트가 쓰이고 있으면 STOPPED.
- 커밋: test(e2e): save a channel and analyse a recent live
- [x] RED N/A (확인 테스트)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (408e98a)

### T11 fix: 긴 제목 칩이 좁은 화면에서 말줄임된다
- 담당: Codex
- AC: AC-11
- 테스트: unit — frontend/src/components/recent-lives.test.tsx (칩 버튼이 `min-w-0`·`max-w-full` 클래스를 갖고 제목 span이 `truncate`)
- 수정 파일: frontend/src/components/recent-lives.tsx
- 메모: 계약 "배치 규칙"·칩 className(2026-12-05 설계 대조 점검 — 375px에서 긴 제목 칩이 잘리지 않고 가로 237px 넘쳤다). 클래스 `min-w-0` 하나만 더한다. 같은 스펙 테스트 중 칩 className 전체를 고정한 기대가 있으면 함께 고친다(grep `max-w-full` frontend/src/components/*.test.tsx).
- 커밋: fix(ui): truncate long recent-live titles on narrow screens
- [x] RED (min-w-0 없음)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (6614132)

### T12 fix: 좁은 화면 상단바에서 로그아웃이 아이콘만 보여 로고가 잘리지 않는다
- 담당: Codex
- AC: AC-11
- 테스트: unit — frontend/src/components/topbar.test.tsx (로그아웃 버튼 이름은 여전히 "로그아웃"(aria-label), 글자 span에 `hidden sm:inline`, 아이콘 있음)
- 수정 파일: frontend/src/components/topbar.tsx
- 메모: 계약 "상단바" 보완(2026-12-05 설계 대조 점검 — 설정 버튼이 늘어 375px에서 로고가 "TrackSy"로 잘렸다). 아이콘 `LogOut`. 기존 테스트·e2e는 이름 "로그아웃"으로 버튼을 찾으므로 aria-label로 이름을 지킨다. 텍스트 내용(`toHaveTextContent`)을 기대하는 같은 스펙·기존 테스트가 있으면 함께 고친다(grep `로그아웃` frontend/src frontend/e2e).
- 커밋: fix(ui): show an icon-only logout button on narrow screens
- [x] RED (글자 span hidden 없음)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (54ec048)

### T13 fix: 좁은 화면에서 홈 grid가 긴 칩 제목만큼 넓어지지 않는다
- 담당: Codex
- AC: AC-11
- 테스트: unit — frontend/src/app/page.test.tsx (제출 패널과 모델 카드를 감싸는 grid가 `grid-cols-1` 클래스를 갖는다 — 기존 `lg:grid-cols-[minmax(0,3fr)_minmax(0,2fr)]`는 그대로)
- 수정 파일: frontend/src/app/page.tsx
- 메모: 계약 "배치 규칙" 보완(2026-12-05 — T11 뒤에도 375px에서 237px 넘침. 칩의 `min-w-0`은 칩 줄 안만 풀고, `lg` 아래의 기본 `auto` grid 열은 min-content(가장 긴 제목 한 줄)까지 넓어진다). 클래스 `grid-cols-1` 하나만 더한다.
- 커밋: fix(ui): keep the home grid within narrow screens
- [x] RED (grid-cols-1 없음)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (00a9c61)
