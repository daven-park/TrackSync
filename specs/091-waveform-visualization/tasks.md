# 091 태스크

> **Draft** — spec.md가 Ready가 되면 Planned로 올린다. `[Draft]` 태스크는 B(090)·D(092) 공용 계약 확정 뒤에 인계한다.
> T1~T3(순수 함수)는 공용 계약과 무관해 **먼저 인계할 수 있다**(총괄의 구현 위임 지시 뒤).

규칙: 태스크 하나 = 한 문장 동작 하나 = 테스트 함수 1~2개 = 소스 파일 1~2개 = 커밋 하나 (CONTRIBUTING.md 5.1).

공통
- **구현은 Codex**(codex-relay). 문서(DESIGN.md 11장 결과 화면 행, 구간 도메인 계약의 파형 표시, specs/README.md 현황)는 총괄 조율 뒤 Claude 태스크 T15에서 고친다.
- 프런트 VERIFY: `pnpm --dir frontend lint && pnpm --dir frontend typecheck && pnpm --dir frontend test` (커버리지 100%: 구문·분기·함수·라인). Node 22 필요(`node --version`).
  e2e 태스크는 추가로 `pnpm --dir frontend exec playwright test e2e/<파일>` — 3000·8000 포트가 비어 있을 때만, 다른 세션 서버는 끄지 않는다.
- 백엔드·API·DB·`package.json`·락파일은 바꾸지 않는다. 새 의존성 없음.
- 값·문구·클래스는 [contract.md](contract.md)에서 **그대로 복사**. 부동소수 기대는 `toBeCloseTo(x, 4)`. TS `any`·`@ts-ignore`·응답 `as` 금지.
- 포인터 테스트: jsdom에는 `setPointerCapture`·`PointerEvent` 좌표가 불완전하다. `Element.prototype.setPointerCapture`·`releasePointerCapture`를 `vi.fn()`으로,
  `getBoundingClientRect`를 `{ left: 0, width: <px>, … }`로 흉내 내고 `fireEvent.pointerDown(el, { clientX, pointerId: 1 })`를 쓴다(082 테스트 `segment-timeline.test.tsx:152` "seeks within the zoomed window"의 rect 흉내 방식).
- `ResizeObserver` 테스트: `vi.stubGlobal("ResizeObserver", class { … })`로 콜백을 직접 부르고 `vi.unstubAllGlobals()`로 되돌린다.

## 기존 테스트 변경
- T12: `frontend/src/components/segment-timeline.test.tsx`
  - "draws a loudness waveform coloured by segment"(`:286`) — 이름 "음량 파형" svg 하나 → "전체 음량 파형"·"상세 음량 파형" 두 개, 막대 240개 기대 → 개요 240개(ResizeObserver 없음 fallback)·상세 `min(600, ceil(span))`개.
  - "zooms and pans the visible window"(`:112`) — 배율 `{n}×`·"보기 위치" 슬라이더 기대는 **음량 없는 칸 막대 경로**에만 남긴다(contract 7절 메모, 권장 유지). 음량 있는 픽스처면 폭 글자("10분")로 바꾼다.
  - "keeps the zoom icons small and the markers light"(`:17`)·"marks titled tracks and seeks from a marker"(`:69`) — 음량 있는 픽스처면 마커가 개요 안에 있다(`getByTestId("waveform-overview")` 안).
  - "shows a time and label tooltip on hover"(`:33`) — 음량 있는 픽스처면 말풍선이 상세 위, 글자에 `· 음량 {n}`. "분류 안 됨" → Q3 결정 뒤 "미분류"(T13).
  - 각 수정은 픽스처에 `loudness`가 있는 테스트만 해당한다. 음량 없는 테스트는 그대로 통과해야 한다(AC-16).
- T16: `frontend/e2e/segment-waveform.spec.ts` — "확대" 뒤 눈금 변화 기대를 보기 폭 기준으로, 마커 위치를 개요 기준으로.

## 수용 기준 → 태스크

