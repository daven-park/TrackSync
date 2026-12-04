# 079 태스크

규칙: 태스크 하나 = 한 문장 동작 하나 = 테스트 함수 1~2개 = 소스 파일 1~2개 = 커밋 하나
(CONTRIBUTING.md 5.1). 모든 수용 기준은 아래 표에서 태스크 하나 이상에 연결돼야 한다.

공통
- **구현은 Codex**(codex-relay). 문서(DESIGN.md 11장 "분석 결과" 행, 구간 분류 도메인 계약 `bgm` 범례)는 스펙 정의 커밋 `10584f6`에서 갱신했다. `담당: Claude` 태스크는 없다.
- 프런트만 바뀐다. VERIFY: `pnpm --dir frontend lint && pnpm --dir frontend typecheck && pnpm --dir frontend test`
  (Node 22: 명령 앞에 `PATH=$HOME/.nvm/versions/node/v22.21.1/bin:$PATH`). T6은 `pnpm --dir frontend test:e2e e2e/segment-timeline.spec.ts`와 전체 `pnpm --dir frontend test:e2e`도.
- 값·문구·클래스·아이콘 이름은 [contract.md](contract.md)에서 **그대로 복사**한다. 색은 `SEGMENT_LEGEND`의 토큰 클래스만(`no-color-literals.test.ts`).
- 위치·폭 확인은 `element.style.left`·`style.width` 문자열로 한다(소수는 `parseFloat`로 `toBeCloseTo`). 막대 클릭 테스트는 jsdom에 레이아웃이 없으니
  막대 요소(`getByTestId("segment-bar")`)의 `getBoundingClientRect`를 `vi.spyOn(...).mockReturnValue({ left: 0, width: 400, … } as DOMRect)`로 흉내 내고 `fireEvent.click(bar, { clientX: 100 })`.
- 기존 e2e 셀렉터(영역 "분석 결과"·"영상 플레이어"·"지금 재생 중"·"유튜브 댓글용 타임스탬프"·"트랙 목록"·"유튜브 댓글 미리보기", `result-layout.spec.ts`의 업로드 영역 3개 개수)는
  e2e 환경에 구간이 없어(stub 분류기) 카드가 숨으므로 그대로 통과해야 한다.

## 기존 테스트 변경
- T5: `frontend/src/components/result-area.test.tsx`의 모든 `<ResultArea …/>` 렌더에 `segments={[]}`(또는 픽스처)를 더한다 — 새 필수 prop이라 typecheck가 깨진다. 기대값은 바꾸지 않는다
  (구간이 없으면 카드가 `null`이라 "업로드 한 열의 첫 자식 = 복사 카드" 같은 078 기대가 그대로 통과한다).

## 수용 기준 → 태스크

| AC | 태스크 |
|---|---|
| AC-1 | T1 |
| AC-2 | T1 |
| AC-3 | T2 |
| AC-4 | T2 |
| AC-5 | T2 |
| AC-6 | T3 |
| AC-7 | T3 |
| AC-8 | T4 |
| AC-9 | T5 |
| AC-10 | T6 |
| AC-11 | T6 (VERIFY와 spec-verify) |
| AC-12 | (문서 — 스펙 정의 커밋에서 갱신, spec-verify에서 확인) |
| AC-13 | T7, T8, (설계 대조 점검·spec-verify 스크린샷) |

## 태스크

### T1 구간 비율과 타임라인 길이를 계산한다
- 담당: Codex
- AC: AC-1, AC-2
- 테스트: unit — frontend/src/lib/segments.test.ts (`it("computes label shares of the classified time", …)`: AC-1의 구간 → `{ singing: 50, humming: 8, talk: 25, bgm: 17 }`, 빈 목록 → 모두 0; `it("finds the timeline end", …)`: AC-2 세 경우; `SEGMENT_LEGEND`가 계약 표와 같다)
- 수정 파일: frontend/src/lib/segments.ts
- 메모: 계약 "라벨 표"·"`lib/segments.ts` 추가 함수". 기존 `isSegmentList` 가드는 그대로.
- 커밋: feat(ui): compute segment shares and the timeline end
- [x] RED (함수 없음)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (a68aa10)

### T2 감지 구간 카드가 라벨별 구간 막대·범례·눈금을 그린다
- 담당: Codex
- AC: AC-3, AC-4, AC-5
- 테스트: unit — frontend/src/components/segment-timeline.test.tsx (새 파일. `it("draws one coloured block per segment", …)`: AC-3 — 막대 안 칸 4개의 `style.left`·`style.width`(`toBeCloseTo`)와 색 클래스;
  `it("shows the legend and five ticks, or nothing without segments", …)`: AC-5 범례 목록 "범례"의 네 이름·색 점, 눈금 "00:00"·"05:00"·"10:00"·"15:00"·"20:00", AC-4 구간 없으면 `container`가 비어 있음)
- 수정 파일: frontend/src/components/segment-timeline.tsx
- 메모: 계약 "`SegmentTimeline`" 트리의 머리 줄·막대·눈금(현재 위치·클릭·비율은 T3·T4). 아이콘 `AudioWaveform`. props는 계약 그대로 다 받되 `currentTime`·`onSeek`는 T3에서 쓴다.
- 커밋: feat(ui): draw the segment timeline bar
- [x] RED (segment-timeline 없음)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (c025669)

### T3 감지 구간 막대가 현재 위치를 보이고 누른 시각으로 이동한다
- 담당: Codex
- AC: AC-6, AC-7
- 테스트: unit — frontend/src/components/segment-timeline.test.tsx (`it("marks the current position", …)`: AC-6 — `getByTestId("segment-cursor").style.left`가 "25%", null이면 없음;
  `it("seeks to the clicked time only with a player", …)`: AC-7 — 공통 메모의 `getBoundingClientRect` 흉내, x=100 클릭 → `onSeek(300)`, 안내 문구 보임; `onSeek` 없으면 안내 없음·클릭해도 호출 없음, 막대 밖 좌표(-50·500)는 0·1200으로 잘림)
- 수정 파일: frontend/src/components/segment-timeline.tsx
- 메모: 계약 트리의 `onClick`·커서·안내 줄. `onSeek`가 없을 땐 `onClick`·`cursor-pointer`를 두지 않는다.
- 커밋: feat(ui): seek from the segment timeline
- [x] RED (커서·클릭 없음)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (11237ab)

### T4 감지 구간 카드가 분류된 시간 기준 비율을 보인다
- 담당: Codex
- AC: AC-8
- 테스트: unit — frontend/src/components/segment-timeline.test.tsx (`it("shows the measured shares", …)`: `dl`의 네 칸 `textContent`가 각각 "완곡 가창50%"·"짧은 허밍/후렴8%"·"대화/소통25%"·"BGM17%"(공백 제거 비교)이고 "분류된 시간 기준"이 보인다; `dl`이 `grid-cols-2`·`sm:grid-cols-4`)
- 수정 파일: frontend/src/components/segment-timeline.tsx
- 메모: 계약 트리의 비율 부분. 값은 T1의 `segmentShares`.
- 커밋: feat(ui): show segment shares
- [x] RED (비율 칸 없음)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (a1654a4)

### T5 결과 화면이 감지 구간 카드를 유튜브는 왼쪽 칸, 업로드는 맨 위에 놓는다
- 담당: Codex
- AC: AC-9
- 테스트: unit — frontend/src/components/result-area.test.tsx (`it("puts the segment timeline under the player and seeks the player", …)`: `videoId`와 구간이 있으면 왼쪽 칸 자식 순서 "영상 플레이어" → "지금 재생 중" → "감지 구간", 막대 클릭(공통 메모의 흉내) → 기존 테스트가 흉내 낸 플레이어의 `seekTo`가 그 시각으로 호출;
  `it("puts the segment timeline first for uploads", …)`: `videoId` null·구간 있음 → "분석 결과"의 첫 자식이 "감지 구간", 안내 문구 없음), frontend/src/components/job-view.test.tsx (기존 테스트 통과 확인 — 구간이 든 timeline 응답 픽스처가 있으면 카드가 보이는지 한 줄 추가)
- 수정 파일: frontend/src/components/result-area.tsx, frontend/src/components/job-view.tsx
- 메모: 계약 "결과 영역"·"작업 화면". 트랙 재생과 막대 이동은 같은 `seek(time)`으로. "기존 테스트 변경" T5 항목. 플레이어 흉내는 result-area.test.tsx가 이미 쓰는 방식을 따른다.
- 커밋: feat(ui): place the segment timeline on the result page
- [x] RED (카드 배치 없음)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (ae47038)

### T6 실제 서버로 감지 구간 막대를 눌러 플레이어를 옮긴다
- 담당: Codex
- AC: AC-10, AC-11
- 테스트: e2e — frontend/e2e/segment-timeline.spec.ts (새 파일. `e2e/video-player.spec.ts`의 YouTube 흉내(`addInitScript`의 `window.YT`·`__ytCalls`)와 `/timeline/{id}` 가로채기를 그대로 따라, 응답에
  `platform: "youtube"`, `sourceUrl`, `durationSeconds: 1200`, `segments: [singing 0–600, talk 600–900, humming 900–1000, bgm 1000–1200]`을 넣는다. 영역 "감지 구간"의 비율 칸 "완곡 가창 50%"류가 보이고,
  막대(`getByTestId("segment-bar")`)의 가운데를 누르면 `__ytCalls`에 `seekTo` 호출이 생기고 그 `seconds`가 570~630 사이)
- 수정 파일: frontend/e2e/segment-timeline.spec.ts
  - 유형: 확인 테스트 — T1~T5 뒤 처음부터 통과한다. 가드 확인: 기대 범위를 900~960으로 바꿔 실패를 확인하고 되돌린다(보고서에 적기).
- 메모: VERIFY에 이 스펙과 전체 `pnpm --dir frontend test:e2e`(AC-11). 포트 8000·3000이 쓰이고 있으면 STOPPED(끄지 않는다). `declare global`의 `__ytCalls` 선언이 video-player.spec.ts와 겹쳐 타입 오류가 나면
  같은 모양으로 선언해 병합되게 한다(다른 파일은 고치지 않는다).
- 커밋: test(e2e): seek the player from the segment timeline
- [x] RED N/A (확인 테스트, 가드: 범위 900~960 → 1 failed, 실제 598.6)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (2342b7c)

### T7 fix: 다크 테마에서도 완곡 가창과 짧은 허밍/후렴의 색이 다르다
- 담당: Codex
- AC: AC-13
- 테스트: unit — frontend/src/lib/segments.test.ts, frontend/src/components/segment-timeline.test.tsx (허밍 색을 문자열로 확인하는 곳이 있으면 맞춤만) (`SEGMENT_LEGEND.humming.color`가 "bg-secondary/45"이고, 네 라벨의 색이 서로 다르며 `primary-container`를 쓰지 않는다)
- 수정 파일: frontend/src/lib/segments.ts
- 메모: 계약 "라벨 표"(2026-12-04 설계 대조 점검). 다크에서 `secondary`와 `primary-container`가 같은 #b3b9f4다. segment-timeline.test.tsx가 허밍 색 클래스를 문자열로 확인하면 `SEGMENT_LEGEND`를 쓰도록 이미 되어 있는지 보고, 문자열이면 STOPPED가 아니라 그 파일도 고쳐도 된다(테스트 줄에 있음).
- 커밋: fix(ui): tell humming from singing in the dark theme
- [x] RED (허밍 색이 primary-container)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (fe01554)

### T8 fix: 좁은 화면에서 감지 구간 눈금이 붙지 않는다
- 담당: Codex
- AC: AC-13
- 테스트: unit — frontend/src/components/segment-timeline.test.tsx (`it("hides the quarter ticks on narrow screens", …)`: 눈금 다섯 개 중 2·4번째만 `hidden`·`sm:inline` 클래스, 1·3·5번째는 없음)
- 수정 파일: frontend/src/components/segment-timeline.tsx
- 메모: 계약 "`SegmentTimeline`" 눈금 줄(2026-12-04 설계 대조 점검).
- 커밋: fix(ui): show three segment ticks on narrow screens
- [x] RED (눈금 숨김 클래스 없음)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (8a067fb)
