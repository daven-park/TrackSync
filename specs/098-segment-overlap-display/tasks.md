# 098 태스크 — 겹친 구간 표시

규칙: 태스크 하나 = 한 문장 동작 하나 = 테스트 함수 1~2개 = 소스 파일 1~2개 = 커밋 하나 (CONTRIBUTING.md 5.1).

공통
- **구현은 Codex**(codex-relay), T15만 Claude. 커밋 트레일러 `Task: 098-T<n>` + `Co-Authored-By: Codex <noreply@openai.com>`.
- 값·이름·클래스·문구는 [contract.md](contract.md)에서 **그대로 복사**한다. 백분율·라벨·글자는 `toBe`/`toEqual`, left·width·초는 `parseFloat` 뒤 `toBeCloseTo(x, 3)`.
- VERIFY: `pnpm --dir frontend lint && pnpm --dir frontend typecheck && pnpm --dir frontend test --pool forks --maxWorkers 2` (Node 22, 커버리지 구문·분기·함수·라인 100%).
  T14만 추가로 Playwright(고정 포트 — 관문 G1).
- **바꾸지 않는 파일**(contract 0·7절): `frontend/src/lib/segments.ts`·`segments.test.ts`(D), `result-area.tsx`·`video-player.tsx`·`lib/player.ts`·`ui.ts`(B),
  `loudness-bars.tsx`, 기존 e2e, 백엔드, `package.json`·락파일. 새 계산이 필요해 보이면 멈추고 보고한다(D에 요청).
- 기존 테스트는 contract 6절 표의 행만, 그 태스크에서만 고친다. 표 밖 기존 테스트가 깨지면 구현을 고치거나 멈춘다 — 기대를 고치지 않는다.
- 포인터 테스트는 097 방식(`getBoundingClientRect` 덮어쓰기, `setPointerCapture`·`hasPointerCapture`·`releasePointerCapture` 흉내, `vi.stubGlobal("ResizeObserver", undefined)`).
  jsdom 30의 `PointerEvent`는 `pointerType`·`button`을 받는다. 못 받으면 RED 보고에 적고 `createEvent.pointerDown` 뒤 `Object.defineProperty`로 넣는다.

## 기존 테스트 변경

contract 6절 표 그대로 — T9(`waveform-detail.test.tsx` `aria-valuetext` 두 줄), T12(`shows the measured shares`), T13(`shows a time and label tooltip on hover`). 그 밖 0.

## 수용 기준 → 태스크

| AC | 태스크 | AC | 태스크 |
|---|---|---|---|
| AC-1 | T1 | AC-8 | T9 |
| AC-2 | T2 | AC-9 | T11 |
| AC-3 | T3 | AC-10 | T12 |
| AC-4 | T4 | AC-11 | T13 |
| AC-5 | T5, T7 | AC-12 | T14 |
| AC-6 | T6, T10 | AC-13 | T15, **T19**(재개) |
| AC-7 | T8 | AC-14 | T15, T19 |
| AC-15 | T16, T17 | AC-16 | T18 |

## 순서·관문

- T1 → T2 → T3(같은 파일) → T4(T1) · T5 → T6(같은 파일, T1 뒤 아무 때) · T7 → T8(T2·T3) → T9 → T10(같은 파일) · T11(T4) → T12 → T13(T2·T3, 같은 파일).
  모두 한 워크트리에서 번호 순서대로 넘긴다(병렬 없음).
- **G1**(총괄): T14 앞에 고정 포트 E2E 슬롯 배정. 없으면 T14·T15 브라우저 부분만 멈추고 T1~T13은 진행.
- 재개: T16 → T17 → **G2**(총괄: 고정 포트 E2E 슬롯) → T18 → T19. G2가 없으면 T17까지 진행하고 멈춘다.
- 098 완료 뒤 **D로 넘김**(이 스펙 태스크 아님): `labelAt`·`segmentShares` 삭제 — 컴포넌트 import 0건을 T15가 확인한 뒤 D 승인으로 D 스펙에서.

### T1 한 라벨의 구간을 보기 범위로 잘라 합친다
- 담당: Codex · AC: AC-1
- 테스트: unit — `frontend/src/lib/waveform.test.ts` `it("clips and merges one label's segments into lane intervals")`
- 수정 파일: `frontend/src/lib/waveform.ts`
- 메모: contract 1.1절 `Interval`·`laneIntervals`. 기대값은 1.1절 표 8행 전부. `F1_SEGMENTS`는 103 contract 4절 코드 블록을 이 테스트 파일 위쪽 상수로 복사한다
  (`segments.test.ts`에서 import하지 않음). 입력 배열이 바뀌지 않았는지 `toEqual(복사본)`으로 한 번 확인.
- 커밋: `feat(frontend): clip and merge segment lanes`
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT — `393ee2f`
- 검토(Claude, 2026-12-23): 범위 `78fff42..393ee2f` 커밋 하나·두 파일(`waveform.ts` +31·`waveform.test.ts` +49, 삭제 0줄), 트레일러 `Task: 098-T1`·`Co-Authored-By: Codex`, `agent_scope.py --range` 통과(exit 0).
  `segments.ts`·`segments.test.ts` 0줄, 기존 export·`it` 블록 변경 없음(import 목록에 `laneIntervals`·`Segment` 타입 추가만). `Interval`·`laneIntervals` 시그니처가 contract 1.1절과 같고
  본문이 자르기(`Math.max`/`Math.min`, `end > start`라 `NaN`·길이 0 제외) → 새 배열만 `start` 오름차순 정렬 → `<=` 맞닿음 합치기 순서 그대로; 합칠 때 바꾸는 객체는 새로 만든 구간뿐이라 입력 불변.
  테스트 이름 그대로, 1.1절 표 8행 전부 `toEqual`(10–13 창 세 라벨 포함), `F1_SEGMENTS`가 103 contract 4절과 글자 그대로(D 테스트 import 없음), `structuredClone` 복사본으로 입력 불변 단언.
  Codex 증거(`.agent-reports/098-T1.md`, gitignore 확인, 검토자 재실행 아님): RED `TypeError: laneIntervals is not a function`, GREEN 1 passed; VERIFY Node 22.24.0 lint·typecheck 통과, vitest 87파일 468건, 커버리지 4종 100%.
  재실행(검토): `corepack pnpm@10.30.1 --dir frontend exec vitest run src/lib/waveform.test.ts --pool forks --maxWorkers 1 --coverage.enabled=false` Node 22.24.0 — 10 passed. 발견 없음, T2 진행 가능.

### T2 말풍선을 포인터 위치에 따라 왼쪽·가운데·오른쪽에 붙인다
- 담당: Codex · AC: AC-2
- 테스트: unit — `frontend/src/lib/waveform.test.ts` `it("anchors a tooltip inside the waveform")`
- 수정 파일: `frontend/src/lib/waveform.ts`
- 메모: contract 1.2절 `TooltipAlign`·`tooltipAnchor`·`TOOLTIP_ALIGN`·`TOOLTIP`. 값 6개(1/3은 `toBeCloseTo(100 / 3, 9)`) + 두 상수 문자열 `toBe`/`toEqual`.
- 커밋: `feat(frontend): anchor waveform tooltips inside the bar`
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT — `2e49180`
- 검토(Claude, 2026-12-23): 범위 `6738af3..2e49180` 커밋 하나·두 파일(`waveform.ts` +18·`waveform.test.ts` +22, 삭제 0줄), 트레일러 `Task: 098-T2`·`Co-Authored-By: Codex`, `agent_scope.py --range` 통과(exit 0).
  `segments.ts`·`segments.test.ts` 0줄, 기존 export·`it` 블록 변경 없음(import 목록에 세 이름 추가만). `TooltipAlign`·`tooltipAnchor` 시그니처와 `TOOLTIP_ALIGN`·`TOOLTIP` 문자열이 contract 1.2절과 글자 그대로.
  본문이 `Math.min(1, Math.max(0, ratio))` 자르기 → `left = r × 100` → `r < 1/3` start · `r > 2/3` end · 나머지 center라 경계 1/3·2/3은 center(계약 식과 같음).
  테스트 이름 그대로, 값 6개(1/3은 `toBeCloseTo(100 / 3, 9)`·`align` `toBe`) + 두 상수 `toEqual`/`toBe`. 검토자 재실행: `waveform.test.ts` 11 passed(Node 22.24.0, 커버리지 끔).
  Codex 증거(`.agent-reports/098-T2.md`, gitignore 확인, 전체는 재실행 아님): RED `TypeError: tooltipAnchor is not a function`, GREEN 1 passed; VERIFY lint·typecheck 통과, vitest 87파일 469건, 커버리지 4종 100%.
  비차단 관찰: `ratio`가 `NaN`이면 `left`가 `NaN`·`align` center — 계약 밖이고 호출부(T8·T13)가 유한 비율만 넘기므로 그대로 둔다.

### T3 겹친 라벨 이름을 받은 순서대로 잇는다
- 담당: Codex · AC: AC-3
- 테스트: unit — `frontend/src/lib/waveform.test.ts` `it("describes the labels at a moment")`
- 수정 파일: `frontend/src/lib/waveform.ts`
- 메모: contract 1.3절. `SEGMENT_LEGEND`는 `@/lib/segments`에서 import만. 값 3개 + 순서 유지 확인(`["talk", "singing"]` → "대화/소통 + 완곡 가창").
- 커밋: `feat(frontend): describe overlapping segment labels`
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT — `ebbc5e4`
- 검토(Claude, 2026-12-23): 범위 `0fa14ae..ebbc5e4` 커밋 하나·두 파일(`waveform.ts` +7·`waveform.test.ts` +8, 삭제 0줄), 트레일러 `Task: 098-T3`·`Co-Authored-By: Codex`, `agent_scope.py --range` 통과(exit 0).
  `segments.ts`·`segments.test.ts` 0줄(D 코드 변경 없음), `SEGMENT_LEGEND`는 `@/lib/segments`에서 import만, 기존 export·`it` 블록 변경 없음(import 목록에 `describeLabels` 추가만).
  시그니처·본문이 contract 1.3절과 글자 그대로(`length === 0` → "미분류", 아니면 `SEGMENT_LEGEND[l].name`을 `" + "`로 잇기, 정렬 없음).
  테스트 이름 그대로, 계약 값 3개 + 순서 유지(`["talk", "singing"]` → "대화/소통 + 완곡 가창") `toBe`. 검토자 재실행: `waveform.test.ts` 12 passed(Node 22.24.0, 커버리지 끔).
  Codex 증거(`.agent-reports/098-T3.md`, gitignore 확인, 전체는 재실행 아님): RED `TypeError: describeLabels is not a function`, GREEN 1 passed; VERIFY lint·typecheck 통과, vitest 87파일 470건, 커버리지 4종 100%.
  비차단 관찰: 같은 모듈을 값은 `@/lib/segments`, 타입은 기존 `./segments`로 두 번 import한다 — 태스크 메모대로이고 lint 통과라 그대로 둔다.

### T4 라벨마다 한 줄씩 보기 범위의 구간 띠를 그린다
- 담당: Codex · AC: AC-4
- 테스트: unit — `frontend/src/components/segment-lanes.test.tsx` `it("draws one lane per present label in priority order")`
- 수정 파일: `frontend/src/components/segment-lanes.tsx`
- 메모: contract 2절 구조·클래스 그대로, `useMemo([segments, from, to])`. 기대: 컨테이너 `aria-hidden="true"`·`flex flex-col gap-px`, `data-lane` 순서, 줄 클래스,
  span 클래스(`absolute inset-y-0` + 범례 색), 2절 표 left·width 전부, talk 10–16이 span 하나. 같은 테스트에서 `from` 10·`to` 13 재렌더 → singing (0, 100)·talk (0, 100)·bgm (66.667, 33.333).
- 커밋: `feat(frontend): draw segment lanes for the visible range`
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT — `0ff7dab`
- 검토(Claude, 2026-12-23): 범위 `8e34a08..0ff7dab` 커밋 하나·새 파일 두 개(`segment-lanes.tsx` +37·`segment-lanes.test.tsx` +56, 삭제 0줄), 트레일러 `Task: 098-T4`·`Co-Authored-By: Codex`, `agent_scope.py --range` 통과(exit 0).
  D·B 파일·호출부 0줄(연결은 T11). 구조가 contract 2절 그대로: 컨테이너 `data-testid="segment-lanes"`·`aria-hidden="true"`·`flex flex-col gap-px`, 줄은 `EXCLUSIVE_PRIORITY` 중 `segments.some`으로 있는 라벨만 `data-lane`·`relative h-1 overflow-hidden rounded-full sm:h-1.5`(줄 바탕 색 없음),
  span `absolute inset-y-0 ${SEGMENT_LEGEND[label].color}`·left `(start − from)/(to − from)×100%`·width `(end − start)/(to − from)×100%`. 자르기·합치기는 `laneIntervals`(T1) 호출만, 계산은 `useMemo(…, [segments, from, to])` 하나.
  테스트 이름 그대로, F1은 103 contract 4절과 같은 8행. 0–25.4: 줄 순서 singing·humming(빈 줄)·bgm·talk, 클래스 `exact`, 2절 표 left·width 8개 `toBeCloseTo(x, 3)`, talk 10–15·14–16이 span 하나(줄 span 2개).
  `from` 10·`to` 13 재렌더 → singing (0, 100)·talk (0, 100)·bgm (66.667, 33.333)·humming 빈 줄 유지. 추가로 talk만 넘긴 재렌더에서 줄이 talk 하나로 준다 — 세 의존성이 모두 재렌더로 검증된다(`from`·`to` 빠지면 2번째, `segments` 빠지면 3번째 단언이 깨짐).
  React key는 합친 구간의 `start`(합친 뒤라 줄 안에서 유일). 검토자 재실행: `segment-lanes.test.tsx` 1 passed(Node 22.24.0, 커버리지 끔).
  Codex 증거(`.agent-reports/098-T4.md`, gitignore 확인, 전체는 재실행 아님): RED `Failed to resolve import "./segment-lanes"`, GREEN 1 passed; VERIFY lint·typecheck 통과, vitest 88파일 471건, 커버리지 4종 100%.
  비차단 관찰: `to === from`이면 left·width가 `NaN`/`Infinity`% — 계약 밖(`to`는 `view.start + view.span`)이라 그대로 두고, `view.span > 0`인지는 T11 연결 검토에서 확인한다.

### T5 개요 막대를 배타 라벨로 칠하고 재생 시각만 바뀌면 다시 계산하지 않는다
- 담당: Codex · AC: AC-5
- 테스트: unit — `frontend/src/components/waveform-overview.test.tsx` `it("colours bars by the exclusive label and memoises them")`, `it("labels a short overview at the centres of the bars it draws")`
- 수정 파일: `frontend/src/components/waveform-overview.tsx`
- 메모: contract 3.1절(라벨 분모 = `values.length`). 테스트 파일 위에 `vi.mock("@/lib/segments", async (importOriginal) => { const actual = await importOriginal<typeof import("@/lib/segments")>();
  return { ...actual, exclusiveLabelAt: vi.fn(actual.exclusiveLabelAt) }; })` — 실제 함수를 감싸므로 기존 테스트 동작은 같다(`beforeEach`/`mockClear`로 다른 테스트와 분리).
  - 첫 테스트(메모): 음량 240개 50, 구간 `[talk 0–240, singing 120–240]`, 끝 240, 보기 `{0, 240}`, 폭 `null`(막대 240 = `values.length`). 기대: rect 240개,
    rect[0]·[119] `fill-outline`, [120]·[239] `fill-secondary`; 호출 240번 → `currentTime` 30 재렌더 뒤 240번 → 같은 내용 새 배열로 재렌더 뒤 480번.
  - 둘째 테스트(짧은 개요, 분모 회귀): 음량 100개 50, 구간 `[talk 0–100, singing 50–100]`, 끝 100, 보기 `{0, 100}`, 폭 `null`(`bars` 240이지만 `aggregateBars`가 100개를 돌려줌).
    기대: rect 정확히 100개, rect[0]·[49] `fill-outline`, [50]·[99] `fill-secondary`; 호출 100번. (`bars` 분모로 구현하면 [50]·[99]가 `fill-outline`이라 깨져야 한다.)
  - RED 메모: 첫 STOPPED 시도(`.agent-reports/098-T5.md`)는 끝 100 입력에 막대 240을 기대해 계약과 어긋났다 — 위 두 입력으로 바꾼 것이 정정이다.
- 커밋: `feat(frontend): colour the overview by the exclusive label`
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT — `da7bad6`
- 검토(Claude, 2026-12-23): 범위 `78fbc9d..da7bad6` 커밋 하나·파일 두 개(`waveform-overview.tsx` +9/−4·`waveform-overview.test.tsx` +54/−1, 지운 줄은 vitest import 한 줄), 트레일러 `Task: 098-T5`·`Co-Authored-By: Codex`, `agent_scope.py --range` 통과(exit 0).
  D·B 파일·`loudness-bars.tsx`·호출부 0줄. 구현이 contract 3.1절 그대로: `labelAt` import 제거, `useMemo(() => { values = aggregateBars(loudness, 0, end, bars, DISPLAY_METHOD); labels = values.map(… exclusiveLabelAt(segments, ((i + 0.5) / values.length) * end)) }, [loudness, segments, end, bars])` — 분모 `values.length`, 의존성 4개 계약과 같음(`currentTime`·`view` 없음).
  포인터·누르기·창 끌기·커서·마커·`onSeek`/`onViewChange` 경로 0줄 변경(T6 버튼 규칙은 아직 없음 — 계약대로 T6 몫). 기존 테스트 3개 본문 0줄 변경, `vi.mock`은 실제 함수를 감싸고 `beforeEach` `mockClear`로 분리.
  값 대조: 240초·막대 240 — 가운데 `i + 0.5`초라 [119] 119.5초 talk만 → `fill-outline`, [120] 120.5초 talk+singing → 배타 singing `fill-secondary`; 호출 240 → `currentTime` 30(같은 참조) 240 → 새 구간 배열 480. 100초 — `overviewBarCount(null)` 240이지만 `aggregateBars` `min(240, ceil(100))` = 100개, [49] 49.5초 outline·[50] 50.5초 secondary, 호출 100.
  `bars` 분모 회귀면 [50]이 50.5/240×100 ≈ 21.04초, [99]가 ≈ 41.46초로 둘 다 talk → `fill-outline`이라 둘째 테스트가 깨진다(산술 확인, 제품 파일 변형은 하지 않음). 240 테스트는 `values.length === bars`라 분모를 가르지 않고 메모만 검증 — 분모는 100초 테스트가 맡는다.
  검토자 재실행: `waveform-overview.test.tsx` 5 passed(Node 22.24.0, 커버리지 끔). Codex 증거(`.agent-reports/098-T5.md`, gitignore 확인, 전체는 재실행 아님): RED 2 failed([120]·[50]이 `fill-outline opacity-50`), GREEN 2 passed; VERIFY lint·typecheck 통과, vitest 88파일 473건, 커버리지 4종 100%. 첫 STOPPED 기록은 `.agent-reports/098-T5.previous-STOPPED.md`에 보존.
  차단 사항 없음 → T6 진행 가능.

### T6 개요는 마우스 주 버튼이 아니면 누르기·창 끌기를 시작하지 않는다
- 담당: Codex · AC: AC-6
- 테스트: unit — `frontend/src/components/waveform-overview.test.tsx` `it("ignores secondary mouse buttons")`
- 수정 파일: `frontend/src/components/waveform-overview.tsx`
- 메모: contract 3.1절 한 줄. 기대: 바깥·창 위에서 `{pointerType: "mouse", button: 2}`·`button: 1`로 down/move/up → `onSeek`·`onViewChange` 0번, `hasPointerCapture` false;
  같은 좌표 `{pointerType: "mouse", button: 0}`·`{pointerType: "touch", button: 0}` 누르기 → 각각 `onSeek` 정확히 1번(097 동작 유지); `fireEvent.contextMenu(root)` → `true`(막지 않음).
- 커밋: `fix(frontend): seek the overview with the primary button only`
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT — `c130a5a`
- 검토(Claude, 2026-12-23): 범위 `d5f7c26..c130a5a` 커밋 하나·파일 두 개(`waveform-overview.tsx` +1·`waveform-overview.test.tsx` +25, 지운 줄 0), 트레일러 `Task: 098-T6`·`Co-Authored-By: Codex`, `agent_scope.py --range` 통과(exit 0).
  구현이 contract 3.1절 한 줄 그대로: `onPointerDown` 맨 앞(`gesture.current` 확인·`setPointerCapture`·gesture 생성보다 먼저) `if (event.pointerType === "mouse" && event.button !== 0) return;` — 캡처·gesture가 없으니 뒤 move/up/cancel/lostcapture는 `active?.id` 검사에서 빠진다.
  `onContextMenu`·`preventDefault` 없음(네이티브 메뉴 유지), 터치·펜은 `button`과 무관하게 097 경로. T5 `useMemo`·라벨·막대·창·커서·마커·`finish` 0줄 변경, 기존 테스트 5개 본문 0줄 변경.
  테스트 대조: `button` 2·1 × 바깥(180px 제자리)·창(30→66px, 36px라 gesture가 생기면 `onViewChange` 팬이 불려 깨짐) → 각 down 직후 `hasPointerCapture(1)` false, `onSeek`·`onViewChange` 0번; `fireEvent.contextMenu(root)` `true`;
  마우스 `button` 0·터치 `button` 0 누르기 → 각각 `onSeek` 정확히 1번(1800초 = 180/360×3600). 가드를 빼면 첫 우클릭 down에서 캡처 true로 깨진다(Codex RED와 일치).
  검토자 재실행: `waveform-overview.test.tsx` 6 passed(Node 22.24.0, 커버리지 끔 — T5 두 테스트 포함 회귀 없음). Codex 증거(`.agent-reports/098-T6.md`, gitignore 확인, 전체는 재실행 아님): RED 1 failed(우클릭 뒤 캡처 true), GREEN 1 passed; VERIFY lint·typecheck 통과, vitest 88파일 474건, 커버리지 4종 100%.
  범위 메모: AC-6의 상세 쪽(버튼 가드·`[-webkit-touch-callout:none]`)은 T10 몫, 실제 브라우저 확인은 spec-verify 몫.
  차단 사항 없음 → T7 진행 가능.

### T7 상세 막대를 배타 라벨로 칠하고 재생 시각만 바뀌면 다시 계산하지 않는다
- 담당: Codex · AC: AC-5
- 테스트: unit — `frontend/src/components/waveform-detail.test.tsx` `it("colours bars by the exclusive label and memoises them")`
- 수정 파일: `frontend/src/components/waveform-detail.tsx`
- 메모: contract 3.2절 첫 줄(라벨 시각 `start + ((i + 0.5) / values.length) * span`). T5와 같은 `vi.mock`. 입력: 음량 100개, 구간 `[talk 0–100, singing 50–100]`, 끝 100, 보기 `{0, 100}`, 폭 `null`(막대 100).
  기대: rect 100개, rect[49] `fill-outline`, [50] `fill-secondary`; 호출 100 → `currentTime` 바꿔도 100 → 보기 `{0, 50}`으로 재렌더 뒤 150(rect 50개, 모두 `fill-outline` — 가운데 0.5~49.5초)
  → 0이 아닌 시작 보기 `{25, 50}`으로 재렌더 뒤 200(rect 50개, [24] `fill-outline`(49.5초), [25] `fill-secondary`(50.5초) — `start`를 빼먹으면 [25]가 outline이라 깨져야 한다).
- 커밋: `feat(frontend): colour the detail by the exclusive label`
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT — `c76869d`
- 검토(Claude, 2026-12-23): 범위 `77d798d..c76869d` 커밋 하나·파일 두 개(`waveform-detail.tsx` +9/−4·`waveform-detail.test.tsx` +50/−1 — 지운 1줄은 vitest import에 `beforeEach` 추가), 트레일러 `Task: 098-T7`·`Co-Authored-By: Codex`, `agent_scope.py --range` 통과(exit 0).
  구현이 contract 3.2절 첫 줄 그대로: `useMemo(…, [loudness, segments, start, span, bars])` 안에서 `aggregateBars` 뒤 라벨 시각 `start + ((i + 0.5) / values.length) * span` — 분모는 실제 반환 막대 수 `values.length`, `start` 포함.
  의존성이 원시값 `start`·`span`이라 부모가 `view` 객체를 새로 만들어도 재계산하지 않는다(테스트가 매 렌더 새 객체로 확인). 호버 `labelAt`은 T8 몫이라 남김, 포인터·키·말풍선·`aria-valuetext` 0줄 변경, 기존 테스트 5개 본문 0줄 변경.
  테스트 대조: `vi.mock`이 실제 `exclusiveLabelAt`을 감싸고 `beforeEach` `mockClear`. 보기 `{0,100}` rect 100개·[49] outline·[50] secondary·호출 100 → `currentTime` 30→31 재렌더 100(메모) → `{0,50}` rect 50개 모두 outline·150 → `{25,50}` rect 50개·[24] outline(49.5초)·[25] secondary(50.5초)·200.
  0이 아닌 시작 회귀: `start`를 빼면 [25]가 25.5초 → talk만 → outline이라 마지막 단언이 깨진다(분모를 `bars`로 써도 여기선 `values.length === bars`라 같은 값 — contract 3.2절 설명대로 개요와 식을 맞춘 것).
  검토자 재실행: `waveform-detail.test.tsx` 6 passed(Node 22.24.0, 커버리지 끔). Codex 증거(`.agent-reports/098-T7.md`, gitignore 확인, 전체는 재실행 아님): RED 1 failed(rect[50] `fill-outline opacity-50`), GREEN 1 passed; VERIFY lint·typecheck 통과, vitest 88파일 475건, 커버리지 4종 100%(구문 1651·분기 1446·함수 470·줄 1433).
  범위 메모: 실제 브라우저 색 확인은 spec-verify 몫.
  차단 사항 없음 → T8 진행 가능.

### T8 상세 호버 말풍선에 겹친 라벨 전부를 보이고 파형 안에 붙인다
- 담당: Codex · AC: AC-7
- 테스트: unit — `frontend/src/components/waveform-detail.test.tsx` `it("lists overlapping labels in the hover tooltip")`
- 수정 파일: `frontend/src/components/waveform-detail.tsx`
- 메모: contract 3.2절 호버. 입력: `setup()` 뒤 구간 `[singing 1200–1500, talk 1300–1400]`, 음량 1800개 60, 보기 `{1200, 600}`, `currentTime` `null`. 기대: x 150(1350초) → "22:30 · 완곡 가창 + 대화/소통 · 음량 60",
  left 25·`translate-x-0`·`TOOLTIP` 클래스 전부·`bg-surface-container-highest`·`text-on-surface`; x 300 → "25:00 · 미분류 · 음량 60"·left 50·`-translate-x-1/2`; x 590 → left 98.333·`-translate-x-full`.
  기존 `shows the time, label and raw loudness on hover`는 그대로 통과해야 한다(6절).
- 커밋: `feat(frontend): list overlapping labels in the detail tooltip`
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT — `a494764`
- 검토(Claude, 2026-12-23): 범위 `e05a05d..a494764` 커밋 하나·파일 두 개(`waveform-detail.tsx` +11/−7·`waveform-detail.test.tsx` +22, 지운 줄 0), 트레일러 `Task: 098-T8`·`Co-Authored-By: Codex`, `agent_scope.py --range` 통과(exit 0).
  구현이 contract 3.2절 호버 그대로: `labelAt`·`SEGMENT_LEGEND` import 제거, `describe = (t) => describeLabels(labelsAt(segments, t))`, `anchor = tooltipAnchor(hover.x)`,
  className `${TOOLTIP} ${TOOLTIP_ALIGN[anchor.align]} bg-surface-container-highest text-on-surface`·`left ${anchor.left}%`(옛 5~95 clamp·`whitespace-nowrap` 제거), 글자 `시각 · describe · 음량`(음량은 원시 `loudness[floor(t)]` 그대로).
  미리보기 말풍선·`aria-valuetext`·포인터·키 0줄 변경(T9·T10 몫), T7 `useMemo` 0줄 변경. 겹침 순서는 `labelsAt`의 `EXCLUSIVE_PRIORITY` 순(singing → talk).
  테스트 대조: `setup()` 뒤 구간 `[singing 1200–1500, talk 1300–1400]`·`currentTime null`·보기 `{1200,600}`·음량 1800개 60 → x 150 "22:30 · 완곡 가창 + 대화/소통 · 음량 60"·left 25·`translate-x-0`;
  x 300 "25:00 · 미분류 · 음량 60"·left 50·`-translate-x-1/2`; x 590 "29:50 · 미분류 · 음량 60"·left 98.333·`-translate-x-full`; 세 좌표 모두 `TOOLTIP` 클래스 전부·`bg-surface-container-highest`·`text-on-surface`.
  기존 `shows the time, label and raw loudness on hover` 본문 0줄 변경·통과(0.25 → left 25, "07:30 · 완곡 가창 · 음량 72"·"07:32 · 미분류 · 음량 0" 그대로).
  비차단 관찰: 렌더 조건 `hover && anchor`의 `anchor`는 `hover`와 동치라 군더더기(타입 좁히기용) — 동작·커버리지 영향 없음, 그대로 둔다.
  검토자 재실행: `waveform-detail.test.tsx` 7 passed(Node 22.24.0, 커버리지 끔). Codex 증거(`.agent-reports/098-T8.md`, gitignore 확인, 전체는 재실행 아님): RED 1 failed(x 150 글자 없음), GREEN 1 passed; VERIFY lint·typecheck 통과, vitest 88파일 476건, 커버리지 4종 100%.
  범위 메모: 실제 브라우저 말풍선 넘침 확인은 spec-verify 몫.
  차단 사항 없음 → T9 진행 가능.