| AC | 태스크 |
|---|---|
| AC-1 | T1 |
| AC-2 | T1 |
| AC-3 | T2 |
| AC-4 | T3 |
| AC-5 | T4 |
| AC-6 | T5 |
| AC-7 | T6 |
| AC-8 | T9 |
| AC-9 | T9 |
| AC-10 | T7 |
| AC-11 | T8 |
| AC-12 | T5, T7 |
| AC-13 | T10 `[Draft — D]` |
| AC-14 | T11 `[Draft — D]`, T13 |
| AC-15 | T12 |
| AC-16 | T12 |
| AC-17 | T16 |
| AC-18 | T16 (VERIFY), spec-verify |
| AC-19 | T15, 설계 대조 점검·spec-verify 스크린샷 |
| AC-20 | spec-verify (총괄이 준 읽기 전용 사본, Q5) |

## 태스크

### T1 1초 값을 막대 값으로 집계한다 (max·median·rms·p95, 결측 null)
- 담당: Codex
- AC: AC-1, AC-2
- 테스트: unit — `frontend/src/lib/waveform.test.ts`
  - `it("aggregates seconds into bars by max, median, p95 and rms")` — contract.md 1절 표의 `V` 네 줄(max·median·p95·rms)
  - `it("keeps missing seconds as null and never makes more bars than seconds")` — 1절 표의 `V.slice(0, 6)`·`(V, 2, 5, 10)`·`([0, 0], 0, 2, 1, "rms")`·`percentile` 네 값
- 수정 파일: `frontend/src/lib/waveform.ts` (새 파일)
- 메모: export는 contract 1절의 `BarMethod`·`percentile`·`aggregateBars`만(이 태스크). 칸 나누기는 `segments.ts:31-36` `downsampleMax`와 같은 `floor(i*count/n)` 방식.
  RMS는 1절 공식 그대로(`v > 0 ? 0.6*v - 60 : -60`). 반올림하지 않는다. `Math.max(...arr)`는 큰 배열에서 스택 위험이 있으니 반복문으로 최댓값을 구한다(막대 하나가 수천 초일 수 있다).
  `segments.ts`는 D 소유 — 고치지 않는다.
- 커밋: `feat(frontend): aggregate loudness seconds into bars`
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT

### T2 집계 방식별 막대 값 분포를 비교한다 (계산 증거)
- 담당: Codex
- AC: AC-3
- 테스트: unit — `frontend/src/lib/waveform.test.ts` `it("compares the raw and bar distributions for each method")` — contract 1절 `compareAggregations(V, 4).raw`·`.max`, 키 다섯 개(`raw`·`max`·`median`·`rms`·`p95`), 빈 배열이면 모든 값 `null`
- 수정 파일: `frontend/src/lib/waveform.ts`
- 메모: `Distribution`·`compareAggregations`. 막대 범위는 `0 ~ loudness.length`. `null` 막대는 분포에서 뺀다.
- 커밋: `feat(frontend): compare loudness bar distributions`
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT

### T3 표시 높이만 방송 P5~P95로 상대 정규화한다
- 담당: Codex
- AC: AC-4
- 테스트: unit — `frontend/src/lib/waveform.test.ts` `it("stretches bar heights between the broadcast p5 and p95")` — contract 1절 `normalizeRelative` 두 줄
- 수정 파일: `frontend/src/lib/waveform.ts`
- 메모: 입력 배열을 바꾸지 않는다(새 배열). contract 2절 상수(`DISPLAY_METHOD` 등)도 이 태스크에서 export한다(테스트 `it("exports the display defaults")`로 값 고정: `"rms"`, 4, `{min:48,max:360,fallback:240}`, 600, `[60,120,300,600,1800]`, 600).
- 커밋: `feat(frontend): normalize loudness bars to the broadcast range`
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT

### T4 막대 값·라벨·재생 위치로 SVG 막대를 그린다
- 담당: Codex
- AC: AC-5
- 테스트: unit — `frontend/src/components/loudness-bars.test.tsx` `it("draws bars, skips missing ones and dims the unplayed part")`
- 수정 파일: `frontend/src/components/loudness-bars.tsx` (새 파일)
- 메모: contract 3.1. `SEGMENT_FILL`·`UNCLASSIFIED_FILL`은 `@/lib/segments`에서 import(D 소유 파일, 고치지 않음). 082 `segment-timeline.tsx:81-86`의 `rect` 좌표 규칙 그대로.
- 커밋: `feat(frontend): render loudness bars`
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT

### T5 개요 파형이 전체 방송·보기 창·커서·트랙 마커를 그린다
- 담당: Codex · AC: AC-6, AC-12 · 테스트: `frontend/src/components/waveform-overview.test.tsx` `it("draws the whole broadcast with the detail window and markers")`
- 수정 파일: `frontend/src/components/waveform-overview.tsx` (새 파일)
- 메모: contract 3.2 트리. 마커 button은 082 클래스·이름·`stopPropagation`·`disabled` 그대로(`segment-timeline.tsx:109-119`). 포인터 동작은 T6.
- 커밋: `feat(frontend): add the overview waveform`
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT

### T6 개요를 누르면 한 번 이동하고 보기 창을 끌면 상세 범위만 옮긴다
- 담당: Codex · AC: AC-7 · 테스트: `frontend/src/components/waveform-overview.test.tsx` `it("seeks once on a press and only moves the window on a drag")`
- 수정 파일: `frontend/src/components/waveform-overview.tsx`
- 메모: contract 3.2 포인터 규칙(4px 문턱, `pointercancel` 무동작). 기대값 AC-7.
- 커밋: `feat(frontend): seek and pan from the overview waveform`
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT

### T7 상세 파형을 끄는 동안 미리보기만 움직이고 놓을 때 한 번 이동한다
- 담당: Codex · AC: AC-10, AC-12 · 테스트: `frontend/src/components/waveform-detail.test.tsx` `it("previews while dragging and seeks once on release")`, `it("drops the preview on pointer cancel")`
- 수정 파일: `frontend/src/components/waveform-detail.tsx` (새 파일)
- 메모: contract 3.3 트리·드래그 규칙. 커서 `data-testid="segment-cursor"`는 082 이름 유지. 분류 띠·말풍선은 T10·T11에서 붙인다(이 태스크는 자리만 없음).
- 커밋: `feat(frontend): scrub the detail waveform before seeking`
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT

### T8 상세 파형 슬라이더를 키보드로 옮기고 Enter로 이동한다
- 담당: Codex · AC: AC-11 · 테스트: `frontend/src/components/waveform-detail.test.tsx` `it("moves the preview with keys and seeks on enter")`, `it("is read only without a player")`
- 수정 파일: `frontend/src/components/waveform-detail.tsx`
- 커밋: `feat(frontend): keyboard seeking on the detail waveform`
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT

### T9 보기 폭 확대/축소와 현재 위치 따라가기
- 담당: Codex · AC: AC-8, AC-9 · 테스트: `frontend/src/lib/waveform.test.ts` `it("lists the detail spans and follows the playhead")` (순수 함수 `detailSpans(end)`·`followViewStart(view, currentTime, end)`·`spanLabel(span, end)`)
- 수정 파일: `frontend/src/lib/waveform.ts`
- 메모: contract 3.4. 상태 보관·버튼 연결은 T12(조립)에서. 기대: `detailSpans(900)` = `[60,120,300,900]`, `spanLabel(900, 900)` = "전체", `followViewStart({start:0,span:600}, 1000, 3600)` = 940, `({start:940,…}, 1700, …)` = 1640, `({start:940,…}, 1200, …)` = 940.
- 커밋: `feat(frontend): detail spans and playhead following`
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT

### T10 분류 띠가 라벨마다 한 줄로 겹침을 보존한다 `[Draft — D 092 X2-BC]`
- 담당: Codex · AC: AC-13 · 테스트: `frontend/src/components/segment-lanes.test.tsx` `it("keeps overlapping labels on their own lanes")`
- 수정 파일: `frontend/src/components/segment-lanes.tsx` (새 파일)
- 메모: contract 4절. `EXCLUSIVE_PRIORITY`는 D가 `segments.ts`에 넣은 뒤 import. 인계 전 D 커밋 확인.
- 커밋: `feat(frontend): segment lanes under the detail waveform`
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT

### T11 상세 호버 말풍선이 겹친 라벨과 원본 음량을 보인다 `[Draft — D 명칭]`
- 담당: Codex · AC: AC-14 · 테스트: `frontend/src/components/waveform-detail.test.tsx` `it("shows every covering label and the raw loudness on hover")`
- 수정 파일: `frontend/src/components/waveform-detail.tsx`
- 메모: contract 5절. `labelsAt`(D). 글자 예 `"07:30 · 완곡 가창 + 대화/소통 · 음량 72"`.
- 커밋: `feat(frontend): detail tooltip with labels and loudness`
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT

### T12 감지 구간 카드가 음량이 있으면 개요·상세 파형을 조립한다
- 담당: Codex · AC: AC-15, AC-16 · 테스트: `frontend/src/components/segment-timeline.test.tsx` `it("assembles overview and detail waveforms when loudness exists")`, `frontend/src/lib/use-element-width.test.tsx` `it("reports the observed width or null")` + "기존 테스트 변경"의 T12 항목
- 수정 파일: `frontend/src/components/segment-timeline.tsx`, `frontend/src/lib/use-element-width.ts` (새 파일)
- 메모: contract 3.4·6·7. 소스 2개(조립 + 너비 훅). 음량 없는 경로는 082 코드를 그대로 둔다. `LocateFixed`는 `lucide-react`(이미 의존성). `result-area.tsx`는 B 소유 — 고치지 않는다(props 변경 없음).
- 커밋: `feat(frontend): overview and detail waveforms in the segment card`
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT

### T13 미분류 명칭과 범례 항목 `[Draft — Q3]`
- 담당: Codex · AC: AC-14 · 테스트: `frontend/src/components/segment-timeline.test.tsx` `it("names unclassified time the same everywhere")` + `:33` 말풍선 기대 "분류 안 됨" → "미분류"
- 수정 파일: `frontend/src/components/segment-timeline.tsx`
- 커밋: `feat(frontend): call unclassified time 미분류`
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT

### T14 비율 칸을 영상 길이 기준 배타 비율로 바꾼다 `[Draft — D 092 X2-BC, 이 스펙 AC 추가 필요]`
- D 계약 확정 뒤 spec.md에 AC를 더하고 채운다. 지금은 자리만 둔다.

### T15 문서·화면 대조 (Claude)
- 담당: Claude · AC: AC-19 · DESIGN.md 11장 결과 화면 행, `docs/contracts/domains/segmentation.md` 파형 표시 — 총괄 조율 뒤. 스크린샷 320·375·768·1440·1920 × 라이트·다크.
- 커밋: `docs(spec): record 091 waveform design`

### T16 e2e: 끌어 놓기·개요·마커가 각각 한 번씩만 이동한다
- 담당: Codex · AC: AC-17, AC-18 · 테스트: `frontend/e2e/segment-waveform.spec.ts` `test("scrubs, seeks from the overview and markers without extra player calls")` + "기존 테스트 변경" T16
- 수정 파일: 없음(테스트만). 유형: 확인 테스트 — T12 이후 통과. 가드: `seekTo` 기대 횟수를 4로 바꾸면 실패해야 한다.
- 메모: 082 e2e의 `window.YT` 흉내·`/timeline` 가로채기를 그대로 쓰고 음량 3600개(`Array.from({length:3600},(_,i)=>i%100)`)를 넣는다. `page.locator("audio, video")` 개수 0.
- 커밋: `test(e2e): one seek per waveform gesture`
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT
