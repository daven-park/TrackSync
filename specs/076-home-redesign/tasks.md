# 076 태스크

규칙: 태스크 하나 = 한 문장 동작 하나 = 테스트 함수 1~2개 = 소스 파일 1~2개 = 커밋 하나
(CONTRIBUTING.md 5.1). 모든 수용 기준은 아래 표에서 태스크 하나 이상에 연결돼야 한다.

공통
- **구현은 Codex**(codex-relay). 문서는 스펙 정의 커밋에서 이미 갱신했다(DESIGN.md 11장·PRD FR-22). 이 스펙에 `담당: Claude` 태스크는 없다.
- 프런트만 바뀐다. VERIFY: `pnpm --dir frontend lint && pnpm --dir frontend typecheck && pnpm --dir frontend test`
  (Node 22: 명령 앞에 `PATH=$HOME/.nvm/versions/node/v22.21.1/bin:$PATH`). e2e 태스크(T10)는 `pnpm --dir frontend test:e2e e2e/home.spec.ts`도.
- 값·문구·클래스는 [contract.md](contract.md)에서 **그대로 복사**한다. 색은 토큰 클래스만(hex 금지 — `no-color-literals.test.ts`).
  버튼·입력칸 클래스는 `frontend/src/components/ui.ts` 상수를 쓴다(새로 문자열을 만들지 않는다 — `ui-classes.test.ts`가 `bg-primary`+`text-on-primary` 복사본을 막는다).
- 클래스 비교는 `toHaveClass(...CONST.split(" "))` 또는 `toHaveClass("a", "b")`. 요소는 role·이름으로 찾는다(기존 테스트 방식).
- 접근 가능한 이름은 계약이 바꾸라고 한 것(링크 입력칸 이름) 말고는 바꾸지 않는다. 기존 e2e 셀렉터: 탭 "YouTube 링크"·"파일 업로드", 버튼 "분석 시작", 라벨 "파일 선택",
  텍스트박스 이름 `/YouTube/`, 영역 "최근 작업", 텍스트 `/^총 \d+건$/`, `heading level 1`.
- 클립보드는 테스트에서 `vi.stubGlobal("navigator", { ...navigator, clipboard: { readText: vi.fn() } })` 같은 식으로 흉내 낸다. jsdom에는 `navigator.clipboard`가 없을 수 있다.

## 기존 테스트 변경
- T3: `frontend/src/app/page.test.tsx`의 `h1` 이름과 설명 문장 기대값 — 히어로 문구가 바뀐다(R1).
- T4: `frontend/src/components/submit-panel.test.tsx`의 `getByLabelText("YouTube 링크")` → `getByLabelText("YouTube 다시보기 링크")` — 입력칸 이름이 보이는 라벨로 바뀐다(R3).
- T6: 같은 파일의 `toHaveClass(...BUTTON_PRIMARY.split(" "))`(분석 시작) → `BUTTON_PRIMARY_LG` — 큰 버튼으로 바뀐다(R5).
- T7: `frontend/src/components/job-list.test.tsx` "draws the list as a card…"의 `segmenting.parentElement`가 `CARD`와 `divide-y`를 함께 갖는다는 기대 — 이제 행은 `divide-y` 안쪽 div에,
  `CARD`는 그 바깥 div에 있다(R7). 같은 파일 "explains the copy format"은 문구가 그대로라 통과해야 한다(위치만 카드 안으로).

## 수용 기준 → 태스크

| AC | 태스크 |
|---|---|
| AC-1 | T3 |
| AC-2 | T3 |
| AC-3 | T4 |
| AC-4 | T5 |
| AC-5 | T4 |
| AC-6 | T6 |
| AC-7 | T1, T6 |
| AC-8 | T2, T11 |
| AC-9 | T2 |
| AC-10 | T7 |
| AC-11 | T8 |
| AC-12 | T9 |
| AC-13 | T2, T4 |
| AC-14 | T10 |
| AC-15 | (기존 Playwright 전체 — T10 VERIFY와 spec-verify) |
| AC-16 | (문서 — 스펙 정의 커밋에서 갱신, spec-verify에서 확인) |
| AC-17 | (설계 대조 점검·spec-verify 스크린샷) |

## 태스크

### T1 ui.ts에 카드 폭을 채우는 큰 주 버튼 상수가 있다
- 담당: Codex
- AC: AC-7
- 테스트: unit — frontend/src/components/ui.test.ts (`it("has a large primary button that fills its card", …)`: `BUTTON_PRIMARY_LG`가 `h-12`·`w-full`·`px-6`·`text-base`·`bg-primary`·`text-on-primary`·`focus-visible:outline-secondary`를 포함하고 `h-10`·`px-4`를 포함하지 않는다)
- 수정 파일: frontend/src/components/ui.ts
- 메모: 계약 "`ui.ts` 추가 상수"의 한 줄을 그대로 넣는다(`BUTTON_PRIMARY.replace("h-10", "h-12").replace("px-4", "w-full px-6 text-base")`). 기존 `_SM` 상수 바로 아래. 기존 ui.test.ts의 스타일을 따른다.
- 커밋: feat(ui): add a large primary button class
- [x] RED (상수 없음(TypeError))  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (5594733)

### T2 분석 모델 카드가 표준을 선택된 채로, Pro를 준비 중으로 보인다
- 담당: Codex
- AC: AC-8, AC-9, AC-13
- 테스트: unit — frontend/src/components/analysis-model-card.test.tsx (새 파일)
  - `it("shows the standard model selected and Pro as coming soon", …)`: `getByRole("region", { name: "분석 모델" })`, `getByRole("radiogroup", { name: "분석 모델 선택" })`,
    `getByRole("radio", { name: /표준/ })`가 checked·enabled, `getByRole("radio", { name: /Pro/ })`가 disabled, 배지 "기본 · 무료"·"준비 중", 계약의 표준·Pro 설명과 기능 3줄 문구, 두 라디오에 `focus-visible:outline-secondary`
  - `it("keeps the standard model selected when Pro is clicked", …)`: `fireEvent.click(Pro 라디오)` 뒤에도 표준 checked, Pro not checked
- 수정 파일: frontend/src/components/analysis-model-card.tsx (새 파일)
- 메모: 계약 "분석 모델 카드"의 구조·클래스·문구를 그대로. 라디오 이름이 라벨 전체 글자가 되므로 `name: /표준/`처럼 정규식으로 찾는다. 표준 라디오는 `checked readOnly`, Pro는 `disabled`.
  `"use client"`는 필요 없다(상태·이벤트 핸들러 없음). `CARD`·`FOCUS`는 `./ui`에서 가져온다.
- 커밋: feat(ui): show the analysis model card with Pro coming soon
- [x] RED (모듈 없음)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (572a8ee, 검토 수정 e7ed0c8 — label 안 phrasing 요소만)

### T3 홈이 두 줄 히어로와 제출·모델 2단 배치를 보인다
- 담당: Codex
- AC: AC-1, AC-2
- 테스트: unit — frontend/src/app/page.test.tsx (기존 `it("shows the intro, the submit panel and the recent jobs without a song table", …)`을 새 문구로 고치고, `it("puts the submit panel and the model card side by side on wide screens", …)` 추가:
  `getByRole("main")`이 `max-w-6xl`, `getByRole("tablist")`가 들어 있는 제출 패널 `section`과 `getByRole("region", { name: "분석 모델" })`의 부모가 같은 요소이고 그 요소가 `lg:grid-cols-[minmax(0,3fr)_minmax(0,2fr)]`)
  - AC-1: `getByRole("heading", { level: 1, name: "유튜브 라이브 다시보기에서 부른 곡의 타임라인을 자동으로 정리하세요" })`, `getByText("타임라인")`이 `text-secondary`, 계약의 설명 문장
- 수정 파일: frontend/src/app/page.tsx
- 메모: 계약 "화면 구조"를 그대로. `<br />` 앞에 `{" "}`를 둬 접근 가능한 이름에 공백이 들어가게 한다. 제출 패널의 바깥 요소는 지금 `section`(role 없음)이다 — 부모 비교는 `tablist.closest("section")?.parentElement`로 한다.
  기존 테스트의 fetch 스텁(`never answers`)을 그대로 쓴다.
- 커밋: feat(ui): lay out the home hero with the submit and model cards
- [x] RED (옛 h1 문구)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (9224e2c)

### T4 링크 칸에 보이는 라벨과 클립보드 붙여넣기 버튼이 있다
- 담당: Codex
- AC: AC-3, AC-5, AC-13
- 테스트: unit — frontend/src/components/submit-panel.test.tsx
  - `it("labels the link field and pastes the clipboard into it", …)`: `getByLabelText("YouTube 다시보기 링크")`가 입력칸, `getByRole("textbox", { name: /YouTube/ })`도 같은 요소, `navigator.clipboard.readText`가 `"https://youtu.be/x"`를 주게 하고
    "붙여넣기" 클릭 → 입력칸 값이 그 글자, "분석 시작" 활성, "붙여넣기" 버튼이 `BUTTON_OUTLINE` 클래스(`focus-visible:outline-secondary` 포함)
  - 기존 "fills the selected tab…" 테스트의 `getByLabelText("YouTube 링크")`를 `getByLabelText("YouTube 다시보기 링크")`로 고친다
- 수정 파일: frontend/src/components/submit-panel.tsx
- 메모: 계약 "제출 패널"의 링크 라벨·링크 줄·붙여넣기 동작. `useId`를 `react`에서 가져온다. 입력칸의 `aria-label="YouTube 링크"`(지금 124줄)는 지운다. 붙여넣기 핸들러는 `async`로 `navigator.clipboard.readText()`를 기다린 뒤
  `setUrl(text)`·`setError(null)`. 이 태스크는 **성공 경로만** 구현한다(`try`·`?.` 없이). 실패 처리(거절·미지원)는 T5가 더한다.
- 커밋: feat(ui): label the link field and paste from the clipboard
- [x] RED (라벨·붙여넣기 없음)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (91a7a0c)

### T5 클립보드를 읽지 못하면 직접 붙여넣으라고 알린다
- 담당: Codex
- AC: AC-4
- 테스트: unit — frontend/src/components/submit-panel.test.tsx (`it("explains when the clipboard cannot be read", …)`: ① `readText`가 reject → "클립보드를 읽을 수 없어요. 직접 붙여넣어 주세요" 보임, 입력칸 값 그대로 ② `navigator.clipboard`가 `undefined` → 같은 문구)
- 수정 파일: frontend/src/components/submit-panel.tsx
- 메모: 오류는 기존 `error` 상태(`Failure`, `signIn: false`)로 보인다. `navigator.clipboard?.readText`가 없으면 같은 문구.
- 커밋: feat(ui): explain when the clipboard cannot be read
- [x] RED (실패 안내 없음)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (cd5d10c)

### T6 파일 칸 안내와 카드 폭의 큰 분석 시작 버튼
- 담당: Codex
- AC: AC-6, AC-7
- 테스트: unit — frontend/src/components/submit-panel.test.tsx
  - `it("shows the file limits and a full-width start button", …)`: 파일 탭에서 "영상·오디오 파일 · 500MB 이하" 보임, "분석 시작"이 `BUTTON_PRIMARY_LG` 클래스(`w-full`·`h-12`)
  - 기존 "fills the selected tab…"의 `BUTTON_PRIMARY` 기대를 `BUTTON_PRIMARY_LG`로 고친다
- 수정 파일: frontend/src/components/submit-panel.tsx
- 메모: 파일 안내는 놓기 칸 안, "파일을 여기에 끌어다 놓으세요" 바로 아래 `<p>`. 놓기 칸의 `aria-label`은 그대로 둔다. import에서 쓰지 않게 된 `BUTTON_PRIMARY`는 지운다.
- 커밋: feat(ui): show the file limits and a full-width start button
- [x] RED (안내·큰 버튼 없음)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (e2958f4)

### T7 최근 작업이 열 머리·결과 보기·카드 안 안내 줄이 있는 표로 보인다
- 담당: Codex
- AC: AC-10
- 테스트: unit — frontend/src/components/job-list.test.tsx (`it("draws the jobs as a table with column heads and a result cue", …)`: 열 머리 4개 글자가 `aria-hidden="true"` 요소 안에 있고, 행마다 "결과 보기 →"가 `aria-hidden`으로 있고,
  "00:14:32 아티스트 - 곡명" 안내 `p`가 목록 `CARD` 요소 안에 있다) + 기존 "draws the list as a card…"의 부모 기대를 새 구조로 고침
- 수정 파일: frontend/src/components/job-list.tsx
- 메모: 계약 "최근 작업 목록"의 구조·격자 열(`md:grid-cols-[7rem_minmax(0,1fr)_6rem_11rem_7rem_6rem]`)을 머리 줄과 행에 똑같이 쓴다. 행의 `role="link"`·클릭·Enter 동작과 기존 클래스(포커스 외곽선 등)는 유지.
  썸네일 크기·시각 배지는 T8, 자동 갱신 표시는 T9에서 한다. "총 N건" 알약 모양(계약)도 이 태스크에서 바꾼다(글자는 그대로).
- 커밋: feat(ui): draw recent jobs as a table with a result cue
- [x] RED (열 머리·결과 보기 없음)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (30b3dba)

### T8 영상 길이를 아는 작업은 썸네일 위에 시각이 겹쳐 보인다
- 담당: Codex
- AC: AC-11
- 테스트: unit — frontend/src/components/job-list.test.tsx (`it("overlays the video length on the thumbnail", …)`: `durationSeconds: 3725` 행에 "01:02:05"가 `font-mono` 배지로 썸네일과 같은 부모(relative) 안에, `durationSeconds: null` 행에는 배지 없음; 썸네일 `img`가 width 112·height 63)
- 수정 파일: frontend/src/components/job-list.tsx
- 메모: `formatTimestamp(seconds, seconds >= 3600)`는 `@/lib/timecode`에 있다(새로 만들지 않는다). 3725초 → `"01:02:05"`(시간도 두 자리, Claude가 확인함).
  길이 칸의 `formatDuration`은 그대로 둔다.
- 커밋: feat(ui): overlay the video length on job thumbnails
- [x] RED (배지 없음; 첫 시도 STOPPED — 계약 배지 색이 075 버튼 가드와 충돌, 계약 수정 2a326cf 뒤 재인계)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (4f6db5f)

### T9 끝나지 않은 작업이 있을 때만 자동 갱신 표시가 보인다
- 담당: Codex
- AC: AC-12
- 테스트: unit — frontend/src/components/job-list.test.tsx (`it("shows the auto-refresh note only while it refreshes", …)`: 분석 중 작업이 있는 목록 → "5초마다 자동 갱신" 보임, 모두 `done`인 목록 → 없음)
- 수정 파일: frontend/src/components/job-list.tsx
- 메모: 표시 조건은 `load()`가 다음 요청을 예약하는 조건(`!jobs.every((job) => isFinished(job.status))`)과 같은 식을 한 번만 정의해 둘 다 쓴다. 점은 `aria-hidden`.
- 커밋: feat(ui): show the auto-refresh note while jobs are running
- [x] RED (갱신 표시 없음)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (ca843d4)

### T10 실제 서버에서 새 홈과 결과 보기 이동이 동작한다
- 담당: Codex
- AC: AC-14
- 테스트: e2e — frontend/e2e/home.spec.ts (새 파일, `test("shows the new home and opens a job from its row", …)`: 로그인한 저장 상태로 `/` → 새 `h1` 이름, `region "분석 모델"`의 `radio /Pro/` disabled → 파일 탭에서 `frontend/e2e/silent-wav.ts`로 만든 wav를 "파일 선택"에 올려 "분석 시작" →
  결과 화면으로 이동한 뒤 `/`로 돌아와 그 작업 행의 "결과 보기 →"가 보이고 행 클릭 시 URL이 `/jobs/<id>`)
  - 유형: 확인 테스트 — T2·T3·T7 뒤 처음부터 통과한다. 가드 확인: `h1` 기대 문구를 한 글자 바꿔 실패를 확인하고 되돌린다(보고서에 적기).
- 수정 파일: 없음 (테스트만)
- 메모: 업로드 흐름은 `frontend/e2e/submit.spec.ts`·`job-list.spec.ts`의 기존 패턴(파일 만들기, `setInputFiles`, 이동 대기)을 그대로 따른다. 서버는 `playwright.config.ts`의 webServer가 띄운다. 포트 3000·8000이 이미 쓰이고 있으면 기다리고, 남이 띄운 서버는 끄지 않는다.
  VERIFY에 `pnpm --dir frontend test:e2e`(전체)도 한 번 돌려 기존 스펙이 셀렉터 변경 없이 통과하는지 본다(AC-15).
- 커밋: test(e2e): check the new home and opening a job
- [x] RED (N/A — 확인 테스트, h1 한 글자 바꿔 가드 실패 확인)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (1dd3cf9)

### T11 분석 모델 카드의 각 선택지가 라디오 왼쪽, 제목·배지 줄 아래 설명으로 배치된다
- 담당: Codex
- AC: AC-8 (설계 대조 점검 보완 — 시안 `_4`와 화면 대조에서 라디오·제목·배지가 간격 없이 한 줄로 붙음)
- 테스트: unit — frontend/src/components/analysis-model-card.test.tsx (`it("lays out each option with the radio beside a stacked title and description", …)`: 두 `label`이 `flex`·`items-start`·`gap-3`, 두 라디오가 `mt-1`·`size-4`·`shrink-0`,
  각 label의 라디오 다음 형제가 `flex-col` span이고 그 안 첫 줄 span(`flex`·`items-center`·`gap-2`)에 제목과 배지가 함께 있다; label 안 `p·ul·li` 없음 기대는 유지)
- 수정 파일: frontend/src/components/analysis-model-card.tsx
- 메모: contract.md "분석 모델 카드" 구조 그림(2026-12-04 보완본)을 그대로. 문구·라디오 상태·기존 테스트 기대(checked/disabled/문구/포커스 클래스)는 바꾸지 않는다.
- 커밋: fix(ui): stack the model card options beside their radios
- [x] RED (배치 클래스 없음)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (b3c69a1)