### T9 상세 미리보기 말풍선과 값 글자에 미리보기 위치의 라벨을 붙인다
- 담당: Codex · AC: AC-8
- 테스트: unit — `frontend/src/components/waveform-detail.test.tsx` `it("names the labels at the preview for touch and keyboard")`
- 수정 파일: `frontend/src/components/waveform-detail.tsx`
- 메모: contract 3.2절 미리보기·`aria-valuetext`. T8 입력으로: 끌기 x 150 → 말풍선 "22:30 · 완곡 가창 + 대화/소통"(음량 글자 없음)·`bg-secondary`·`tabular-nums`·`text-on-secondary`·`translate-x-0`·left 25,
  `aria-valuetext` 같은 글자; 취소 뒤 `currentTime` 1350으로 재렌더하고 → 한 번(1355초) → 말풍선·`aria-valuetext` "22:35 · 완곡 가창 + 대화/소통"; Escape 뒤
  `aria-valuetext` "22:30 · 완곡 가창 + 대화/소통"(현재 위치). contract 6절 두 줄(`:46` "25:00 · 미분류", `:98` "17:50 · 미분류")을 이 태스크에서 고친다.
- 커밋: `feat(frontend): name the labels at the detail preview`
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT — `747744a`
- 검토(Claude, 2026-12-23): 범위 `454d0c6..747744a` 커밋 하나·두 파일(`waveform-detail.tsx` +7/−5·`waveform-detail.test.tsx` +34/−2), 트레일러 `Task: 098-T9`·`Co-Authored-By: Codex`, `agent_scope.py --range` 통과(exit 0).
  구현이 contract 3.2절과 같음: `valueText = ${시각(value)} · ${describe(value)}`(`value = preview ?? currentTime ?? start` 그대로)를 `aria-valuetext`와 미리보기 말풍선이 함께 쓴다(음량 글자 없음).
  미리보기 앵커 `tooltipAnchor((preview − start) / span)`, 클래스 `${TOOLTIP} ${TOOLTIP_ALIGN[align]} bg-secondary tabular-nums text-on-secondary`, `left = ${anchor.left}%`; `preview-cursor`는 `pct(preview)` 그대로.
  호버 말풍선(T8)·포인터·키 처리·`useMemo` 0줄 변경, `onPointerDown` 버튼 거르기·`[-webkit-touch-callout:none]`은 아직 없음(T10 몫).
  테스트 대조: 터치 down x 100 → move x 150 → 말풍선·`aria-valuetext` "22:30 · 완곡 가창 + 대화/소통"·`TOOLTIP`·`bg-secondary`·`tabular-nums`·`text-on-secondary`·`translate-x-0`·left 25;
  취소 뒤 "20:00 · 완곡 가창"(보기 시작); `currentTime` 1350 재렌더 → → 한 번 "22:35 · 완곡 가창 + 대화/소통"(말풍선=루트 글자·`aria-valuetext`); Escape → "22:30 · 완곡 가창 + 대화/소통"·`preview-cursor` 없음·`onSeek` 0번.
  기존 기대 변경은 contract 6절 두 줄뿐(`previews while dragging…` "25:00 · 미분류", `moves the preview with keys…` "17:50 · 미분류"); 호버 두 테스트(`lists overlapping labels…`·`shows the time, label and raw loudness…`) 본문 0줄 변경·통과.
  검토자 재실행: `waveform-detail.test.tsx`·`waveform.test.ts` 20 passed(Node 22.24.0, 커버리지 끔). Codex 증거(`.agent-reports/098-T9.md`, gitignore 확인, 전체는 재실행 아님): RED 1 failed("22:30"만), GREEN 1 passed; VERIFY lint·typecheck 통과, vitest 88파일 477건, 커버리지 4종 100%.
  비차단 관찰: contract 6절 표의 줄 참조 `:46`·`:98`은 지금 파일에서 `it` 시작 `:79`·`:140`(바뀐 줄 `:96`·`:148`)이라 낡았다 — 테스트 이름으로 찾을 수 있어 그대로 둔다.
  차단 사항 없음 → T10 진행 가능.

### T10 상세는 마우스 주 버튼이 아니면 미리보기를 시작하지 않고 길게 누르기 메뉴를 줄인다
- 담당: Codex · AC: AC-6
- 테스트: unit — `frontend/src/components/waveform-detail.test.tsx` `it("ignores secondary mouse buttons and keeps touch drags")`
- 수정 파일: `frontend/src/components/waveform-detail.tsx`
- 메모: contract 3.2절 마지막 두 줄. 기대: `{pointerType: "mouse", button: 2}`·`button: 1` down/move/up → `onSeek` 0번·`preview-cursor` 없음·캡처 없음; `{pointerType: "touch", button: 0}` down→move→up → `onSeek` 정확히 1번;
  `fireEvent.contextMenu(root)` → `true`; 루트 클래스에 `[-webkit-touch-callout:none]`(onSeek 없는 재렌더에서도).
- 커밋: `fix(frontend): scrub the detail with the primary button only`
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT — `8d29609`
- 검토(Claude, 2026-12-23): 범위 `367da6e..8d29609` 커밋 하나·두 파일(`waveform-detail.tsx` +2/−1·`waveform-detail.test.tsx` +31, 삭제 0줄), 트레일러 `Task: 098-T10`·`Co-Authored-By: Codex`, `agent_scope.py --range` 통과(exit 0).
  구현이 contract 3.2절 마지막 두 줄 그대로: `onPointerDown`에서 `setHover(null)` 다음·`onSeek`/캡처 검사 앞에 `pointerType === "mouse" && button !== 0`이면 반환 — 캡처·`pointer.current`·미리보기가 시작되지 않아
  뒤따르는 move/up/cancel/lost-capture는 `pointer.current === null`이라 `onSeek`·미리보기 없이 지나간다(T6 개요 가드와 같은 식). 루트 클래스 `[-webkit-touch-callout:none]`가 `select-none` 바로 뒤·onSeek 조건 밖, `onContextMenu`·`preventDefault` 0건.
  T7 `useMemo`·T8 호버 말풍선·T9 미리보기 말풍선·`aria-valuetext`·키 처리 0줄 변경, 기존 `it` 본문 0줄 변경.
  테스트 대조: 마우스 `button` 2·1 각각 down/move/up → `preview-cursor` 없음(down·move 뒤)·`setPointerCapture` 0번·`onSeek`·`onViewChange` 0번; `fireEvent.contextMenu(root)` → `true`(기본 동작 안 막음);
  `touch`·마우스 `button` 0 down x 100 → move x 300(`onSeek` 0번) → up x 400 → `onSeek` 정확히 1번(1600초) 각각; `onSeek` 없이 재렌더(`props`에 `onSeek` 없음) 뒤에도 루트에 `[-webkit-touch-callout:none]`.
  비차단 관찰: jsdom `pointermove`의 `buttons`가 0이라 보조 버튼 이동 중 호버 말풍선이 생기는 경로를 테스트가 지나가지만, 실제 브라우저는 `buttons` 2·4라 호버도 생기지 않는다 — 기대 범위 밖, 실제 확인은 T14(오른쪽 클릭 `seekTo` 0개)·T15 몫.
  검토자 재실행: `waveform-detail.test.tsx`·`waveform-overview.test.tsx`·`waveform.test.ts` 27 passed(Node 22.24.0, 커버리지 끔). Codex 증거(`.agent-reports/098-T10.md`, gitignore 확인, 전체는 재실행 아님): RED 1 failed(오른쪽 버튼 down 뒤 `preview-cursor` 생김), GREEN 1 passed; VERIFY lint·typecheck 통과, vitest 88파일 478건, 커버리지 4종 100%(구문 1657·분기 1451·함수 471·줄 1437).
  범위 메모: 실제 기기 길게 누르기 메뉴·네이티브 오른쪽 클릭 메뉴 확인은 spec-verify 몫. 이로써 AC-6(개요 T6·상세 T10) 단위 범위 완료.
  차단 사항 없음 → T11 진행 가능.

### T11 음량 경로에 분류 띠와 미분류 범례를 더한다
- 담당: Codex · AC: AC-9
- 테스트: unit — `frontend/src/components/segment-timeline.test.tsx` `it("shows segment lanes and the unclassified legend with loudness")`
- 수정 파일: `frontend/src/components/segment-timeline.tsx`
- 메모: contract 4절 첫 줄(`durationSeconds` 전달)·4.1절. 기대: `segment-lanes`가 `waveform-overview` 다음·`waveform-detail` 앞 형제 순서, 4.1절 표 두 상태, 범례 5개 마지막 "미분류"·점 클래스;
  같은 테스트에서 `loudness={null}` 재렌더 → 범례 4개·`segment-lanes` 없음. 비율 칸은 이 태스크에서 바꾸지 않는다(T12).
- 커밋: `feat(frontend): show segment lanes under the overview`
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT — `df0efc9`
- 검토(Claude, 2026-12-23): 범위 `7509eac..df0efc9` 커밋 하나·두 파일(`segment-timeline.tsx` +17/−4·`segment-timeline.test.tsx` +39, 기존 `it` 본문 0줄 변경), 트레일러 `Task: 098-T11`·`Co-Authored-By: Codex`, `agent_scope.py --range` 통과(exit 0).
  contract 4절 첫 줄: `TimelineProps`에 `durationSeconds`를 더하고 공통 `props`로 `SegmentWaveforms`·`SegmentBlocks` 두 경로에 넘긴다(외부 `Props` 불변, 아직 쓰는 곳 없음 — T12 몫). 4.1절: 본문 순서 `WaveformOverview` → `SegmentLanes(from=view.start, to=view.start+view.span)` → `WaveformDetail` → 안내 p,
  `SegmentCard`에 `unclassifiedLegend`(음량 경로만) → 범례 맨 뒤 `li` "미분류"·점 `size-2.5 shrink-0 rounded-full bg-outline-variant`(다른 항목과 같은 클래스). 칸 막대 경로는 범례 4개 그대로.
  T4 비차단 관찰(`to === from`) 해소: `SegmentTimeline`이 `end <= 0`이면 `null`을 돌려주므로 `end > 0`; `view.span`은 `defaultSpan(end)`(600 또는 `end`)·`detailSpans(end)` 원소(`DETAIL_SPANS` 중 `< end` 양수 + `end`)뿐이라 언제나 양수 → `to − from = view.span > 0`.
  비율 칸 불변: `SegmentCard`는 여전히 `segmentShares`·`dl`·문구 0줄 변경(T12 몫). `labelAt`·`segmentShares` import 그대로(T12·T13에서 제거).
  테스트 대조: `segment-lanes`의 앞 형제 `waveform-overview`, 뒤 형제 `waveform-detail`의 부모(상세 루트 래퍼); 처음(보기 0–600) `data-lane` singing·humming·bgm·talk, singing (0, 100)만; `currentTime` 1000 → 따라가기 `1000 − 0.1×600` = 940 → 보기 940–1540에서 humming (0, 10)·bgm (10, 33.333)만 — 4.1절 표 두 상태 그대로.
  범례 5개 글자·점 클래스, `loudness={null}` 재렌더 → 범례 4개·`segment-lanes` 없음.
  검토자 재실행: `segment-timeline.test.tsx`·`segment-lanes.test.tsx`·`waveform.test.ts` 28 passed(Node 22.24.0, 커버리지 끔). Codex 증거(`.agent-reports/098-T11.md`, gitignore 확인, 전체는 재실행 아님): RED 1 failed(`segment-lanes` 없음), GREEN 1 passed; VERIFY lint·typecheck 통과, vitest 88파일 479건, 커버리지 4종 100%(구문 1657·분기 1453·함수 471·줄 1437).
  범위 메모: 실제 화면 높이·색 대조는 T15 몫. 이로써 AC-9 단위 범위 완료.
  차단 사항 없음 → T12 진행 가능.

### T12 비율 칸을 영상 길이 기준 배타 시간과 미분류로 보이고 길이가 없으면 대시를 보인다
- 담당: Codex · AC: AC-10
- 테스트: unit — `frontend/src/components/segment-timeline.test.tsx` `it("shows shares of the video length with unclassified time")`, `it("shows the measured shares")`(기존, 6절대로 고침)
- 수정 파일: `frontend/src/components/segment-timeline.tsx`
- 메모: contract 4.2절. 새 테스트는 4.2절 표 5행 전부(칸 글자·열 클래스·문구·미분류 칸 점 클래스). `segmentShares` import 제거.
- 커밋: `feat(frontend): measure segment shares against the video length`
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT — `54b58b3`
- 검토(Claude, 2026-12-23): 범위 `cb92049..54b58b3` 커밋 하나·두 파일(`segment-timeline.tsx` +29/−12·`segment-timeline.test.tsx` +37/−3), 트레일러 `Task: 098-T12`·`Co-Authored-By: Codex`, `agent_scope.py --range` 통과(exit 0).
  `segments.ts`·`segments.test.ts`·B 파일·백엔드 0줄. import에서 `segmentShares` 제거·`percentOf`·`segmentCoverage` 추가(`labelAt`은 T13에서 제거, `EXCLUSIVE_PRIORITY`·`labelsAt`도 T13 몫).
  contract 4.2절 그대로: `SegmentCard` props에 `durationSeconds`(두 경로 모두 원래 값 전달)·`unclassifiedLegend: boolean`(필수로 바꾸고 칸 막대 경로는 `false` 명시), `coverage = useMemo(segmentCoverage(segments, durationSeconds), [segments, durationSeconds])`,
  `unclassified = coverage !== null && unclassifiedSeconds > 1e-9`, 열 `sm:grid-cols-5`/`4`, 네 칸 dd `coverage === null ? "—" : percentOf(배타초, 길이)%`(순서·클래스 불변), 다섯째 칸 점 `size-2 shrink-0 rounded-full bg-outline-variant` + "미분류", 하단 문구 두 갈래(클래스 불변). 5절 문구 글자 그대로(— U+2014).
  배타 시간 기준: 분모가 영상 길이(`coverage.durationSeconds`)이고 분자는 배타초 — 겹침 이중 계산 없음, 합 100 보정 없음(4.2절 메모대로).
  테스트 대조: 새 `it` 이름 그대로, 4.2절 표 5행 전부(칸 글자·열 클래스·문구·5칸일 때 미분류 점 클래스). F1 픽스처가 103 contract 4절 8행과 글자 그대로(배타 22.4·0·1·0.5·미분류 1.5 → 88·0·4·2·6%).
  4행(가창 0–3599.9·D 3600) 미분류 0.1초 > 1e-9라 "미분류0%" 칸이 보인다 — AC-10 "칸 보임" 그대로. 5행 D `null` → "—" 네 칸·4열·결측 문구.
  기존 `shows the measured shares`는 6절 표대로 문구 1곳과 D 2400 재렌더 기대(5칸)만 바뀜 — 재렌더 뒤 `dl > div`를 다시 조회하는 것은 다섯째 칸을 잡기 위한 것이라 기대 변경 범위 안. 그 밖 기존 `it` 0줄.
  폴백 불변: 칸 막대 경로(음량 없음)의 범례 4개·막대·말풍선 0줄 변경, 같은 파일 나머지 기존 테스트 통과.
  검토자 재실행: `segment-timeline.test.tsx`·`segments.test.ts` 27 passed(Node 22.24.0, 커버리지 끔). Codex 증거(`.agent-reports/098-T12.md`·`.verify.log`, gitignore 확인, 전체는 재실행 아님): RED 2 failed(옛 문구), GREEN 2 passed; vitest 88파일 480건(T11 479 + 1), 커버리지 4종 100%(구문 1659·분기 1463·함수 472·줄 1438).
  비차단 관찰: `.verify.log`에는 vitest 출력만 있고 lint·typecheck 원출력은 없다(보고서에 통과로 기록, 첫 typecheck TS2353 수정 경위 포함). 실제 화면 칸 줄 수·카드 높이는 T15 몫. 이로써 AC-10 단위 범위 완료.
  차단 사항 없음 → T13 진행 가능.

### T13 칸 막대 경로에서 겹친 곳 위를 배타 라벨로 두고 말풍선에 겹친 라벨 전부를 보인다
- 담당: Codex · AC: AC-11
- 테스트: unit — `frontend/src/components/segment-timeline.test.tsx` `it("stacks overlapping blocks by priority and lists their labels")`, `it("shows a time and label tooltip on hover")`(기존, 6절대로 고침)
- 수정 파일: `frontend/src/components/segment-timeline.tsx`
- 메모: contract 4.3절. 새 테스트: `[talk 0–600, singing 300–900]`·길이 1200·`loudness={null}` — 칸 span 두 개의 `style.zIndex` "1"·"4"(DOM 순서 그대로), 커서 `z-[5]`, x 150/400(450초) →
  "07:30 · 완곡 가창 + 대화/소통". `labelAt` import 제거 — 이 태스크 뒤 `grep -rn "labelAt\|segmentShares" frontend/src/components` 0건을 보고에 적는다.
- 커밋: `feat(frontend): stack overlapping segment blocks by priority`
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT — `e146863`
- 검토(Claude, 2026-12-23): 범위 `15b4a4d..e146863` 커밋 하나·두 파일(`segment-timeline.tsx` +9/−8·`segment-timeline.test.tsx` +32/−7), 트레일러 `Task: 098-T13`·`Co-Authored-By: Codex`, `agent_scope.py --range` 통과(exit 0).
  `segments.ts`·`segments.test.ts`·B 파일·e2e·백엔드 0줄. import에서 `labelAt` 제거·`EXCLUSIVE_PRIORITY`·`labelsAt`·`describeLabels`·`TOOLTIP`·`TOOLTIP_ALIGN`·`tooltipAnchor` 추가.
  contract 4.3절 그대로: 구간 span `style.zIndex = EXCLUSIVE_PRIORITY.length − indexOf(label)`(singing 4·humming 3·bgm 2·talk 1, `Segment["label"]`이 네 라벨뿐이라 −1 없음), DOM 순서·left·width·opacity·클래스 불변;
  `segment-cursor`에 `z-[5]`(구간 위, 마커 `z-10`·말풍선 `TOOLTIP`의 `z-20` 아래 그대로); 말풍선 `${TOOLTIP} ${TOOLTIP_ALIGN[anchor.align]} bg-surface-container-highest text-on-surface`·left `anchor.left%` — 3.2절 상세 호버와 글자 그대로,
  글자 `시각 · describeLabels(labelsAt(segments, hover.time))`로 겹친 라벨 전부(우선순위 순), "분류 안 됨" 0건. 클릭은 `onClick` 그대로.
  테스트 대조: 새 `it` 이름 그대로 — `[talk 0–600, singing 300–900]`·길이 1200·`loudness={null}`(칸 막대 경로 명시), span 2개 DOM 순서(talk `bg-outline` → singing `bg-secondary`) `zIndex` "1"·"4", 커서 `z-[5]`, x 150/400 → "07:30 · 완곡 가창 + 대화/소통".
  기존 `shows a time and label tooltip on hover`는 6절 표 행 그대로 — "미분류" 4곳, 클래스 `exact` 목록, left 25%(start)·75%(end `-translate-x-full`)·−10 → 0%(start)·410 → 100%(end)·확대 뒤 50%(center). 그 밖 기존 `it` 0줄.
  `grep -rn "labelAt\|segmentShares" frontend/src/components` 0건(검토자 재확인) — T15의 D 삭제 요청 전제 충족.
  검토자 재실행: `segment-timeline.test.tsx`·`waveform.test.ts`·`segments.test.ts` 40 passed(Node 22.24.0, 커버리지 끔). Codex 증거(`.agent-reports/098-T13.md`·`-red`/`-green2`/`-lint-2`/`-typecheck-2`/`-test-2.log`, gitignore 확인, 전체는 재실행 아님):
  RED 2 failed(`zIndex` 빈 값·옛 중앙 고정 클래스), GREEN 2 passed; VERIFY lint·typecheck·test 모두 exit 0, vitest 88파일 481건(T12 480 + 1), 커버리지 4종 100%(구문 1659·분기 1462·함수 472·줄 1438 — 분기 −1은 옛 `labelAt === null` 삼항 제거).
  비차단 관찰: `{hover && anchor && …}`의 `anchor`는 `hover`가 있으면 언제나 객체라 둘째 조건은 타입 좁히기용 — 동작 차이 없음. 실제 화면 겹침 쌓임·말풍선 경계는 T14·T15 몫. 이로써 AC-11 단위 범위 완료.
  차단 사항 없음 → T14는 G1(고정 포트 E2E 슬롯) 배정 뒤 진행 가능.

