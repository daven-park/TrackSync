# 097 태스크 — 보기 창과 탐색

규칙: 태스크 하나 = 한 문장 동작 하나 = 테스트 함수 1~2개 = 소스 파일 1~2개 = 커밋 하나 (CONTRIBUTING.md 5.1).

공통
- **구현은 Codex**(codex-relay). 커밋 트레일러 `Task: 097-T<n>` + `Co-Authored-By: Codex <noreply@openai.com>`.
- VERIFY: `pnpm --dir frontend lint && pnpm --dir frontend typecheck && pnpm --dir frontend test` (Node 22, 커버리지 구문·분기·함수·라인 100%).
  Windows에서는 `--pool forks --maxWorkers 2`(threads는 기존 TZ 테스트가 깨진다).
- 값·이름·문구는 [contract.md](contract.md)에서 **그대로 복사**. 부동소수 `toBeCloseTo(x, 3)`(백분율 문자열은 `parseFloat` 뒤). `any`·`@ts-ignore` 금지. 새 의존성 없음.
- 포인터 테스트는 `getBoundingClientRect`를 `{ left: 0, width: W }`로, `setPointerCapture`·`releasePointerCapture`·`hasPointerCapture`를 흉내 낸다. `ResizeObserver`는 테스트마다 흉내/삭제.
- `segments.ts`(D)·`result-area.tsx`·`video-player.tsx`(B)는 고치지 않는다. 백엔드 없음.

## 기존 테스트 변경

| 태스크 | 파일 · 테스트 | 변경 |
|---|---|---|
| T13 | `frontend/src/components/segment-timeline.test.tsx` `zooms and pans the visible window`(`:112`) | 082 배율 경로(음량 `null`) 회귀로 바꾼다. 허용 변경은 아래 넷뿐: ① `:113` `const loudness = …` 삭제(null로 바꾸면 안 쓰는 fixture — lint 실패) ② `:114` `loudness={loudness}` → `loudness={null}` ③ `:134`(4× 보기 `{0, 300}`의 "음량 파형" rect 높이 20) → `screen.queryByRole("img", { name: /음량 파형/ })` 없음 + `screen.getByTestId("segment-bar").querySelectorAll("span")` 1개, `bg-secondary`, `toHaveStyle({ left: "0%", width: "100%" })` (완곡 가창 `[0, 600)`이 보기 끝 300에서 잘림) ④ `:139`·`:140`(슬라이더 900 뒤 rect 높이 80·`fill-secondary/45`) → 같은 span 목록이 2개(대화 `[600, 900)`는 끝이 보기 시작 900과 같아 빠짐): [0] `bg-secondary/45`·left `"0%"`·width ≈ 100/3, [1] `bg-surface-container-highest`·left ≈ 100/3·width ≈ 200/3 (`parseFloat` 뒤 `toBeCloseTo(x, 3)`). `currentTime={null}`이라 span에 커서 없음. 나머지 줄(1×·4×·8× 글자와 클래스, 축소 disabled·확대 disabled, 버튼 클래스·아이콘, 눈금 05:00·15:00·20:00·00:00, 슬라이더 클래스·min 0·max 900·step 15·값 900·축소 뒤 600, 1×에서 슬라이더 없음)은 한 글자도 바꾸지 않는다. 빠진 음량 진폭·색 기대는 다음 행 테스트가 새 경로에서 맡는다 |
| T13 | `frontend/src/components/segment-timeline.test.tsx` `draws a loudness waveform coloured by segment`(`:286`) | 본문 `:287-315`(082 단일 "음량 파형" 기대·`[0, 100]` 재렌더 포함)를 새 경로 기대로 다시 쓴다(테스트 이름 그대로). 음량 있는 경로의 진폭·색 회귀는 이 테스트가 맡는다(위 행에서 빠진 높이 20/80·`fill-secondary/45`를 보기 이동 앞뒤로 옮긴 것). 입력: `segments={SEGMENTS}`(네 구간), `durationSeconds` 1200, `loudness = Array.from({ length: 1200 }, (_, i) => i < 600 ? 20 : 80)`, `currentTime` 300, `onSeek` 없음, `ResizeObserver` 흉내 없음(폭 `null` → 개요 240·상세 `min(600, span)`). 기대: ① `segment-bar`·"음량 파형" 없음 ② "전체 음량 파형" viewBox `0 0 240 100`, rect 240개, 높이 i < 120이면 20 아니면 80, 색은 `labelAt((i + 0.5) × 5)` — i < 120 `fill-secondary`, 120~179 `fill-outline`, 180~199 `fill-secondary/45`, 200~239 `fill-surface-container-highest` ③ "상세 음량 파형"(기본 폭 600, 보기 `{0, 600}`) viewBox `0 0 600 100`, rect 600개 모두 높이 20·y 40·`fill-secondary` ④ 커서 둘: `overview-cursor` left 25%, `segment-cursor` left 50% ⑤ `currentTime` 700으로 rerender → 따라가기(700 > 540)로 보기 `{600, 1200}`(`clamp(640, 0, 600)`): 상세 rect 600개 모두 높이 80·y 10, [0] `fill-outline`, [299] `fill-outline`, [300] `fill-secondary/45`, [400] `fill-surface-container-highest`; 개요 rect 높이·색 그대로; `overview-cursor` left ≈ 700/12, `segment-cursor` left ≈ 100/6. 높이·y·left는 `parseFloat` 뒤 `toBeCloseTo(x, 3)`(rms 집계 부동소수). `:287`의 1205개 fixture와 `[0, 100]` 재렌더는 삭제한다(최소 높이 2·rect 좌표·dim은 T6 `loudness-bars` 테스트가 맡음) |
| T13 | `frontend/e2e/segment-waveform.spec.ts` `explores the loudness waveform, zoom and track markers`(`:84-90`) | "음량 파형" → "전체 음량 파형"·"상세 음량 파형", rect 240개 → `overviewBarCount(실제 폭)`, `2×`/`1×` → "5분"/"10분". `:88` 눈금 기대는 `getByTestId("segment-bar")` → `getByTestId("waveform-detail")`(새 경로에 `segment-bar` 없음), 확대 뒤 마지막 눈금 "10:00" → "07:30"(end 1200·기본 600 → 300, 중심 300 유지라 보기 `{150, 300}`). 마커 `seekTo(300)` 기대 그대로 |
| T16 | `frontend/e2e/segment-timeline.spec.ts` `seeks the player from the segment timeline and shows the measured shares`(`:15`) | `/timeline` 가로채기 `route.fulfill` json의 `...body` 뒤에 `loudness: null` 한 줄을 더해(실제 응답의 음량 `[0, 0, 0]`을 덮음) 082 칸 막대 경로를 명시적으로 고른다. `:80` 비율 기대 뒤·`:82` 클릭 앞에 기대 둘을 더한다: `timeline.getByTestId("segment-bar")` visible, `timeline.getByRole("img", { name: /음량 파형/ })` `toHaveCount(0)`. 나머지 줄(흉내·`pauseVideo()`·`durationSeconds` 1200·네 구간·범례 네 줄·`segment-bar` 클릭·`seekTo` 570~630)은 한 글자도 바꾸지 않는다 |

## 수용 기준 → 태스크

| AC | 태스크 | AC | 태스크 |
|---|---|---|---|
| AC-1 | T1 | AC-9 | T9 |
| AC-2 | T2 | AC-10 | T10 |
| AC-3 | T3 | AC-11 | T11 |
| AC-4 | T4 | AC-12 | T12 |
| AC-5 | T5 | AC-13 | T13 |
| AC-6 | T6 | AC-14 | T13, T16 |
| AC-7 | T7 | AC-15 | T14 |
| AC-8 | T8 | AC-16 | T15 |

## 묶음 A — 보기 창 계산 (순수 함수, 플레이어 무관, 관문 없음)

### T1 실제 폭에서 개요·상세 막대 수를 정한다
- 담당: Codex · AC: AC-1
- 테스트: unit — `frontend/src/lib/waveform.test.ts` `it("sizes overview and detail bars from the rendered width")`
- 수정 파일: `frontend/src/lib/waveform.ts`
- 메모: contract 1절 상수 전부(`DISPLAY_METHOD`·`BAR_PITCH_PX`·`OVERVIEW_BARS`·`DETAIL_MAX_BARS`·`DETAIL_MIN_BAR_PX`·`DETAIL_SPANS`·`DEFAULT_DETAIL_SPAN`·`FOLLOW_LEAD`·`FOLLOW_EDGE`·`KEY_STEP`·`KEY_STEP_LARGE`)와 `View` 타입, `overviewBarCount`·`detailBarCount`. 쓰지 않는 상수도 이 태스크에서 넣는다(커버리지 대상 아님). 091 함수는 건드리지 않는다.
- 커밋: `feat(frontend): size waveform bars from the rendered width`
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT — `a5efa46`
- 검토(Claude, 2026-12-23): 범위 `c92550a..a5efa46` 두 파일(`waveform.ts`·`waveform.test.ts`), 트레일러 `Task: 097-T1`·`Co-Authored-By: Codex`, `agent_scope.py --range` 통과.
  contract 1절 상수 11개·`View`·두 함수가 계약 식과 같다. 091 export 4개는 삭제·변경 줄 없음(추가만). 테스트 이름 그대로, AC-1 값 전부 + 음수·1920·폭 0 경계.
  RED `overviewBarCount is not a function` → GREEN(Codex 보고). VERIFY(Codex): lint·typecheck·vitest 80파일 406건, 커버리지 구문·분기·함수·라인 100%.
  재실행(검토): `vitest run src/lib/waveform.test.ts --pool forks --maxWorkers 1` Node 22.24.0·pnpm 10.30.1 — 5 passed. T2 진행 가능.

### T2 보기 폭 목록·이름과 폭 바꿀 때 중심 유지
- 담당: Codex · AC: AC-2
- 테스트: unit — `frontend/src/lib/waveform.test.ts` `it("lists the detail spans and keeps the centre when zooming")`
- 수정 파일: `frontend/src/lib/waveform.ts`
- 메모: `detailSpans`·`defaultSpan`·`spanLabel`·`recenterView`. 영상보다 긴 폭을 만들지 않는다(`detailSpans(45)` = `[45]`).
- 커밋: `feat(frontend): detail spans for the waveform view`
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT — `b2e1f4b`
- 검토(Claude, 2026-12-23): 범위 `4befa77..b2e1f4b` 두 파일(`waveform.ts`·`waveform.test.ts`), 트레일러 `Task: 097-T2`·`Co-Authored-By: Codex`, `agent_scope.py --range` 통과.
  네 함수가 contract 1절 식과 같다(`detailSpans` = `[...DETAIL_SPANS.filter(s < end), end]`, `recenterView` = 중심 유지 후 `0~end − span`으로 자름). T1 상수·함수는 변경 없음(추가만).
  테스트 이름 그대로, AC-2 값 전부 + `detailSpans(600)` 경계·뒤 끝 자름(`{3540,60}` → 600폭 → start 3000). 짧은 영상(45 → `[45]`·기본 45)·라벨 "1분"/"30분"/"전체"·앞 끝 0 자름 확인.
  재실행(검토): `vitest run src/lib/waveform.test.ts --pool forks --maxWorkers 1` Node 22.24.0·pnpm 10.30.1 — 6 passed.
  ~~전체 VERIFY 증거 미확인~~ → 해소(후속 기록): 총괄이 C 워크트리 `.agent-reports/097-T2.md`·`097-T2-vitest.log`를 직접 확인해 전달한 **Codex 증거**
  (위 검토자 재실행 6건과 별개): RED 1 failed·5 skipped — `waveform.test.ts:124` `TypeError: detailSpans is not a function`; GREEN 1 passed·5 skipped.
  VERIFY Node v22.24.0·`corepack pnpm@10.30.1 --dir frontend` lint·typecheck 통과, `test --pool forks --maxWorkers 1` 80파일 407 passed(329.08s),
  커버리지 Statements 1367/1367·Branches 1205/1205·Functions 401/401·Lines 1194/1194 모두 100%. 이 기록 때 재실행 없음. VERIFY 칸 반영.
  T3 진행 가능(T3는 같은 파일에 `followViewStart`만 추가, T2 함수에 의존 없음).

### T3 재생 위치를 따라 상세 범위를 넘긴다
- 담당: Codex · AC: AC-3
- 테스트: unit — `frontend/src/lib/waveform.test.ts` `it("pages the detail view to follow the playhead")`
- 수정 파일: `frontend/src/lib/waveform.ts`
- 메모: `followViewStart`. 경계 포함(`start ≤ t ≤ start + 0.9 × span`이면 그대로).
- 커밋: `feat(frontend): follow the playhead in the detail view`
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT — `ae22f2b`
- 검토(Claude, 2026-12-23): 범위 `90acc7b..ae22f2b` 두 파일(`waveform.ts` +8·`waveform.test.ts` +15), 트레일러 `Task: 097-T3`·`Co-Authored-By: Codex`, `agent_scope.py --range` 통과.
  `followViewStart`가 contract 1절 식과 같다 — `time === null`이거나 `start ≤ time ≤ start + FOLLOW_EDGE × span`이면 `start`, 아니면 `clamp(time − FOLLOW_LEAD × span, 0, end − span)`. 기존 상수 `FOLLOW_LEAD`(0.1)·`FOLLOW_EDGE`(0.9) 사용, 기존 함수 변경 없음(추가만).
  테스트 이름 그대로, AC-3 값 6개 전부 + 경계: 앞 경계 포함(940·940 → 940), 90% 경계 포함(940·1480 → 940), 직후 넘김(940·1480.1 → 1420.1), 아래 0 자름(940·10 → 0), 위 `end − span` 자름(3000·3590 → 3000).
  재실행(검토): `corepack pnpm@10.30.1 --dir frontend exec vitest run src/lib/waveform.test.ts --pool forks --maxWorkers 1` Node 22.24.0 — 7 passed.
  Codex 증거(`.agent-reports/097-T3.md`·`097-T3-vitest.log`, 검토자 재실행 아님): RED 1 failed·6 skipped — `waveform.test.ts:146` `TypeError: followViewStart is not a function`; GREEN 1 passed·6 skipped.
  VERIFY Node v22.24.0·`corepack pnpm@10.30.1 --dir frontend` lint·typecheck 통과(보고), `test --pool forks --maxWorkers 1` 80파일 408 passed(323.60s),
  커버리지 Statements 1371/1371·Branches 1210/1210·Functions 402/402·Lines 1198/1198 모두 100%(로그 확인).
  T4 진행 가능(같은 파일에 포인터 변환·끌기 함수 추가, T3 함수에 의존 없음).

### T4 포인터 위치를 시각으로 바꾸고 보기 창을 끈 만큼 옮긴다
- 담당: Codex · AC: AC-4
- 테스트: unit — `frontend/src/lib/waveform.test.ts` `it("maps pointer x to time and pans the window")`
- 수정 파일: `frontend/src/lib/waveform.ts`
- 메모: `timeAtX`(x를 0~폭으로 먼저 자름, 폭 ≤ 0이면 `view.start`)·`panViewStart`(폭 ≤ 0이면 `start`).
- 커밋: `feat(frontend): map waveform pointer positions to time`
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT — `e36b48b`
- 검토(Claude, 2026-12-23): 범위 `137455b..e36b48b` 두 파일(`waveform.ts` +17·`waveform.test.ts` +20), 트레일러 `Task: 097-T4`·`Co-Authored-By: Codex`, `agent_scope.py --range` 통과.
  `timeAtX`가 contract 1절 식과 같다 — 폭 ≤ 0이면 `view.start`, 아니면 x를 `0~폭`으로 먼저 자르고 `clamp(view.start + (x / 폭) × view.span, 0, end)`.
  `panViewStart`도 같다 — 폭 ≤ 0이면 `start`, 아니면 `clamp(start + dx × end / 폭, 0, end − span)`. 시간 기준은 개요 전체 길이 `end`(개요 폭 = 방송 전체)로 맞다. 기존 함수 변경 없음(추가만).
  테스트 이름 그대로, AC-4 값 전부 + 경계: 폭 0·음수 둘 다(`timeAtX` → 1200, `panViewStart` → 1200), 화면 폭 ≠ 시간 폭(폭 300 → x 100 → 1400), 영상 끝 자름(end 1500 → 1500), 위 `end − span` 자름(2900·100 → 3000).
  재실행(검토): `corepack pnpm@10.30.1 --dir frontend exec vitest run src/lib/waveform.test.ts --pool forks --maxWorkers 1` Node 22.24.0 — 8 passed.
  Codex 증거(`.agent-reports/097-T4.md`, 검토자 재실행 아님): RED `TypeError: timeAtX is not a function`; GREEN 1 passed·7 skipped.
  VERIFY Node v22.24.0·`corepack pnpm@10.30.1 --dir frontend` lint·typecheck 통과(보고), `test --pool forks --maxWorkers 1` 80파일 409 passed,
  커버리지 Statements 1378/1378·Branches 1214/1214·Functions 404/404·Lines 1203/1203 모두 100%(보고).
  T5 진행 가능(같은 파일에 `keyPreview`만 추가, T4 함수에 의존 없음).

### T5 키로 미리보기 시각을 옮긴다
- 담당: Codex · AC: AC-5
- 테스트: unit — `frontend/src/lib/waveform.test.ts` `it("steps the preview with arrow, home and end keys")`
- 수정 파일: `frontend/src/lib/waveform.ts`
- 메모: `keyPreview`. 다른 키는 `null`(호출 쪽이 `preventDefault` 하지 않게).
- 커밋: `feat(frontend): keyboard steps for waveform seeking`
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT — `9968e51`
- 검토(Claude, 2026-12-23): 범위 `c442c24..9968e51` 커밋 하나·두 파일(`waveform.ts` +15·`waveform.test.ts` +13), 트레일러 `Task: 097-T5`·`Co-Authored-By: Codex`, `agent_scope.py --range` 통과(exit 0).
  `keyPreview`가 contract 1절 식과 같다 — Home → 0, End → `end`, ArrowRight/ArrowLeft → `clamp(base ± (shift ? KEY_STEP_LARGE : KEY_STEP), 0, end)`, 그 밖 `null`. T1 상수 `KEY_STEP`(5)·`KEY_STEP_LARGE`(60) 사용, 새 상수·기존 함수 변경 없음(추가만).
  처리 안 하는 키는 모두 같은 분기에서 `null`(PageUp 검증; PageDown·ArrowUp/Down·Enter·Escape도 같은 경로) → 호출 쪽이 `preventDefault` 하지 않는다. Enter·Escape는 T11 컴포넌트 몫이라 여기서 `null`이 맞다.
  테스트 이름 그대로, AC-5 값 6개 전부 + 좌우 작은/큰 걸음(995·940)·양 끝 자름(Shift+← 30 → 0, → 3599 → 3600).
  재실행(검토): `corepack pnpm@10.30.1 --dir frontend exec vitest run src/lib/waveform.test.ts --pool forks --maxWorkers 1` Node 22.24.0 — 9 passed.
  Codex 증거(`.agent-reports/097-T5.md`·`097-T5-verify.log`, gitignore 대상 확인, 검토자 재실행 아님): RED `TypeError: keyPreview is not a function`, GREEN 1 passed·8 skipped(보고).
  VERIFY Node v22.24.0·`corepack pnpm@10.30.1 --dir frontend` lint·typecheck 통과(보고 — 로그에는 test 출력만), `test --pool forks --maxWorkers 1` 80파일 410 passed(304.92s),
  커버리지 Statements 1387/1387·Branches 1226/1226·Functions 405/405·Lines 1209/1209 모두 100%(로그 확인).
  묶음 A 완료. T6 진행 가능(새 파일 `loudness-bars.tsx`, `@/lib/segments` import만 — 묶음 A 함수에 의존 없음, 관문 없음).

## 묶음 B — 표현 (플레이어 무관, 관문 없음)

### T6 막대 값·라벨·재생 위치로 SVG 막대를 그린다
- 담당: Codex · AC: AC-6
- 테스트: unit — `frontend/src/components/loudness-bars.test.tsx` `it("draws bars, skips missing ones and dims the unplayed part")`
- 수정 파일: `frontend/src/components/loudness-bars.tsx` (새 파일)
- 메모: contract 2절. `SEGMENT_FILL`·`UNCLASSIFIED_FILL`·`Segment`는 `@/lib/segments`에서 import만.
- 커밋: `feat(frontend): render loudness bars`
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT — `1027dff`
- 검토(Claude, 2026-12-23): 범위 `dbd7653..1027dff` 커밋 하나·새 파일 두 개(`loudness-bars.tsx` +40·`loudness-bars.test.tsx` +35), 트레일러 `Task: 097-T6`·`Co-Authored-By: Codex`, `agent_scope.py --range` 통과(exit 0).
  contract 2절과 같다 — Props 6개 그대로, `svg role="img"`·`aria-label={name}`·`viewBox="0 0 {N} 100"`·`preserveAspectRatio="none"`·`absolute inset-0 h-full w-full`.
  `values[i] === null`이면 rect 없음(빈칸), rect `x = i + 0.15`·`width 0.7`·`h = max(2, v)`·`y = (100 − h) / 2`로 세로 가운데 정렬 — 082 `segment-timeline.tsx:81-86` 규칙과 같다.
  색은 `labels[i] === null ? UNCLASSIFIED_FILL : SEGMENT_FILL[label]`(`@/lib/segments` import만, 새 상수 없음), dim = `playedUntil !== null && from + ((i+1)/N)(to − from) > playedUntil` → `" opacity-50"` 덧붙임. `transition`·`animate` 클래스 없음.
  테스트 이름 그대로, AC-6 값 전부(rect 2개·가운데 없음·singing/talk 클래스·1.5에서 셋째만 dim·`null`이면 dim 없음·높이 60/30) + 최소 높이 2(y 49)·미분류 색·경계가 끝점과 같으면 dim 안 함(from 10·to 14·played 12).
  재실행(검토): `corepack pnpm@10.30.1 --dir frontend exec vitest run src/components/loudness-bars.test.tsx --pool forks --maxWorkers 1` Node 22.24.0 — 1 passed.
  Codex 증거(`.agent-reports/097-T6.md`, gitignore 대상 확인, 검토자 재실행 아님): RED `Failed to resolve import "./loudness-bars"`, GREEN 1 passed.
  VERIFY Node v22.24.0·`corepack pnpm@10.30.1 --dir frontend` lint·typecheck 통과, `test --pool forks --maxWorkers 1` 81파일 411 passed,
  커버리지 Statements 1395/1395·Branches 1234/1234·Functions 407/407·Lines 1216/1216 모두 100%(보고).
  T7 진행 가능(새 파일 `use-element-width.ts`, T6에 의존 없음, 관문 없음).

### T7 요소의 실제 폭을 알린다
- 담당: Codex · AC: AC-7
- 테스트: unit — `frontend/src/lib/use-element-width.test.tsx` `it("reports the observed width or null")`
- 수정 파일: `frontend/src/lib/use-element-width.ts` (새 파일)
- 커밋: `feat(frontend): observe element width`
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT — `a9f61bc`
- 검토(Claude, 2026-12-23): 범위 `df606fa..a9f61bc` 커밋 하나·새 파일 두 개(`use-element-width.ts` +24·`use-element-width.test.tsx` +50), 트레일러 `Task: 097-T7`·`Co-Authored-By: Codex`, `agent_scope.py --range` 통과(exit 0).
  contract 3절과 같다 — 시그니처 `useElementWidth<T extends HTMLElement>(): [ref: RefObject<T | null>, width: number | null]`, `typeof ResizeObserver === "undefined"`면 observe 없이 `null` 유지,
  마운트 때 `observe(ref.current)`, 콜백마다 `Math.round(entry.contentRect.width)`를 상태로, 언마운트 cleanup `disconnect()`. 빈 의존성 배열(마운트 1회). ref가 붙지 않은 경우도 observe 없이 `null`(계약보다 안전한 쪽, 추가 분기).
  테스트 이름 그대로, AC-7 값 전부(374.6 → 375, 1440 → 1440, 언마운트 `disconnect` 1번, `ResizeObserver` 없음 → `null`) + 요소 없음 경계(observe 0번·`null`). `vi.stubGlobal` + `afterEach(vi.unstubAllGlobals)`로 테스트마다 흉내/삭제 — 공통 규칙과 같다.
  재실행(검토): `corepack pnpm@10.30.1 --dir frontend exec vitest run src/lib/use-element-width.test.tsx --pool forks --maxWorkers 1` Node 22.24.0 — 1 passed.
  Codex 증거(`.agent-reports/097-T7.md`, gitignore 대상 확인, 검토자 재실행 아님): RED `Failed to resolve import "./use-element-width"`, GREEN 1 passed.
  VERIFY Node v22.24.0·`corepack pnpm@10.30.1 --dir frontend` lint·typecheck 통과, `test --pool forks --maxWorkers 1` 82파일 412 passed, 커버리지 구문·분기·함수·라인 100%(보고).
  묶음 B 완료. T8은 G1(아래) 통과로 진행 가능 — T4·T6·T7 선행 충족.

## 관문 G1 — 플레이어 공유 확인 (T8 전에, 총괄)
- [x] B 090이 `segment-timeline.tsx`·`SegmentTimeline` props를 바꾸지 않았다 (`git diff main...feature/result-ux-improvement -- frontend/src/components/segment-timeline.tsx` 비어 있음)
- [x] `currentTime`(초·`null`)·`onSeek(seconds)` 의미가 090 contract 1.4와 같다. 확인한 커밋: B `01857a0` + T11 작업 중 diff(미커밋)
- 기록(2026-12-23): 총괄이 B `01857a0`와 현재 T11 작업 diff로 확인한 결과를 검토자가 다시 확인했다.
  `main...feature/result-ux-improvement`·`9d066fb..01857a0`(merge-base = `9d066fb`) 모두 `segment-timeline.tsx` diff 비어 있음, B 워크트리 `git diff HEAD -- segment-timeline.tsx`(미커밋 변경)도 비어 있음.
  호출 쪽 `result-area.tsx`(B 작업 diff): `currentTime={currentTime}` → `currentTime={playback.time}`로만 바뀜. `Playback.time: number | null`(`lib/player.ts:5`, `INITIAL_PLAYBACK.time = null`) — 초·`null` 의미 같음.
  `onSeek={seek}` 그대로, `seek(time: number)`는 `{ kind: "seek", seconds: time }` 명령 — 초 하나로 한 번. 플레이어 없을 때 `currentTime={null}`·`onSeek` 없음도 그대로. B 작업이 커밋·머지되면 T13 전에 같은 diff를 한 번 더 본다.
- 재확인(T13 전, 2026-12-23): B HEAD `2b5ae14` — `git diff 9d066fb..2b5ae14`(merge-base `9d066fb`)에서 `segment-timeline.tsx`·`segment-timeline.test.tsx` 변경 없음, B 워크트리 미커밋 변경(`result-area*`·`track-list*`)에도 두 파일 없음. main(`5574843`)도 merge-base 뒤 두 파일·`segments.ts` 변경 없음.
  호출 쪽 `result-area.tsx`(B 커밋본, 미커밋 diff는 `SegmentTimeline` 줄을 건드리지 않음): `currentTime={playback.time}`(`Playback.time: number | null`, 초), `onSeek={(s) => send({ kind: "seek", seconds: s })}` — 호출 한 번 = seek 명령 한 번(`nonce` 증가), 플레이어 없을 때 `currentTime={null}`·`onSeek` 없음 그대로. 의미 같음.
  달라진 점(차단 아님): `send`가 seek 때 `playback.time`을 곧바로 `seconds`로 둔다 — C의 `currentTime`이 다음 폴링 전에 이동 지점으로 바뀌므로, T13 따라가기는 이동 직후 렌더에서 `followViewStart`가 돈다(계약 6절 "렌더 중 상태 조정"과 맞음). `onSeek`가 렌더마다 새 함수라 C는 그 동일성에 기대지 않는다.
  T13 충돌: B `7b408f7`이 `frontend/e2e/segment-waveform.spec.ts`에 `pauseVideo()` 흉내 한 줄(`:41`)을 더했다 — T13이 고칠 `:84-90`과 다른 덩어리라 통합 때 자동 병합이 예상되고, T14는 통합 뒤 이 흉내를 그대로 쓴다. 이 브랜치의 T13 기대 갱신은 C 쪽 줄번호 기준.

## 묶음 C — 개요·상세 상호작용 (G1 뒤)

### T8 개요가 전체 방송·보기 창·커서·트랙 마커를 그린다
- 담당: Codex · AC: AC-8
- 테스트: unit — `frontend/src/components/waveform-overview.test.tsx` `it("draws the whole broadcast with the detail window, cursor and markers")`
- 수정 파일: `frontend/src/components/waveform-overview.tsx` (새 파일)
- 메모: contract 4절 트리. 포인터 동작은 T9(이 태스크는 핸들러 없음). 마커는 082 `segment-timeline.tsx:109-119` 그대로.
- 커밋: `feat(frontend): add the overview waveform`
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT — `21d918d`
- 검토(Claude, 2026-12-23): 범위 `8ad2c00..21d918d` 커밋 하나·새 파일 두 개(`waveform-overview.tsx` +71·`waveform-overview.test.tsx` +68), 트레일러 `Task: 097-T8`·`Co-Authored-By: Codex`, `agent_scope.py --range` 통과(exit 0).
  contract 4절 트리와 같다 — props 8개 그대로, 폭은 `useElementWidth`, 막대 수 `overviewBarCount(width)`, 루트 `relative h-12 w-full touch-pan-y select-none` + onSeek 있을 때만 `cursor-pointer`,
  안쪽 `absolute inset-0 overflow-hidden rounded-lg bg-surface-container`, `LoudnessBars name="전체 음량 파형" from=0 to=end`·`aggregateBars(loudness, 0, end, bars, DISPLAY_METHOD)`·labels = `labelAt(segments, ((i+0.5)/bars)·end)`·`playedUntil=currentTime`.
  보기 창 `overview-window` aria-hidden·클래스 그대로·left/width = `view.start/end`·`view.span/end` 백분율. 커서는 `currentTime !== null`일 때만, left = `clamp(currentTime, 0, end)/end`. 둘 다 `transition`·`animate` 없음.
  마커는 082 `segment-timeline.tsx:109-119` button과 클래스·aria-label·stopPropagation·disabled 같고, 거르는 범위만 보기 범위 → `[0, end]`(개요는 전체 방송이므로 맞다).
  포인터 핸들러 없음(T9 몫), `onViewChange`는 props로 받기만 한다.
  테스트 이름 그대로, AC-8 값 전부(막대 90·창 33.333%/16.667%·커서 50%·마커 "첫 곡 00:15:00"·1800개면 rect 45개·마지막 x 44.15·`touch-pan-y`·transition/animate 없음) + 경계: 1800초 막대(44)는 dim 아님·45부터 dim, 3601 → 커서 100%, `null` → 커서 없음·`cursor-pointer` 없음·마커 disabled, 제목 없음·end 밖 마커 제외, 마커 클릭 `onSeek(900)` 한 번.
  비차단 메모: 커서 하한(음수 → 0%)과 시작 음수 마커는 테스트가 없다(분기 커버리지는 100% 보고). T9 테스트에서 보태도 된다.
  재실행(검토): `corepack pnpm@10.30.1 --dir frontend exec vitest run src/components/waveform-overview.test.tsx --pool forks --maxWorkers 1` Node 22.24.0 — 1 passed.
  Codex 증거(`.agent-reports/097-T8.md`, gitignore 대상 확인, 검토자 재실행 아님): RED `Failed to resolve import "./waveform-overview"`, GREEN 1 passed.
  VERIFY Node v22.24.0·lint·typecheck 통과, `test --pool forks --maxWorkers 1` 83파일 413 passed, 커버리지 구문·분기·함수·라인 100%(보고).
  T9 진행 가능(같은 파일에 contract 4절 포인터 규칙 추가, 관문 없음).

### T9 개요를 누르면 한 번 이동하고 보기 창을 끌면 범위만 옮긴다
- 담당: Codex · AC: AC-9
- 테스트: unit — `frontend/src/components/waveform-overview.test.tsx` `it("seeks once on a press and only pans on a window drag")`, `it("ignores a cancelled pointer")`
- 수정 파일: `frontend/src/components/waveform-overview.tsx`
- 메모: contract 4절 포인터 규칙(4px 문턱).
- 커밋: `feat(frontend): seek and pan from the overview waveform`
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT — `41a3f8b`
- 검토(Claude, 2026-12-23): 범위 `dbb01d2..41a3f8b` 커밋 하나·두 파일(`waveform-overview.tsx` +52/−2·`waveform-overview.test.tsx` +81), 트레일러 `Task: 097-T9`·`Co-Authored-By: Codex`, `agent_scope.py --range` 통과(exit 0).
  contract 4절 포인터 규칙과 같다 — down에서 `setPointerCapture`, x = `clientX − rect.left`, 폭 = `rect.width`. 시작 대상이 `overview-window`면 창 끌기: move마다 `onViewChange(panViewStart(down 때 view.start, dx, 폭, end, view.span), false)`, up에서 `onSeek` 0번, `onSeek` 없어도 동작.
  그 밖은 누르기: up에서 down 대비 |x| ≤ 4이고 도중 move가 4px를 넘은 적 없을 때만 `timeAtX(x, 폭, {0, end}, end)`로 `onSeek` 한 번 + `onViewChange(clamp(t − span/2, 0, end − span), true)`. `onSeek` 없으면 둘 다 0번(계약 "onSeek이 있으면").
  4px 문턱: 3·4px → 누르기(≤ 포함), 5px move 뒤 제자리 up·move 없이 5px 떨어진 up → 0번. 도중 이력 유지는 계약 "누른 뒤 움직임"의 보수적 해석으로 맞다.
  취소: `pointercancel`·`lostpointercapture`는 같은 `finish`로 가서 `type !== "pointerup"`이면 제스처만 지운다. up 경로는 제스처를 먼저 비운 뒤 캡처를 풀어 뒤따르는 `lostpointercapture`가 두 번째 처리를 하지 않는다. 활성 포인터가 있으면 다른 `pointerId`의 down·up은 무시(멀티터치).
  트랙 마커는 `onPointerDown` stopPropagation을 더해 루트 제스처가 시작되지 않는다 — 마커 누르기는 click의 `onSeek(900)` 한 번뿐(T8 테스트에 down/up 추가로 확인). 마커 클래스·aria-label·disabled 불변.
  테스트 이름 그대로, AC-9 값 전부(`onSeek(1800)` 한 번·`onViewChange(1500, true)`·캡처 해제, 창 x=30→66 `onViewChange(360, false)`·`onSeek` 0번, 3px 누르기, `onSeek` 없을 때 누르기 0번·창 끌기 1번, cancel·lostpointercapture 0번) + 4·5px 경계, 두 번째 포인터 무시.
  비차단 메모: ① 커서 `span`(`w-0.5`)이 보기 창 위에 있어 창 안 커서 2px를 누르면 창 끌기가 아니라 누르기가 된다 — 계약에 `pointer-events-none`이 없으므로 결함 아님, T15 화면 점검 때 보고 필요하면 계약에 넣는다. ② T8 메모(커서 하한·음수 시작 마커 테스트)는 아직 없다(분기 100% 보고).
  재실행(검토): `corepack pnpm@10.30.1 --dir frontend exec vitest run src/components/waveform-overview.test.tsx --pool forks --maxWorkers 1` Node 22.24.0 — 3 passed.
  Codex 증거(`.agent-reports/097-T9.md`, gitignore 대상 확인, 검토자 재실행 아님): RED 2 failed(`onSeek(1800)` 0회·포인터 캡처 실패), GREEN 2 passed.
  VERIFY Node v22.24.0·lint·typecheck 통과, `test --pool forks --maxWorkers 1` 83파일 415 passed, 커버리지 구문 1453/1453·분기 1269/1269·함수 421/421·라인 1263/1263 100%(보고).
  T10 진행 가능(새 파일 `waveform-detail.tsx`, contract 5절 트리·드래그, 관문 없음).

### T10 상세를 끄는 동안 미리보기만 움직이고 놓을 때 한 번 이동한다
- 담당: Codex · AC: AC-10
- 테스트: unit — `frontend/src/components/waveform-detail.test.tsx` `it("previews while dragging and seeks once on release")`, `it("drops the preview on pointer cancel")`
- 수정 파일: `frontend/src/components/waveform-detail.tsx` (새 파일)
- 메모: contract 5절 트리·드래그. 키보드는 T11, 말풍선은 T12. slider 속성은 이 태스크에서 넣는다(T11은 키 처리).
- 커밋: `feat(frontend): scrub the detail waveform before seeking`
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT — `8412db6`
- 검토(Claude, 2026-12-23): 범위 `5e3502c..8412db6` 커밋 하나·두 새 파일(`waveform-detail.tsx` +118·`waveform-detail.test.tsx` +88), 트레일러 `Task: 097-T10`·`Co-Authored-By: Codex`, `agent_scope.py --range` 통과(exit 0).
  contract 5절 트리와 같다 — 루트 `relative h-24 w-full touch-pan-y select-none`(+ onSeek 있을 때 `FOCUS`·`cursor-ew-resize`), 배경 div 안 `LoudnessBars name="상세 음량 파형"`(막대 가운데 시각 `labelAt`, `playedUntil=currentTime`), 범위 안일 때만 `segment-cursor`(양 끝 포함), `preview-cursor`·미리보기 말풍선 클래스 글자 그대로, 눈금은 082 `segment-timeline.tsx:130-136`과 같은 마크업·값 `view.start + span × k/4`. 호버 상태·말풍선은 T12 몫이라 없다(맞음).
  slider 속성: onSeek 있을 때만 `role="slider"`·`tabIndex=0`·`aria-label="재생 위치"`·`aria-valuemin=0`·`aria-valuemax=round(end)`·`aria-valuenow=round(v)`·`aria-valuetext=시각(v)`, v = `preview ?? currentTime ?? view.start`. onSeek 없으면 role·tabindex·aria-value* 모두 빠지고 down이 미리보기를 만들지 않음(테스트 확인).
  드래그: down에서 `setPointerCapture` + `preview = timeAtX(clientX − rect.left, rect.width, view, end)`, 같은 `pointerId`의 move만 갱신, `onSeek` 0번·`onViewChange` 0번(드래그 중 보기 범위 고정). 해제는 `pointerup`·`pointercancel`·`lostpointercapture` 공용 `finish` — 활성 포인터를 먼저 비우고 캡처를 푼 뒤 `pointerup`일 때만 `onSeek` 한 번이므로 up 뒤 따라오는 `lostpointercapture`가 두 번째 처리를 하지 않는다. 다른 `pointerId`의 down·move·up은 무시(멀티터치).
  계약 차이 → 문서 수정: 계약은 up에서 `onSeek(preview)`였으나 AC-10은 x=300 move(1500) 뒤 x=400 up에서 `onSeek(1600)`을 요구한다. 구현은 AC대로 놓은 좌표를 쓴다. AC가 기준이므로 contract 5절 드래그 문구를 "놓은 좌표의 `timeAtX`"로 고쳤다(이 검토 커밋).
  테스트 이름 그대로(두 개), AC-10 값 전부: x=100 down → valuenow 1300·캡처, x=300 move → 미리보기 커서 50%·`aria-valuetext`/글자 "25:00"·`onSeek` 0번, x=400 up → `onSeek(1600)` 한 번·캡처 해제·미리보기·글자 사라짐; 움직임 없는 누르고 떼기 → `onSeek(1300)` 한 번; cancel·lostpointercapture(up 없이) 0번; 커서 1350 안 → 25%, 1199 밖 → 없음; 막대 600개(폭 600·span 600)·재생 전 막대 `fill-secondary`. 추가로 두 번째 포인터 무시, `currentTime` null → valuenow 1200.
  비차단 메모: ① 마우스 오른쪽·가운데 버튼 down도 드래그를 시작한다(`event.button` 검사 없음). 계약에 규칙이 없고 T9 개요도 같으므로 결함 아님 — T15 화면 점검 때 보고 필요하면 계약에 `button === 0`을 넣는다. ② `onViewChange`는 props에만 있고 T10에서 쓰지 않는다(T11 키보드 몫, 테스트가 0번 확인).
  재실행(검토): `corepack pnpm@10.30.1 --dir frontend exec vitest run src/components/waveform-detail.test.tsx --pool forks --maxWorkers 1` Node 22.24.0 — 2 passed.
  Codex 증거(`.agent-reports/097-T10.md`·`097-T10-verify.log`, gitignore 대상 확인, 검토자 재실행 아님): RED 모듈 부재 → 빈 컴포넌트 2 failed, GREEN 2 passed(파일 구문 32/32·분기 31/31·함수 8/8·라인 25/25).
  VERIFY Node v22.24.0·lint·typecheck 통과, `test --pool forks --maxWorkers 1` 84파일 417 passed, 커버리지 구문 1485/1485·분기 1300/1300·함수 429/429·라인 1288/1288 100%(로그 확인).
  T11 진행 가능(같은 파일에 contract 5절 키보드 규칙·`keyPreview` 연결, slider 속성은 이미 있음, 관문 없음).

### T11 상세 슬라이더를 키보드로 옮기고 Enter로 이동한다
- 담당: Codex · AC: AC-11
- 테스트: unit — `frontend/src/components/waveform-detail.test.tsx` `it("moves the preview with keys and seeks on enter")`, `it("is read only without a player")`
- 수정 파일: `frontend/src/components/waveform-detail.tsx`
- 커밋: `feat(frontend): keyboard seeking on the detail waveform`
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT — `e202b11`
- 검토(Claude, 2026-12-23): 범위 `583218c..e202b11` 커밋 하나·두 파일(`waveform-detail.tsx` +22/−2·`waveform-detail.test.tsx` +56), 트레일러 `Task: 097-T11`·`Co-Authored-By: Codex`, `agent_scope.py --range 583218c..e202b11` 통과(exit 0).
  contract 5절 키보드와 같다 — slider일 때만 `onKeyDown`(onSeek 있을 때 펼치는 속성 묶음 안), `next = keyPreview(key, shiftKey, preview ?? currentTime ?? view.start, end)`가 null이 아니면 `preventDefault`·`preview = next`, `next`가 `[start, start + span]` 밖이면 `onViewChange(min(end − span, max(0, next − span/2)), false)`(경계 포함은 안). Enter·Space는 `preview ≠ null`일 때만 `preventDefault`·`onSeek(preview)` 한 번·`preview = null`, Escape → `preview = null`. 키 미리보기 중에는 보기 범위가 안 바뀌어도 `onSeek` 0번.
  읽기 전용: onSeek 없으면 `onKeyDown`이 붙지 않고 role·tabindex·aria-value* 없음, 포인터 down이 캡처·미리보기를 만들지 않음. 추가로 렌더 중 `!onSeek && preview !== null`이면 `setPreview(null)` — onSeek가 사라질 때 남은 미리보기를 지운다(계약 "무동작"을 지키는 보강, 렌더 중 상태 조정 패턴이라 무한 렌더 없음).
  테스트 이름 그대로(두 개), AC-11 값 전부: view `{600,600}`·`currentTime` 1000에서 → 2번·Shift+→ 1번 → valuetext "17:50"·valuenow 1070·`onViewChange`/`onSeek` 0번, 첫 Enter는 기본 동작 취소(`fireEvent` false)·`onSeek(1070)` 한 번·미리보기 사라짐, 두 번째 Enter(미리보기 없음)는 취소 안 함; ←·Escape·Enter → valuenow 1000·`onSeek` 0번; `currentTime` 1190에서 Shift+→(1250) → `onViewChange(950, false)` 한 번, Home → `(0, false)`, End → `(1200, false)`(1800 − 300을 1200으로 clamp), Space → `onSeek(1800)`. 읽기 전용 쪽: slider·tabindex·aria-value* 없음, down/move/up 캡처·미리보기 없음, Home 기본 동작 그대로(true), `onViewChange`·`onSeek` 0번.
  비차단 메모: ① 드래그 중 방향키가 미리보기를 바꿔도 up은 놓은 좌표로 이동한다(계약에 규칙 없음, 포인터가 우선이라 자연스러움). ② Escape는 `preventDefault`를 하지 않는다(계약대로; 모달 안에 놓이면 바깥 닫기와 겹칠 수 있어 T15 화면 점검 때 본다). ③ `PointerEvent`는 named import인데 키 이벤트는 `React.KeyboardEvent` 전역 네임스페이스를 쓴다 — 타입 검사 통과, 스타일 차이뿐.
  재실행(검토): `corepack pnpm@10.30.1 --dir frontend exec vitest run src/components/waveform-detail.test.tsx --pool forks --maxWorkers 1` Node 22.24.0 — 4 passed.
  Codex 증거(`.agent-reports/097-T11.md`, gitignore 대상 확인, 검토자 재실행 아님): RED 2 failed(방향키 기본 동작 미취소·키 미리보기 없음), GREEN 4 passed(파일 구문 46/46·분기 48/48·함수 9/9·라인 38/38).
  VERIFY Node v22.24.0·lint·typecheck 통과, `test --pool forks --maxWorkers 1` 84파일 419 passed, 커버리지 구문 1499/1499·분기 1317/1317·함수 430/430·라인 1301/1301 100%(보고 확인).
  T12 진행 가능(같은 파일에 contract 5절 호버 상태·말풍선, `labelAt`·`SEGMENT_LEGEND`·원본 `loudness[floor(t)]`, 드래그 중 말풍선 없음; 관문 없음).

### T12 상세 호버 말풍선이 시각·라벨·원본 음량을 보인다
- 담당: Codex · AC: AC-12
- 테스트: unit — `frontend/src/components/waveform-detail.test.tsx` `it("shows the time, label and raw loudness on hover")`
- 수정 파일: `frontend/src/components/waveform-detail.tsx`
- 메모: 라벨은 `labelAt`(098에서 `labelsAt`으로). 음량은 `loudness[Math.floor(t)]` 원본.
- 커밋: `feat(frontend): detail tooltip with raw loudness`
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT — `004f055`
- 검토(Claude, 2026-12-23): 범위 `110f089..004f055` 커밋 하나·두 파일(`waveform-detail.tsx` +23/−2·`waveform-detail.test.tsx` +33), 트레일러 `Task: 097-T12`·`Co-Authored-By: Codex`, `agent_scope.py --range 110f089..004f055` 통과(exit 0).
  contract 5절 호버와 같다 — 상태 `hover: { x, time } | null`, 캡처한 포인터가 없고 `buttons === 0`인 `pointermove`만 `hover = { x: x / 폭, time: timeAtX(x, 폭, view, end) }`, `pointerleave` → `null`, onSeek 없어도 동작(읽기 전용 분기 밖).
  말풍선은 `preview === null && hover ≠ null`일 때만, 082 `segment-timeline.tsx:121-127` 클래스·`left = clamp(x × 100, 5, 95)%` 그대로, 글자 `formatTimestamp(t, useHours) · {labelAt 결과의 SEGMENT_LEGEND[label].name | "미분류"}`(082 "분류 안 됨"이 아니라 계약 문구), 음량은 원본 `loudness[Math.floor(t)]`이고 `undefined`(배열 밖)일 때만 `" · 음량 …"`을 뺀다 — 0도 표시(falsy로 빠지지 않음). `t`는 `timeAtX`가 `[0, end]`로 잘라 음수 첨자 없음.
  드래그 중 말풍선 없음: `pointerdown`이 먼저 `hover = null`(onSeek 없어도), 캡처 중 move는 미리보기만 갱신, 미리보기 말풍선이 있으면 호버 말풍선은 그리지 않는다. 취소 뒤 옛 말풍선이 되살아나지 않는다(다음 move까지 없음). 미리보기·`onSeek`·키보드 동작은 바뀌지 않았다.
  테스트 이름 그대로, AC-12 값: 폭 600·view `{150, 1200}`·`loudness[450] = 72`·singing `[450, 451)`에서 x 150 → `"07:30 · 완곡 가창 · 음량 72"`·left 25%; 누름·끌기 중 "음량" 없음, cancel 뒤 말풍선 없음; 읽기 전용에서 `buttons: 1` move는 말풍선 없음, x 150.375(450.75) → 같은 글자, x 151(452) → `"07:32 · 미분류 · 음량 0"`, x 151.5(453 = 길이) → `"07:33 · 미분류"`, leave 뒤 없음, `onSeek` 0번.
  비차단 메모: ① 호버 중 키보드·따라가기로 보기 범위가 바뀌면 말풍선은 다음 move까지 옛 시각을 보인다(계약에 규칙 없음, 마우스가 움직이면 곧 갱신). ② 터치는 누르지 않은 move가 없어 말풍선이 없다(계약 "누르지 않은 pointermove"와 같음). ③ 098에서 `labelAt` → `labelsAt`(" + " 결합)로 바꾼다(contract 7절).
  재실행(검토): `corepack pnpm@10.30.1 --dir frontend exec vitest run src/components/waveform-detail.test.tsx --pool forks --maxWorkers 1` Node 22.24.0 — 5 passed.
  Codex 증거(`.agent-reports/097-T12.md`, gitignore 대상 확인, 검토자 재실행 아님): RED 1 failed(말풍선 문구 없음), GREEN 1 passed, 파일 5 passed(구문 55/55·분기 63/63·함수 10/10·라인 48/48).
  VERIFY Node v22.24.0·lint·typecheck 통과, `test --pool forks --maxWorkers 1` 84파일 420 passed, 커버리지 구문 1508/1508·분기 1332/1332·함수 431/431·라인 1311/1311 100%(보고 확인).
  묶음 C 완료(T8~T12). T13 선행(T2·T3·T9·T12) 충족, G1 재확인(위 관문 G1) 통과 — T13 진행 가능.

## 묶음 D — 조립·e2e (G1 뒤)

### T13 감지 구간 카드가 음량이 있으면 개요·상세 파형과 보기 폭·따라가기를 조립한다
- 담당: Codex · AC: AC-13, AC-14
- 테스트: unit — `frontend/src/components/segment-timeline.test.tsx` `it("assembles overview and detail waveforms with spans and following")` + 위 "기존 테스트 변경" T13 세 항목
- 수정 파일: `frontend/src/components/segment-timeline.tsx` (+ 테스트 파일 `frontend/e2e/segment-waveform.spec.ts`의 기존 기대 갱신)
- 메모: contract 6절. 음량 없는 경로는 082 코드를 그대로 둔다(`loudness === null` 분기). `result-area.tsx`는 고치지 않는다. e2e 기대 갱신은 실행하지 않고 커밋(T14에서 실행).
- 허용 경로(설계 보정 2026-12-23): 정확히 셋 — 위 `수정 파일`의 컴포넌트·e2e 파일과 `테스트`의 단위 테스트 파일. 그 밖(`waveform-overview`·`waveform-detail`·`loudness-bars`·`segments.ts`·`result-area.tsx`·`ui.ts`)은 고치지 않는다.
  기존 단위 테스트는 위 "기존 테스트 변경" T13 두 행에 적힌 줄만 바꾸고, 이 파일의 다른 082 테스트(음량 없음)는 그대로 통과해야 한다. 새 테스트 `assembles …`는 AC-13 값(음량 3600개·길이 3600)으로 따로 쓴다.
  보정 근거: f1f9de4까지 첫 행은 "기대값 그대로"였지만 `:134`·`:139`·`:140`은 `getByRole("img", { name: "음량 파형" })`의 rect를 요구해 `loudness={null}`(svg 없음)에서는 실패한다 — 그 세 줄을 082 칸 막대의 실제 색·위치·잘림 기대로 바꾸고, 진폭·색 기대는 `:286` 다시 쓰기로 옮겼다.