### T14 겹친 구간 결과 화면을 브라우저에서 끝까지 확인한다
- 담당: Codex · AC: AC-12 · 선행: G1
- 테스트: e2e — `frontend/e2e/segment-overlap.spec.ts` `test("shows overlapping segments, unclassified time and seeks with the primary button")`, `test("shows dashes without a video length")`
- 수정 파일: `frontend/e2e/segment-overlap.spec.ts`(새 테스트 파일만, 제품 코드 0줄)
- 유형: 확인 테스트 — T1~T13이 이미 만든 동작을 브라우저에서 확인하므로 처음부터 통과할 수 있다(AGENTS.md 2절). 처음부터 통과하면 보고서에 `RED N/A — 확인 테스트`.
  처음 실행에서 실패하면 제품 코드·기대를 고치지 않고 실패 원문과 함께 멈춰 보고한다(구현 결함 또는 계약 오류 — Claude가 판단).
- 확인 가드(097-T16·T14 방식): 두 테스트가 통과한 뒤 기대를 하나씩 임시로 바꿔 같은 대상 명령으로 실패를 눈으로 확인하고 되돌린다 —
  ① 첫 테스트의 오른쪽 클릭 뒤 `seekTo` 기대 0 → 1(실패: Received 0) ② 둘째 테스트의 결측 칸 "—" 기대 개수 4 → 3(실패). 되돌린 뒤 `git diff`로 원복을 확인하고 다시 통과시킨다.
  가드 실패 로그 두 개를 보고서에 남긴다. 가드는 커밋에 들어가지 않으며, 커밋된 기대는 contract 8절·AC-12 값 그대로(완화 없음).
- 메모: contract 8절 입력·기대. `segment-waveform.spec.ts`의 준비 코드(완료 작업·가로채기·YouTube 흉내)를 이 파일 안에 복사한다(공용 헬퍼 새로 만들지 않음, 기존 e2e 0줄).
  오른쪽 클릭 `click({ button: "right" })` 뒤 `__ytCalls`의 `seekTo` 0개, 왼쪽 클릭 뒤 정확히 1개. 320×800에서 `document.documentElement.scrollWidth − clientWidth ≤ 0`.
  VERIFY에 대상 `pnpm --dir frontend exec playwright test e2e/segment-overlap.spec.ts`(실제로 돈 테스트 수 2를 보고) 뒤 전체 `pnpm --dir frontend test:e2e`(배정된 포트, 기존 e2e 전부)를 더한다.
- 커밋: `test(frontend): cover overlapping segments end to end`
- [x] RED(N/A — 확인 테스트)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT — `a9c0713`
- 검토(Claude, 2026-12-23): 범위 `de9e89f..a9c0713` 커밋 하나·파일 하나(`frontend/e2e/segment-overlap.spec.ts` 새 파일 +115), 트레일러 `Task: 098-T14`·`Co-Authored-By: Codex`,
  `agent_scope.py --range` 통과(exit 0). 제품 코드·기존 e2e·`segments.ts`·`segments.test.ts`·백엔드 0줄(`e3e7528..HEAD` 기준 `segments*`·`backend` 0건). 공용 헬퍼 새로 만들지 않음(기존 `finishedJob`·`isRecord`만 import).
  contract 8절 대조: 입력 `durationSeconds` 1200/`null`·`loudness` `(i*7)%100` 1200개·구간 네 개 글자 그대로, `/timeline/{id}` 가로채기·YouTube 흉내 `__ytCalls`·실 네트워크 없음.
  AC-12 기대 그대로(완화 없음): 칸 `dl > div` 순서 `완곡 가창 50%·짧은 허밍/후렴 4%·대화/소통 4%·BGM 13%·미분류 29%`, "영상 길이 기준", `[data-lane]` 4개, 상세 폭 75%(450초) 호버 "완곡 가창 + 대화/소통",
  오른쪽 클릭 뒤 `seekTo` 0개 → 왼쪽 클릭 뒤 1개, 320×800 `scrollWidth − clientWidth ≤ 0`; 길이 `null`이면 `dd` "—" 4개와 결측 문구.
  Codex 증거(`.agent-reports/098-T14.md`·`098-T14/*.log`, gitignore 확인, 브라우저는 재실행 아님): 첫 실행 `first.log` 2 passed(처음부터 통과 → RED N/A), 대상 `target.log` "Running 2 tests" 2 passed(ok 1 `:85`·ok 2 `:111`);
  가드 ① `guard1.log` exit 1 — `:101` `toHaveLength(1)` "Expected length: 1 / Received length: 0", ② `guard2.log` exit 1 — `:113` `toHaveCount(3)` "Expected: 3 / Received: 4", 각각 1 failed 1 passed;
  복원 — 커밋된 파일의 `:101` `toHaveLength(0)`·`:113` `toHaveCount(4)` 확인(검토자), `results.txt` restored 두 줄·SHA256 일치 보고.
  VERIFY: lint·typecheck exit 0(원출력 `lint.log`·`typecheck.log`), vitest 88파일 481건, 커버리지 4종 100%(구문 1659·분기 1462·함수 472·줄 1438 — T13과 같음, e2e만 더함), 전체 `test:e2e` 49 passed(새 테스트 29·30번).
  정리: 검토자 확인 3000·8000·8099 LISTENING 0건. 보고대로 `%TEMP%\o98de9e89f`(와 WSL `~/.orca-scratch/o98de9e89f`) 임시 폴더가 남아 있음 — 자동 정책이 재귀 삭제를 막아서, 저장소 밖이라 비차단.
  비차단 관찰: 오른쪽 클릭 단언은 즉시 읽기(`expect(await seeks())`)라 비동기 seek는 못 잡지만 클릭 경로가 동기라 충분; 왼쪽 클릭 `expect.poll(...).toHaveLength(1)`은 1이 되는 순간 통과해 뒤늦은 두 번째 호출은 못 잡는다 — T15 화면 확인에서 함께 본다.
  이로써 AC-12 완료. 차단 사항 없음 → T15(Claude 화면 대조·비용 측정·spec-verify) 진행 가능.

### T15 화면 대조·비용 측정·spec-verify
- 담당: Claude · AC: AC-13, AC-14 · 선행: T14
- 메모: contract 9절 행렬·측정. 기준 빌드 `e3e7528`과 T14 뒤 빌드를 같은 입력으로 찍어 `.agent-reports/098-T15/`에 쌍으로 둔다(gitignore). 합성 Dev 규모 입력은 고정 시드 스크립트로
  `.agent-reports/098-T15-prep/`에 만든다(실데이터·Dev 접속 없음). 전체 test-pipeline(프런트) 실행, AC-14 diff 검토(`segments.ts`·백엔드 0줄, `agent_scope.py --range`),
  `labelAt`·`segmentShares` 컴포넌트 import 0건 확인 뒤 HANDOFF에 D 삭제 요청을 적는다. 결과는 spec.md "검증 기록".
- [x] 화면 대조  - [x] 비용 측정  - [x] spec-verify — 2026-12-23, spec.md "검증 기록"
- 결과(Claude): 프런트 파이프라인 lint·typecheck 0, vitest 88파일 481건·커버리지 4종 100%, build 0, Playwright 49 passed. 화면 쌍 96측정(8폭 × 라이트·다크 × 입력 3 × 빌드 2, `next build --webpack` 쌍):
  이후 가로 넘침 0px·말풍선 144/144 카드 안·콘솔 오류 0. 상호작용은 각 동작 뒤 1.5초 기다린 수로 늦은 중복까지 확인(T14 비차단 관찰 해소): Enter·왼쪽 클릭·끌기·개요 각 1번, 오른쪽·가운데 0번.
  비용 30초 긴 작업 0건, 커밋 p95 8.9ms → D 칸 목록 export 요청 안 함. AC-14 범위 diff 7절 안, `agent_scope.py --range` 통과, 컴포넌트 `labelAt`·`segmentShares` 0건 → HANDOFF에 D 삭제 요청.
  확인 못 함: 터치 길게 누르기 0번 — 흉내는 `pointercancel`이 없어 R8대로 놓을 때 1번 이동(기준도 같음), contract에 길게 누르기 규칙 없음. 비차단 관찰: 라이트 BGM 띠·막대 대비가 낮다(카드 대비 1.48:1, BGM↔미분류 1.16:1).
- **정정(재개, 2026-12-23):** 길게 누르기 1번은 "확인 못 함"이 아니라 **AC-13 미충족**이다(AC-13·contract 9절 = 0번, 기준과 같아도 면제 아님). spec-verify 통과 철회, 상태 In Progress. → T16~T19.

## 재개 — 터치·펜 길게 누르기 (T16~T19)

공통(위 공통 규칙 그대로 + 아래)
- 규칙 원본: contract 3.3절, spec R8·AC-15·AC-16. 값·이름은 그대로 복사(`LONG_PRESS_MS` 500, `TAP_SLOP_PX` 4).
- 시간은 **가짜 타이머만**: 새 단위 테스트는 `vi.useFakeTimers()`로 시작하고 `vi.advanceTimersByTime(...)`으로 흘리며 끝에 `vi.useRealTimers()`(같은 파일 `afterEach`에 더해도 됨).
  실시간 대기(`await` 지연)·`event.timeStamp` 조작 금지.
- **기존 테스트 0줄 변경**(contract 6절 표에 새 행 없음). 기존 터치·펜 테스트(`ignores secondary mouse buttons and keeps touch drags`, `names the labels at the preview for touch and keyboard`,
  개요 `ignores secondary mouse buttons`·`seeks once on a press…`·`ignores a cancelled pointer`)가 깨지면 구현을 고치거나 멈춘다 — 기대를 고치지 않는다.
- 상세 setup 좌표: 폭 600·보기 1200–1800이라 x → `1200 + x`초(x 100 → 1300). 개요 `setupPointer`: x 180 → `onSeek(1800)`·`onViewChange(1500, true)`.

### T16 상세에서 터치·펜 길게 누르기는 이동하지 않는다
- 담당: Codex · AC: AC-15(상세 절반)
- 테스트: unit — `frontend/src/components/waveform-detail.test.tsx` `it("keeps a touch long press from seeking")`
- 수정 파일: `frontend/src/lib/waveform.ts`(상수 두 개 export만), `frontend/src/components/waveform-detail.tsx`
- 메모: contract 3.3절 "상세". 테스트 순서(같은 `setup()` 하나, 가짜 타이머):
  ① `"touch"`·`"pen"` 각각: x 100 누름 → `advanceTimersByTime(LONG_PRESS_MS)` → `preview-cursor` 있음·`aria-valuetext` "21:40 · 미분류"(누르는 동안 미리보기) → x 103 이동(3px) → x 103 놓음 →
  `onSeek`·`onViewChange` 0번, `preview-cursor` 없음, `root.hasPointerCapture(1)` false, `vi.getTimerCount()` 0.
  ② 경계: `"touch"` x 100 누름 → `advanceTimersByTime(LONG_PRESS_MS − 1)` → 놓음 → `onSeek` 정확히 한 번 1300.
  ③ 느린 끌기: `"touch"` x 100 누름 → `advanceTimersByTime(LONG_PRESS_MS + 200)` → x 300 이동 → x 400 놓음 → 한 번 1600.
  ④ 갔다 돌아옴: `"touch"` x 100 누름 → x 105 이동(5px > 4) → x 100 이동 → `advanceTimersByTime(LONG_PRESS_MS)` → x 100 놓음 → 한 번 1300.
  ⑤ 마우스 주 버튼: `{ pointerType: "mouse", button: 0 }` x 100 누름 → `advanceTimersByTime(LONG_PRESS_MS)` → 놓음 → 한 번 1300.
  ⑥ 길게 누른 뒤 다음 짧은 탭(`"touch"`, 타이머 안 흘림)은 한 번 이동(상태 초기화). 각 단계 사이 `onSeek.mockClear()`.
  RED 예상: ①에서 `onSeek` 1번 호출로 실패(지금은 길이와 무관하게 놓으면 이동).
- 커밋: `fix(frontend): keep a touch long press on the detail from seeking`
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT — `3cc6435`
- 검토(Claude, 2026-12-23): 범위 `f91f40f..3cc6435` 커밋 하나·파일 셋(`waveform.ts` +2 상수만, `waveform-detail.tsx`, `waveform-detail.test.tsx` 새 `it` 하나 + import 한 줄), 트레일러 `Task: 098-T16`·`Co-Authored-By: Codex`,
  `agent_scope.py --range f91f40f..HEAD`·`4b3c975..HEAD` 각 exit 0. 기존 테스트 본문 0줄 변경, `segments*`·개요·백엔드·락파일 0줄.
  contract 3.3 대조: `LONG_PRESS_MS` 500·`TAP_SLOP_PX` 4 그대로; 타이머는 `"touch"`·`"pen"`만(마우스·빈 문자열 없음), gesture 객체 `held`만 바꾸고 `setState` 없음; `moved ||= |Δx| > TAP_SLOP_PX`(한 번 참이면 유지);
  `finish`(up·cancel·lostcapture)에서 ref 비움·`clearTimeout`·미리보기 지움·캡처 해제 뒤 `pointerup && !(held && !moved)`일 때만 `onSeek`. 누르는 동안 미리보기 갱신 그대로.
  테스트(가짜 타이머, `setup()` 하나, `finally`에서 `useRealTimers`): ① touch·pen 500ms → 미리보기·"21:40 · 미분류" → 3px 놓음 0번 ② 499ms 1300 한 번 ③ 700ms 뒤 끌기 1600 한 번 ④ 5px 갔다 돌아옴 1300 한 번
  ⑤ 마우스 타이머 0개·1300 한 번 ⑥ 길게 누른 뒤(정확히 4px 이동 — 허용 폭 경계까지 더 봄) 0번, 다음 짧은 탭 1300 한 번; 더해 cancel·lostcapture 0번. 매 단계 `onViewChange` 0번·미리보기 없음·캡처 해제·`getTimerCount()` 0.
  Codex 증거: `098-T16-lint.log`·`typecheck.log` 원출력(오류 없음), `test.log` 88파일 482건(T15 481 + 1)·커버리지 4종 100%(구문 1670·분기 1472·함수 473·줄 1448). 검토자 재실행: 대상 파일 10 passed(`.agent-reports/098-T16-review/focused.log`).
  비차단 관찰: RED 원출력 로그가 없다(보고서 서술 "500ms로 onSeek(1303) 1회 실패"만) — 구현 전 코드는 놓으면 언제나 이동했으므로 ① 실패는 자명. 언마운트 뒤 남는 타이머는 contract대로 버려진 객체만 바꿈.
  이로써 AC-15 상세 절반 완료. 차단 사항 없음 → T17(개요, 상수 재사용) 진행 가능.

### T17 개요에서 터치·펜 길게 누르기는 이동하지 않는다
- 담당: Codex · AC: AC-15(개요 절반) · 선행: T16(상수)
- 테스트: unit — `frontend/src/components/waveform-overview.test.tsx` `it("keeps a touch long press from seeking")`
- 수정 파일: `frontend/src/components/waveform-overview.tsx`
- 메모: contract 3.3절 "개요"(리터럴 `4` 두 곳 → `TAP_SLOP_PX`, 값 불변). 테스트(가짜 타이머, `setupPointer()` 하나):
  ① `"touch"`·`"pen"` 각각 창 밖 x 180 누름 → `advanceTimersByTime(LONG_PRESS_MS)` → x 182 놓음 → `onSeek`·`onViewChange` 0번, 캡처 해제, `vi.getTimerCount()` 0.
  ② 경계 `LONG_PRESS_MS − 1` → x 180 놓음 → `onSeek(1800)`·`onViewChange(1500, true)` 각 한 번.
  ③ 마우스 주 버튼 `LONG_PRESS_MS` 누른 뒤 놓음 → 한 번 1800.
  ④ 창(`detail`) x 30 `"touch"` 누름 → `advanceTimersByTime(LONG_PRESS_MS)` → x 66 이동 → `onViewChange` 정확히 `(360, false)` 한 번, 놓은 뒤 `onSeek` 0번(지금과 같음), `vi.getTimerCount()` 0(창 누름은 타이머 없음).
  RED 예상: ①에서 `onSeek(1800)` 호출로 실패.
- 커밋: `fix(frontend): keep a touch long press on the overview from seeking`
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT — `5ac95d5`
- 검토(Claude, 2026-12-23): 범위 `208c791..5ac95d5` 커밋 하나·파일 둘(`waveform-overview.tsx`, `waveform-overview.test.tsx` 새 `it` 하나 + import 한 줄), 트레일러 `Task: 098-T17`·`Co-Authored-By: Codex`,
  `agent_scope.py --range 208c791..HEAD` exit 0. 기존 테스트 본문 0줄 삭제, `waveform.ts`·상세·`segments*`·백엔드·락파일 0줄.
  contract 3.3 대조: T16 상수 `LONG_PRESS_MS`·`TAP_SLOP_PX` import, 리터럴 `4` 두 곳(`onPointerMove`·`finish`) → `TAP_SLOP_PX`(값 불변); `Gesture` 타입에 `held`·`timer`;
  타이머는 `"touch"`·`"pen"`이고 창 밖 누름(`start === null`)일 때만, gesture 객체 `held`만 바꾸고 `setState` 없음; 이미 gesture가 있으면 `pointerdown`이 먼저 돌아가 고아 타이머 없음;
  `finish`(up·cancel·lostcapture)에서 ref 비움 뒤 늘 `clearTimeout`·캡처 해제, 이동 안 함 조건에 `|| active.held`. 창 끌기·마커·`onViewChange(…, true)` 그대로.
  테스트(가짜 타이머, `setupPointer()` 하나, `finally`에서 `useRealTimers`): ① touch·pen 각각 x 180 누름 500ms → x 182(허용 폭 안) 놓음 0번·캡처 해제·타이머 0 ② 같은 루프에서 499ms → `onSeek(1800)`·`onViewChange(1500, true)` 한 번(길게 누른 뒤 짧은 탭 초기화도 겸함)
  ③ 마우스 타이머 0개·500ms 뒤 1800 한 번 ④ 창 x 30 touch → 타이머 0·500ms 뒤 x 66 끌기 `(360, false)` 한 번·`onSeek` 0번 ⑤ cancel·lostcapture 각각 타이머 1 → 0·캡처 해제·0번.
  Codex 증거: `098-T17-RED.log` 원출력(touch 500ms에서 `onSeek(1820)` 1회 — x 182 놓음이라 메모의 1800과 다름, 실패 이유는 예상대로), `attempt1.log`(첫 구현 뒤 ④의 `onViewChange` 기록을 ⑤ 전에 비우지 않은 테스트 쪽 실수 — 제품 코드 무관, `mockClear` 추가로 해결),
  `GREEN.log` 1 passed; `lint.log`·`typecheck.log` 오류 없음, `test.log` 88파일 483건(T16 482 + 1)·커버리지 4종 100%(구문 1676·분기 1480·함수 474·줄 1452). 검토자 재실행: 대상 파일 7 passed(`.agent-reports/098-T17-review/focused.log`).
  비차단 관찰: 길게 누르는 중 `pointermove` ≤ 4px를 거친 경우는 따로 없음(놓는 좌표 2px 차이로 `finish`의 허용 폭만 봄 — `onPointerMove`의 `moved` 경로는 097 기존 테스트가 덮음). `pointerType` 빈 문자열은 코드상 타이머 없음(시험 없음, 마우스와 같은 경로).
  이로써 AC-15(상세·개요) 단위 완료. 차단 사항 없음 → T18은 계획대로 총괄의 **G2**(고정 포트 E2E 슬롯) 배정 뒤에만 진행.

### T18 브라우저에서 터치 탭·길게 누르기·느린 끌기를 확인한다
- 담당: Codex · AC: AC-16 · 선행: T17, 고정 포트 E2E 슬롯(G1과 같은 방식 — 총괄 배정 없으면 멈춤)
- 테스트: e2e — `frontend/e2e/segment-overlap.spec.ts` `test("tells a touch long press from a tap and a drag")`(098 새 파일에 테스트 하나 추가, 기존 두 테스트 0줄)
- 수정 파일: `frontend/e2e/segment-overlap.spec.ts`(제품 코드 0줄)
- 유형: 확인 테스트(T16·T17 뒤라 처음부터 통과 가능 → `RED N/A — 확인 테스트`). 처음 실행에서 실패하면 기대·제품 코드를 고치지 않고 원문과 멈춘다.
- 메모: 같은 파일의 `showOverlap(page, 1200)` 재사용. 375×800·`hasTouch: true`·`isMobile: true` 문맥은 `test.use({ viewport: { width: 375, height: 800 }, hasTouch: true, isMobile: true })`를 이 테스트만 감싼
  `test.describe` 안에 둔다. 터치는 `page.context().newCDPSession(page)`의 `Input.dispatchTouchEvent`(touchStart/touchMove/touchEnd, 요소 `boundingBox` 좌표).
  각 동작 뒤 `page.waitForTimeout(1500)`으로 늦은 중복을 기다리고 `__ytCalls`의 `seekTo` 개수 차이를 단언한다(브라우저 쪽은 실시간 — 결정적 경계는 T16·T17 단위가 맡고, 여기는 문턱 500ms 양쪽 400ms 넘는 여유):
  상세 x 50% 짧은 탭(touchStart 바로 touchEnd) **정확히 1**; 상세 x 50% `waitForTimeout(900)` 길게 누르기 **0**; 개요 창 밖(x 5%) 900ms 길게 누르기 **0**;
  상세 x 20% 누름 → 700ms → x 20%→60% touchMove 10번 → touchEnd **정확히 1**. 끝에 `scrollX` 0.
  확인 가드(커밋 안 함): 상세 길게 누르기 기대 0 → 1로 바꿔 실패(Received 0)를 보고 되돌린다; 로그와 원복 `git diff` 보고.
  VERIFY: 대상 `playwright test e2e/segment-overlap.spec.ts`(실제 3개) 뒤 전체 `test:e2e`(기존 49 + 1 = 50).
- 커밋: `test(frontend): cover touch long press end to end`
- [x] RED(N/A — 확인 테스트)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT — `f67217d`
- 검토(Claude, 2026-12-23, 증거만 읽음·재실행 없음): `ee2147c..f67217d` 커밋 하나·`segment-overlap.spec.ts` +41 −0(기존 두 테스트 0줄, 제품 코드 0줄), 트레일러 `Task: 098-T18`·`Co-Authored-By: Codex`.
  테스트가 메모와 같음: `test.describe` 안 `test.use` 375×800·`hasTouch`·`isMobile`, CDP `Input.dispatchTouchEvent` start/move×10/end, 매 동작 `scrollIntoViewIfNeeded` 뒤 `boundingBox` 좌표, 1500ms 대기 후 `seekTo` 증가량 탭 1·상세 900ms 0·개요 x5% 900ms 0·700ms 뒤 끌기 1, `scrollX` 0.
  가드: 151행 0→1, `guard.log` 1 failed·`Expected: 1 / Received: 0`, `restore.diff` 0바이트·`append.diff` +41 −0. 게이트 로그(`.agent-reports/098-T18/`): lint·typecheck exit 0, vitest 88파일 483건·4종 100%, 대상 3 passed, 전체 `test:e2e` 50 passed.
  격리: `git archive` ee2147c(tar commit id 단언), 매회 새 `data/`, 실행 전후 3000/8000/8099 리스너 없음·작업 트리 DB 없음, `data/e2e-mail`·`frontend/e2e/.auth` 해시 비교로 원복 단언(`cleanup2.log`). 첫 성공 뒤 Windows 리스너 잔존으로 check 실패 1회(`cleanup.log`) → 7초 대기 추가 후 재실행, 보고에 기재됨.
  비차단 관찰: 기본 보기 600초/1200초라 개요 창이 0–50%에 있으면 x 5%가 창 위 누름(창 끌기, 원래 0번)일 수 있어 "창 밖 길게 누르기" 구분력이 불확실 — T19 측정에서 개요 누름 지점이 창 밖인지 확인한다. 임시 폴더 `t18ee2147c`(TEMP·WSL)는 남아 있음. 발견 차단 없음 → T19 진행 가능.

### T19 재검증 — AC-13 터치 항목·영향 측정·전체 게이트·spec-verify
- 담당: Claude · AC: AC-13, AC-14(재확인), AC-15·AC-16 대조 · 선행: T18
- 메모: T15와 같은 격리 방식(`git archive`, 새 `e2e.db`, 합성 입력만, 실 YouTube·네트워크·Dev 없음, 실행 전후 포트 리스너 0).
  ① 고정 빌드에서 T15 `t15.spec.ts` 터치 블록을 contract 9절 "재개(T19)" 항목으로 넓혀 다시 잰다 — 상세 원시 터치 900ms·`synthesizeTapGesture` 900ms 길게 누르기 **각 0번**, 개요 길게 누르기 0번,
  짧은 탭 1번, 끌기 1번(끌기 중 0번), 700ms 뒤 끌기 1번, 누르는 동안 말풍선 라벨. 마우스(1440·375)·키보드 행 재측정(값이 T15와 같아야 함).
  ② test-pipeline 프런트 전체(lint·typecheck·vitest 커버리지 100%·build·Playwright 전체 50).
  ③ 범위: `git diff 4b3c975..HEAD` 제품·테스트 파일이 contract 7절 재개 행 안, `segments.ts`·`segments.test.ts`·B 파일·백엔드·락파일 0줄, `agent_scope.py --range` exit 0.
  ④ spec.md 검증 기록에 재검증 결과, AC-13 행 갱신, 통과면 상태 Done. 0번이 안 나오면 Done으로 두지 않고 원인과 함께 보고.
- [x] 터치·마우스·키보드 재측정  - [x] 전체 게이트  - [x] spec-verify — 2026-12-23, spec.md "검증 기록" 재검증, 상태 Done
- 결과(Claude, HEAD `b54710a`): 격리(새 `git archive` 스냅숏 2개·단계마다 새 `e2e.db`·합성 입력·YouTube 흉내, 전후 3000/8000/8099 리스너 0, 인증·메일 sha256 원복 단언).
  프런트 lint·typecheck 0, vitest 88파일 483건·4종 100%(1676·1480·474·1452), build 0, Playwright 전체 50 passed(첫 시도는 하네스 `--config` 상대 경로로 0건 — 제품 무관, 재실행).
  터치 375·1440(1.5초 기다린 수): 상세 끌기 0/1·짧은 탭 1·원시 900ms 0·`synthesizeTapGesture` 900ms 0·길게 누른 뒤 탭 1·700ms 뒤 끌기 0/1, 누르는 동안 말풍선 "05:00 · 완곡 가창 + 대화/소통";
  개요 창 밖(DOM 판정: 375 (264.8, 276.9)·1440 (782.3, 498), 맨 위 `rect`, `pointerdown` 대상 `waveform-overview`) 원시·gesture 900ms 각 0, 같은 점 탭 1.
  T18의 개요 x 5%는 두 폭 모두 `overview-window` 위(창 끌기) — e2e 그 단언은 창 밖 구분력 없음(비차단, 이 재측정이 보완). 마우스·키보드 T15와 같은 값(+마우스 900ms 누름 상세·개요 각 1).
  범위: 재개 diff 7절 안, `segments*`·B·백엔드·락파일 0줄, 기존 테스트 본문 0줄, `agent_scope.py --range` 3범위 exit 0, 컴포넌트 `labelAt`·`segmentShares` 0건. 원문 `.agent-reports/098-T19/`.