- 커밋: `feat(frontend): overview and detail waveforms in the segment card`
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT — `909226d`
- 검토(Claude, 2026-12-23): 범위 `6e0e4ca..909226d` 커밋 하나·허용 경로 정확히 셋(`segment-timeline.tsx` +93/−37·`segment-timeline.test.tsx` +115/−34·`e2e/segment-waveform.spec.ts` +9/−5), 트레일러 `Task: 097-T13`·`Co-Authored-By: Codex`, `agent_scope.py --range 6e0e4ca..909226d` 통과(exit 0).
  분기: `SegmentTimeline`은 `end`·빈 구간 검사 뒤 `loudness === null`이면 `SegmentBlocks`, 배열이면 `SegmentWaveforms`(`key={end}`). 머리 줄(제목·범례)과 비율 칸은 공용 `SegmentCard`로 옮겼을 뿐 마크업·클래스 그대로.
  음량 없는 경로(AC-14, contract 6절 "한 줄도 바꾸지 않는다"): 지운 것은 `loudness`가 배열일 때만 돌던 `values`·svg 분기와 `h-20` 삼항뿐 — null일 때 결과였던 `relative w-full h-14`·칸 span·1·2·4·8배·"보기 위치"·"막대를 누르면 그 시각으로 이동해요"는 글자 그대로. 이 파일의 다른 082 테스트는 바뀌지 않고 통과.
  새 경로(contract 6절): 상태 `view {start: 0, span: defaultSpan(end)}`·`follow true`·`lastTime`, 렌더 중 `currentTime !== lastTime`이면 갱신하고 `follow`면 `followViewStart`(effect 없음). 축소/확대는 `detailSpans` 다음/앞 폭으로 `recenterView`, 양 끝 disabled, 폭 글자 `spanLabel`(082 `{zoom}×` 클래스). onSeek 있을 때만 `BUTTON_OUTLINE_SM`·`aria-pressed={follow}`·"현재 위치 따라가기"·`LocateFixed`. `onViewChange(s, f)` → `start = s`·`follow = f`. 본문 `WaveformOverview`(tracks) → `WaveformDetail`, "보기 위치"·`{n}×` 없음, 안내 "파형을 누르거나 끌어서 놓으면 그 시각으로 이동해요"(onSeek 있을 때). 마커·커서는 T8~T12 컴포넌트 그대로 — 이 조립에서 바뀐 것 없음.
  기존 테스트 변경(위 표 두 행): `zooms and pans …`는 ① fixture 삭제 ② `loudness={null}` ③ `:134` → svg 없음·span 1개 `bg-secondary`·`left 0%`/`width 100%` ④ `:139-140` → span 2개 `[0] bg-secondary/45` 0%·≈100/3, `[1] bg-surface-container-highest` ≈100/3·≈200/3 — 넷 외 줄 변경 없음. `draws a loudness waveform …`는 이름 그대로 본문만 ①~⑤ 값대로(개요 240·높이 20/80·색 네 구간, 상세 600·20/40·`fill-secondary`, 커서 25%/50%, 700 → 상세 80/10·[0]·[299] `fill-outline`·[300] `fill-secondary/45`·[400] `fill-surface-container-highest`, 커서 ≈700/12·≈100/6). 더한 기대 둘(onSeek 없음 → 안내·따라가기 버튼 없음)은 다시 쓴 본문 안이라 허용 범위.
  새 테스트 `assembles …`(AC-13): 음량 3600·길이 3600·`ResizeObserver` 없음 → 개요 240·상세 600, "10분", `aria-pressed=true`·버튼/아이콘 클래스, 확대 → 첫 눈금 `00:02:30`·"5분", "보기 위치"·`×` 없음, 1분에서 확대 disabled·전체에서 축소 disabled, 10분으로 돌아와 `currentTime` 1000 → `00:15:40`(940), 1700 → `00:27:20`(1640), 개요 창 끌기(폭 360, −20px = −200초) → `aria-pressed=false`·`00:24:00`, 2500에서도 고정, 토글 → true·2520에서 `00:41:00`(2460), `onSeek` 0번. 값 손계산과 일치.
  e2e 기대(실행 안 함, T14에서): "전체/상세 음량 파형", rect 수 = `overviewBarCount(Math.round(개요 폭))`(훅도 `Math.round(contentRect.width)`, 개요 루트에 padding·border 없음), "5분"/"10분", `segment-bar` → `waveform-detail` 다음 형제의 마지막 눈금 "07:30"(end 1200·span 300·start 150), 마커 `seekTo(300)` 그대로 — 위 표 셋째 행과 같다.
  B 호환(최신 B `8bc07a5`): merge-base `9d066fb` 뒤 B가 바꾼 C 관련 파일은 `e2e/segment-waveform.spec.ts`(`:41` `pauseVideo()` 한 줄)와 `result-area.tsx`뿐, `segment-timeline*`·`segments.ts` 변경 없음. `2b5ae14..8bc07a5`의 `result-area.tsx` 변경은 `TrackList`의 `playbackStatus` 한 줄 — `SegmentTimeline` 호출(`currentTime={playback.time}`·`onSeek={(s) => send({kind:"seek",…})}`, 플레이어 없으면 `null`·onSeek 없음) 그대로. `git merge-tree --write-tree HEAD feature/result-ux-improvement` 충돌 없음, 병합본 e2e에 `pauseVideo()`(`:42`)와 T13 기대가 함께 남는다 — 통합 때 B 줄을 지우지 않는다.
  비차단 메모: ① `key={end}`로 길이가 바뀌면 보기·따라가기 상태를 처음으로 되돌린다 — 계약에 없지만 `span ∈ detailSpans(end)` 불변식을 지키는 보강. ② 확대/축소는 `follow`를 건드리지 않아, 따라가는 중 확대 뒤 다음 `currentTime` 변화에서 `followViewStart`가 범위를 다시 맞출 수 있다(계약 그대로). ③ 테스트의 `getAttribute(…)!` 비null 단언은 lint 통과·금지 목록(`any`·`@ts-ignore`) 밖.
  재실행(검토): `corepack pnpm@10.30.1 --dir frontend exec vitest run src/components/segment-timeline.test.tsx --pool forks --maxWorkers 1` Node 22.24.0 — 14 passed. 브라우저·전체 스위트는 돌리지 않았다(T14·통합 몫).
  Codex 증거(`.agent-reports/097-T13.md`, gitignore 대상 확인, 검토자 재실행 아님): RED 1 failed("전체 음량 파형" img 없음), GREEN 1 passed·파일 14 passed. VERIFY Node v22.24.0·lint·typecheck 통과, `test --pool forks --maxWorkers 1` 84파일 421 passed, 커버리지 구문 1526/1526·분기 1334/1334·함수 438/438·라인 1327/1327 100%(보고 확인). e2e 미실행(지시대로).
  묶음 D의 T13 완료. T14는 아래 보정대로 진행 가능 — 단, 고정 포트 E2E 슬롯 배정과 B 통합 뒤.

### T16 e2e: 기존 감지 구간 e2e가 음량 없음을 명시해 칸 막대 경로로 이동한다 (T14 재시도 전)
- 담당: Codex · AC: AC-14(음량 없는 경로 회귀), AC-15의 "기존 Playwright 전체 통과" 선행
- 테스트: e2e — `frontend/e2e/segment-timeline.spec.ts` `test("seeks the player from the segment timeline and shows the measured shares")` (기존 테스트, 이름 그대로)
- 수정 파일: 없음(테스트만). 유형: 확인 테스트. 제품 코드·다른 e2e 파일·설정은 고치지 않는다(제품 변경 없음).
- 배경(Claude, 2026-12-23): T14 첫 시도(`.agent-reports/097-T14.md`, 기준 `0203660`)의 전체 Playwright에서 `segment-timeline.spec.ts:82` `segment-bar` 클릭이 30초 대기 초과. 이 fixture는 `...body`로 실제 응답의 `loudness`(배열)를 그대로 넘겨 T13 뒤 `segment-timeline.tsx:30`의 파형 경로(`segment-bar` 없음)를 탄다. 이 테스트의 기대(범례·`segment-bar` 클릭·`seekTo` 570~630)는 082 칸 막대 경로 것이므로 fixture가 음량 없음을 명시해야 한다. 음량 있는 경로(non-null)는 `segment-waveform.spec.ts`(`explores …`·T14 `scrubs …`)와 단위 테스트가 맡으므로 여기로 옮기지 않는다.
- 변경(정확히): 위 "기존 테스트 변경" T16 행 — ① `route.fulfill`의 json에서 `...body,` 뒤에 `loudness: null,` (실제 API 필드 이름 `loudness`, `job-view.tsx:68`이 `null` 허용 → `segment-timeline.tsx:30` `loudness === null` 분기) ② 비율 `toHaveText([...])` 뒤, 클릭 앞에 `await expect(timeline.getByTestId("segment-bar")).toBeVisible();` ③ `await expect(timeline.getByRole("img", { name: /음량 파형/ })).toHaveCount(0);`(전체·상세 음량 파형 둘 다 없음). 흉내 클래스·`pauseVideo()`·`durationSeconds`·구간·범례 기대·클릭·`seekTo` 기대는 그대로.
- 확인 가드: 변경 전 실패는 T14 보고서의 `:82` 30초 대기 초과로 갈음(재실행 불필요) → 보고서에 `RED N/A(확인 테스트, 변경 전 실패는 097-T14.md)`. 변경 뒤 대상 테스트 통과 확인 후, ① `loudness: null,` 줄을 임시로 지우고 같은 대상 명령을 돌려 ③ `toHaveCount(0)` 기대에서 실패(Expected 0, Received 2)를 눈으로 확인 → ② 줄을 되돌리고(try/finally 또는 `git diff`로 원복 확인) 다시 통과. 가드 실패 로그를 보고서에 남긴다.
- 실행(고정 포트 3000·8000 슬롯은 총괄 배정 뒤에만):
  대상(격리) — `pnpm --dir frontend exec playwright test e2e/segment-timeline.spec.ts` 한 파일만. 보고서에 실제로 돈 테스트 수(1)를 적는다 — 파일 필터가 셸에서 빠져 전체가 돌면(T14 VERIFY 사례) 대상 실행으로 치지 않고 인자 전달을 고쳐 다시 돈다.
  VERIFY — 공통 VERIFY(`lint && typecheck && test --pool forks --maxWorkers 2`, 커버리지 100%) + 위 대상 e2e 통과. 전체 Playwright는 이 태스크의 통과 조건이 아니다(`home.spec.ts:24` "결과 보기" hidden 실패는 B 쪽 별도 수정 몫 — T16 범위 밖, 결과에 그 한 건만 남았는지 참고로 적을 수 있다).
- 수용: 커밋 하나, 변경 파일 정확히 `frontend/e2e/segment-timeline.spec.ts`(+3줄 안팎, 삭제 0줄), 트레일러 `Task: 097-T16`·`Co-Authored-By: Codex`, `scripts/agent_scope.py --range <base>..<head>` 통과. 격리 대상 e2e 1 passed, 가드 실패 확인·원복, 공통 VERIFY 통과·커버리지 100%.
- 커밋: `test(e2e): pin the segment timeline e2e to the block path`
- [x] RED(N/A, 확인 테스트)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT — `6cda1d5`
- 검토(Claude, 2026-12-23): 범위 `410e76b..6cda1d5` 한 파일 `frontend/e2e/segment-timeline.spec.ts` +3/−0(numstat `3 0`), `frontend/src` 변경 0줄(제품 변경 없음). 트레일러 `Task: 097-T16`·`Co-Authored-By: Codex`, `agent_scope.py --range 410e76b..6cda1d5` exit 0.
  추가 셋이 지시와 글자 그대로: `...body,` 뒤 `loudness: null,`(`:63`), 비율 기대 뒤·클릭 앞 `segment-bar` visible(`:83`)·`/음량 파형/` img `toHaveCount(0)`(`:84`). 흉내·`durationSeconds` 1200·범례 네 줄·`segment-bar` 클릭·`seekTo` 570~630 기대 그대로.
  Codex 증거(`.agent-reports/097-T16.md` gitignore 확인 + 원본 로그 `%TEMP%/t16ef2ea/*.log`, 검토자 재실행 없음): 격리 대상 `green.log`·`restored.log` 모두 `Running 1 test using 1 worker`·1 passed(24.2s·23.2s).
  가드 `guard.log`(`loudness: null` 제거) 1 failed — 실패 지점은 지시한 `:84` `toHaveCount(0)`가 아니라 그 앞 `:83` `toBeVisible`(element(s) not found)에서 먼저 멈춤. 보충 진단 `count.log`(첫 기대 soft)에서 `:84` Expected 0·Received 2 확인 → 가드 의도 충족. 원복 뒤 diff +3/−0·1 passed.
  VERIFY: lint·typecheck 출력 오류 없음, `test --pool forks --maxWorkers 1`(총괄 배정 조건, 지시의 2와 다름 — 결과 영향 없음) 87파일 461 passed, 커버리지 구문 1577/1577·분기 1410/1410·함수 448/448·라인 1369/1369 100%. 전체 Playwright·T14 미실행(지시대로). 실행 전후 3000/8000/8099 리스너 없음(보고).
  T16 완료. B 통합·T14 재시도 진행 가능(T14 재시도는 `097-T14-repro/T14.patch`를 HEAD에 `git apply --check` 후 적용, `home.spec.ts:24`는 B 별도 수정 몫).

### T14 e2e: 끌어 놓기·개요·마커가 각각 한 번씩만 이동한다
- 담당: Codex · AC: AC-15
- 테스트: e2e — `frontend/e2e/segment-waveform.spec.ts` `test("scrubs, seeks from the overview and markers without extra player calls")`
- 수정 파일: 없음(테스트만). 유형: 확인 테스트 — T13 뒤 통과. 가드: `seekTo` 기대 횟수를 4로 바꾸면 실패해야 한다.
- 메모: 082 e2e의 `window.YT` 흉내·`/timeline` 가로채기를 그대로 쓰고 음량 3600개(`Array.from({length:3600},(_,i)=>i%100)`). `page.locator("audio, video")` 0개. **고정 포트(3000·8000) E2E 슬롯은 총괄 배정 뒤에만 실행.**
- 착수 전 보정(Claude, 2026-12-23, T13 검토 때): AGENTS.md 2절 기준 `유형: 확인 테스트`로 이미 표시됨 — 처음부터 통과하면 보고서에 `RED N/A`, 대신 가드(기대 `seekTo` 횟수 3 → 4로 바꿔 실패 확인 후 되돌림)를 보고서에 적는다.
  허용 경로는 `frontend/e2e/segment-waveform.spec.ts` 하나. 기존 `explores …` 테스트(T13 갱신본)는 바꾸지 않는다. 새 테스트의 `window.YT` 흉내는 같은 파일 안에서 기존 흉내를 공유하거나 복사하되 **B의 `pauseVideo()` 줄을 포함**하고, `/timeline` 가로채기에서 `durationSeconds` 3600·음량 3600개로 바꾼다.
  실행 순서: B 통합(이 파일에 `pauseVideo()`가 들어간 상태) → 총괄의 고정 포트(3000·8000) 슬롯 배정 → 새 테스트 → 기존 Playwright 전체(AC-15 "기존 Playwright 전체 통과"). 슬롯 없이는 커밋만 하지 말고 멈춰 보고한다.
- 재시도 선행(Claude, 2026-12-23): 첫 시도 STOPPED(`.agent-reports/097-T14.md`). 재시도는 **T16 커밋 뒤**에만. 보존 패치 `097-T14-repro/T14.patch`는 T16 뒤 HEAD에 `git apply --check`로 다시 확인하고 적용. VERIFY의 "기존 Playwright 전체 통과" 중 `home.spec.ts:24`(결과 보기 hidden)는 B 별도 수정 몫 — 그 수정이 들어오기 전 재시도면 그 한 건만 남는지 보고하고 멈춘다.
- 커밋: `test(e2e): one seek per waveform gesture`
- [x] RED(N/A, 확인 테스트)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT — `8a1fc2a`
- 검토(Claude, 2026-12-23, 재시도): 범위 `42c46be..8a1fc2a` 커밋 하나·한 파일 `frontend/e2e/segment-waveform.spec.ts` +92/−0(numstat `92 0`), `frontend/src`·`backend` 변경 0줄. 트레일러 `Task: 097-T14`·`Co-Authored-By: Codex`(interpret-trailers 확인), `agent_scope.py --range 42c46be..8a1fc2a` exit 0(검토자 재실행).
  보존 패치 `097-T14-repro/T14.patch`가 커밋 diff와 바이트까지 같고(`diff` 출력 없음) `git apply --check -R` 통과. 기존 `explores …`(T13 갱신본)는 삭제·변경 줄 없음(추가만).
  새 테스트(이름 그대로)가 AC-15·메모와 같다: `window.YT` 흉내 복사본에 B의 `pauseVideo()` 포함, `/timeline` 가로채기에서 실제 응답 `loudness` `[0,0,0]` 확인 뒤 `durationSeconds` 3600·`Array.from({length:3600},(_,i)=>i%100)`·트랙 300~600·네 구간.
  상세를 1/4→3/4로 8단계 끌기 중 `seekTo` 0번 → 놓을 때 1 → 개요 누르기 2 → 마커 "사건의 지평선 00:05:00" 3, 세 번째 `seconds` 300, 앞뒤 `audio, video` 0개. 가드 줄(`:187`)은 커밋본에서 3으로 원복됨.
  Codex 증거(원본 `%TEMP%/t14r42c46be/*.raw`·`.agent-reports/097-T14-retry-*.log`, 검토자 브라우저 재실행 없음): 격리 `-g scrubs` `Running 1 test`·1 passed(25.5s), 가드(3→4) 1 failed `Expected length: 4 / Received length: 3`(받은 값 450·1799.97·300 — 상세 기본 10분 보기 3/4 지점·개요 가운데·마커, 손계산과 맞음), 파일 2 passed, 전체 `Running 47 tests` 47 passed(3.0m) — home `#7`·`#8`(090-T20 반영본), 칸 막대 경로 `segment-timeline` `#29`, `segment-waveform` `#30`·`#31` 포함.
  스냅숏: 백엔드 `head.tar` sha256이 `git archive 42c46be`와 같고 `get-tar-commit-id` = `42c46be`. 프런트는 이 워크트리(42c46be + 패치, 제품 코드 변경 없음) production 빌드, 매회 새 `e2e.db`·포트 3000/8000/8099 비어 있음 확인(`setup.sh`). VERIFY lint·typecheck exit 0, vitest 87파일 461 passed, 커버리지 구문 1577/1577·분기 1410/1410·함수 448/448·라인 1369/1369 100%.
  비차단 메모: ① 정리본 `097-T14-retry-full.log`에서 `#5 email-auth`·uvicorn 줄이 빠졌다 — 원본 `full.raw`에는 `ok 5` 있음, 합계 47과 일치. ② 백엔드는 WSL에서 `run_spawn.py`(spawn 시작 방식, 같은 app·포트)로 띄웠다 — 설정 표준 명령과 다르나 앱·DB·시드는 같다. ③ 테스트는 횟수만 검사하고 앞 두 `seekTo` 값(450·1800 근처)은 검사하지 않는다 — AC-15는 횟수 기준이라 충족. ④ 공용 `.git/hooks`에 pre-commit 훅이 설치돼 있지 않아 commit-msg `agent-scope`는 커밋 때 자동으로 돌지 않았다 — 검토자 수동 실행으로 갈음.
  T14 완료 → AC-15 충족. T15(화면 대조)·spec-verify 진행 가능 — 브라우저 실행은 고정 포트 슬롯 배정 뒤.

### T15 화면 대조 (Claude)
- 담당: Claude · AC: AC-16 · spec-verify 5절과 함께. 라이트·다크 × 320·375·768·1440·1920, reduced-motion 한 번. 스크린샷 설명을 spec.md 검증 기록에.
- [x] 화면 대조 — 2026-12-23, `20a67fe`. 20조합 넘침 0px·콘솔 오류 0·상세 막대 최소 1.40px, 상호작용·터치 확인, 스크린샷 45장. 기록은 spec.md "검증 기록", 원문 `.agent-reports/097-T15/`(스크립트 `097-T15-prep/`).
