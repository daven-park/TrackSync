---
id: "097"
title: 음량 파형 2단계 — 개요·상세 보기 창과 탐색 (실제 폭·1초 원본·한 번 이동)
status: Done
milestone: Post-MVP
domains: [UI, SEG]
prd: [FR-14, FR-20, FR-26, NFR-08, NFR-10]
depends_on: ["082", "091"]
---

# 097 음량 파형 2단계 — 보기 창과 탐색

> 091 1단계(집계 계산, `frontend/src/lib/waveform.ts`)를 화면에 올린다. 근거는 [091 FOLLOWUP.md](../091-waveform-visualization/FOLLOWUP.md)
> "후속 묶음 1(2단계 — D 무관)"과 D 092 contract 5·6절(X2-BC 제안). 기준 HEAD `e20aff1`. D 접근자가 필요한 표시(배타 라벨 색·분류 띠·겹친 라벨 말풍선·
> "미분류" 범례·비율 칸)는 **이 스펙에서 구현하지 않고** [contract.md](contract.md) 7절에 계약만 고정해 후속(098 예정)으로 넘긴다.

## 배경

082 결과 화면 파형은 보이는 범위를 막대 240개로 나눠 최댓값만 그리고, 1·2·4·8배 확대와 "보기 위치" 슬라이더로 옮긴다(`segment-timeline.tsx:10-12,34,138`).
6시간 방송에서 막대 하나가 약 91초이고 8배로 키워도 11초다. 화면 폭과 무관하게 240개라 375px에서는 막대가 1.5px 간격으로 뭉개진다.
091이 집계·결측 처리를 순수 함수로 만들었으므로, 이제 **전체를 보는 개요**와 **현재 위치 주변을 1초 해상도까지 보는 상세**를 나누고, 탐색은 B가 가진
플레이어 하나로 한 동작에 한 번만 이동하게 한다.

## 요구사항

- R1. **실제 폭 해상도.** 막대 수는 실제 렌더 폭에서 계산한다. 개요 = 폭/4px(48~360, 폭 모르면 240). 상세 = 보이는 초 수·600·폭/2px 중 최솟값 — 막대 하나가 1초보다 짧아지지 않는다(없는 해상도를 만들지 않음). (FR-14, NFR-10)
- R2. **개요와 상세 구분.** 개요는 방송 전체와 상세가 보이는 범위(보기 창)·재생 커서·곡명 있는 트랙 마커를 그린다. 상세는 보기 폭 1·2·5·10·30분·전체 중 하나로 현재 위치 주변을 그린다. 보기 폭 목록은 영상보다 짧은 것만 두고 끝에 "전체"를 둔다. (FR-14, FR-20)
- R3. **따라가기.** 재생 중 커서가 상세 범위의 앞 0~90% 밖으로 나가면 상세가 커서를 10% 지점에 두도록 넘어간다. 사용자가 보기 창을 직접 옮기면 꺼지고 버튼으로 다시 켠다. 넘어갈 때 애니메이션은 없다. (FR-20)
- R4. **한 동작 = 한 번 이동.** 개요를 누르면 그 시각으로 한 번 이동하고 상세를 그 시각 중심으로 옮긴다. 개요 보기 창을 끌면 상세 범위만 바뀐다(이동 0번). 상세를 끌면 미리보기만 움직이고 놓을 때 한 번, 취소하면 0번. 플레이어가 없으면(업로드) 이동하지 않는다. (FR-20)
- R5. **키보드·접근성.** 상세는 `slider`로 ←/→ 5초, Shift+←/→ 60초, Home/End로 미리보기를 옮기고 Enter·Space로 한 번 이동, Escape로 취소한다. 보기 폭 버튼·따라가기 토글(`aria-pressed`)·트랙 마커는 버튼이다. 개요 보기 창은 장식(`aria-hidden`)이고 키보드 사용자는 상세 슬라이더로 범위를 옮긴다. (FR-20, 접근성)
- R6. **원본·결측 보존.** 막대 높이는 091 `aggregateBars`(`DISPLAY_METHOD = "rms"`, 절대 척도)로 계산하고 원본 배열을 바꾸지 않는다. 음량이 없는 초(배열 밖)는 막대를 그리지 않는다(0 높이 막대 아님). 상세 말풍선의 음량은 그 초의 **원본 1초 값**이다. (FR-26, NFR-10)
- R7. **재생 위치·지난 구간.** 커서는 B가 넘긴 `currentTime` 그대로(보간 없음)이며 개요·상세 둘 다에 있다. 커서보다 뒤에서 끝나는 막대는 `opacity-50`, 재생 전(`null`)이면 흐린 막대 없음. (FR-20)
- R8. **플레이어 재사용·회귀.** `SegmentTimeline` props(`segments`·`durationSeconds`·`currentTime`·`onSeek?`·`loudness?`·`tracks?`)와 `result-area.tsx`(B)는 그대로다. 새 오디오·영상 요소나 플레이어를 만들지 않는다. 음량이 없는 작업은 079/082 칸 막대·배율·범례·비율 칸·안내 문구가 그대로다. (FR-20, NFR-08)
- R9. **모바일.** 개요·상세는 `touch-pan-y`(세로 스크롤은 페이지, 가로 끌기는 파형)이고, 320~1920px에서 가로 넘침이 없다. (NFR-08)

## 수용 기준

| ID | 수용 기준 (Given / When / Then) | 요구사항 | 티어 |
|---|---|---|---|
| AC-1 | `overviewBarCount`: 폭 `null`·`0` → 240, 100 → 48, 375 → 93, 1440 → 360. `detailBarCount(span, width)`: (600, 1200) → 600, (1800, 1440) → 600, (60, 375) → 60, (600, 343) → 171, (120, null) → 120, (900.5, null) → 600, (45.2, null) → 46 | R1 | unit |
| AC-2 | `detailSpans(900)` = `[60,120,300,600,900]`, `detailSpans(3600)` = `[60,120,300,600,1800,3600]`, `detailSpans(45)` = `[45]`; `defaultSpan` 3600 → 600, 45 → 45; `spanLabel(60,3600)` "1분", `(1800,3600)` "30분", `(900,900)` "전체"; `recenterView({start:1200,span:600}, 60, 3600)` = `{start:1470,span:60}`, `(…, 3600, 3600)` = `{start:0,span:3600}` | R2 | unit |
| AC-3 | `followViewStart` (end 3600, span 600): start 0·t 1000 → 940; 940·1700 → 1640; 940·1200 → 940; 940·`null` → 940; 940·100 → 40; 3000·3590 → 3000 | R3 | unit |
| AC-4 | `timeAtX(x, width, view, end)` view `{1200,600}`·폭 600·end 3600: x 100 → 1300, −20 → 1200(x를 0~폭으로 자름), 700 → 1800, 폭 0 → 1200. `panViewStart(start, dx, width, end, span)`: (1200, 36, 360, 3600, 600) → 1560, (1200, −200, …) → 0, (2900, 100, …) → 3000 | R2, R4 | unit |
| AC-5 | `keyPreview(key, shift, base, end)` end 3600: ("ArrowRight", false, 1000) → 1005, ("ArrowRight", true, 1000) → 1060, ("ArrowLeft", true, 30) → 0, ("Home", …) → 0, ("End", …) → 3600, ("PageUp", …) → `null` | R5 | unit |
| AC-6 | `LoudnessBars` values `[60,null,30]`·labels `[singing,null,talk]`·범위 0~3: `rect` 2개(가운데 없음), 클래스 `SEGMENT_FILL.singing`·`SEGMENT_FILL.talk`; `playedUntil` 1.5면 셋째만 `opacity-50`; `null`이면 `opacity-50` 없음; 높이 `max(2, v)` | R6, R7 | unit |
| AC-7 | `useElementWidth`: `ResizeObserver` 흉내가 `contentRect.width` 374.6 → 375, 1440 → 1440을 알리면 그대로 돌려주고 언마운트 때 `disconnect`; `ResizeObserver`가 없으면 `null` | R1 | unit |
| AC-8 | 개요 길이 3600·폭 360·view `{1200,600}`·`currentTime` 1800: "전체 음량 파형" 막대 90개, 보기 창 left `33.333%`·width `16.667%`, 커서 left `50%`, 마커 버튼 `"{곡명} {시각}"`; 음량 배열이 1800개면 뒤 절반 막대 없음; 보기 창·커서에 `transition`·`animate` 클래스 없음; 루트 `touch-pan-y` | R1, R2, R6, R7, R9 | unit |
| AC-9 | 개요(길이 3600·폭 360·view `{0,600}`, 보기 창 0~60px) x=180에서 누르고 떼면 `onSeek(1800)` 한 번·`onViewChange(1500, true)`; 보기 창을 x=30에서 +36px 끌면 `onViewChange(360, false)`·`onSeek` 0번; 3px 움직임은 누르기; `pointercancel`이면 둘 다 0번; `onSeek` 없으면 누르기도 `onSeek` 0번(창 끌기는 됨) | R3, R4 | unit |
| AC-10 | 상세 길이 1800·view `{1200,600}`·폭 600: x=100 누름 → x=300 이동 시 미리보기 커서·글자 "25:00"(1500초)·`onSeek` 0번, x=400에서 놓으면 `onSeek(1600)` 한 번·미리보기 사라짐; `pointercancel`·`lostpointercapture`(up 없이)는 0번; 움직임 없이 누르고 떼면 그 시각 한 번; 커서 `data-testid="segment-cursor"`는 범위 안일 때만 | R4, R7 | unit |
| AC-11 | 상세 슬라이더(`aria-label="재생 위치"`) 길이 1800·view `{600,600}`·`currentTime` 1000: → 2번·Shift+→ 1번 뒤 `aria-valuetext` "17:50"(1070초), Enter → `onSeek(1070)` 한 번; Escape면 0번; `currentTime` 1190에서 Shift+→(1250, 범위 밖)이면 `onViewChange(950, false)`; `onSeek` 없음이면 `slider` 역할·`tabIndex` 없음, 포인터·키보드 0번 | R4, R5 | unit |
| AC-12 | 상세(길이 1800) 호버(누르지 않음) x가 450초 위, 원본 `loudness[450]` = 72, 그 시각 라벨 singing: 말풍선 `"07:30 · 완곡 가창 · 음량 72"`; 라벨 없으면 `"· 미분류"`; `floor(t)`가 배열 밖이면 `"· 음량"` 부분 없음; 드래그 중에는 말풍선 없음 | R6 | unit |
| AC-13 | `SegmentTimeline` 음량 3600개·길이 3600·`ResizeObserver` 없음: 개요 막대 240·상세 막대 600, 폭 글자 "10분", 확대/축소가 `detailSpans` 따라 바뀌고 양 끝에서 disabled, "현재 위치 따라가기" `aria-pressed=true`; `currentTime` 1000 → 첫 눈금 `formatTimestamp(940,true)`, 1700 → 1640; 개요 창을 끌면 `aria-pressed=false`이고 `currentTime` 2500이어도 범위 고정; 토글을 누르면 다시 따라감; "보기 위치" 슬라이더·`{n}×` 없음; 안내 "파형을 누르거나 끌어서 놓으면 그 시각으로 이동해요" | R2, R3, R8 | unit |
| AC-14 | 음량 없는 작업(`loudness` `null`): 082 칸 막대·1·2·4·8배·"보기 위치"·"막대를 누르면 그 시각으로 이동해요"·비율 칸이 그대로(기존 082 테스트 통과 — 예외는 tasks.md "기존 테스트 변경"의 `zooms and pans the visible window` 한 개: 음량을 `null`로 바꾸고 rect 기대 세 줄을 칸 막대 색·위치·잘림 기대로 바꾼다); 업로드(`onSeek` 없음)는 안내 문구 없음 | R8 | unit |
| AC-15 | 실제 프런트·백엔드, `/timeline` 가로채기(유튜브 흉내·음량 3600개): 상세를 끌어 놓고, 개요를 누르고, 마커를 누르면 `seekTo`가 정확히 세 번(놓을 때·개요·마커)이고 드래그 중에는 0번; 화면에 `audio`·`video` 요소 0개; 기존 Playwright 전체 통과 | R4, R8 | e2e |
| AC-16 | 결과 화면(음량 있음·없음)을 라이트·다크 × 320·375·768·1440·1920px, `prefers-reduced-motion: reduce` 한 번 포함: 가로 넘침 0px, 콘솔 오류 0, 상세 막대 1px 이상 | R1, R3, R9 | 문서 (spec-verify 스크린샷) |

## 계약
[contract.md](contract.md).

## 데이터 변경
없음. API·DB·파이프라인 변경 없음. `result-area.tsx`(B)·`segments.ts`(D)·`package.json`·락파일 변경 없음.

## 소유권 (구현 전 확인 관문)

| 파일 | 소유 | 이 스펙 |
|---|---|---|
| `frontend/src/lib/waveform.ts`·테스트 | C | 순수 함수 추가 (T1~T5) |
| `frontend/src/components/loudness-bars.tsx`·`waveform-overview.tsx`·`waveform-detail.tsx`·`frontend/src/lib/use-element-width.ts`·각 테스트 | C (새 파일) | T6~T12 |
| `frontend/src/components/segment-timeline.tsx`·테스트 | C (091 FOLLOWUP 7절, B 090 contract 1.4 "C 소유 파일") | T13 조립 |
| `frontend/e2e/segment-waveform.spec.ts` | C (082) | T14 |
| `frontend/src/components/result-area.tsx`·`video-player.tsx`·`lib/player.ts`(090 예정) | B | 바꾸지 않음. `currentTime`·`onSeek`만 소비 |
| `frontend/src/lib/segments.ts` | D | 바꾸지 않음. `labelAt`·`SEGMENT_FILL`·`SEGMENT_LEGEND`·`UNCLASSIFIED_FILL` import만 |

**관문 G1** — T8(플레이어 props를 받는 첫 컴포넌트) 전에 총괄이 확인한다: B 090이 `segment-timeline.tsx`와 그 props를 바꾸지 않았는지,
`currentTime`(초·`null`)·`onSeek(seconds)` 의미가 090 contract 1.4와 같은지. 확인 기록은 tasks.md 관문 줄에 남긴다. T1~T7은 플레이어와 무관해 관문 없이 진행한다.

## 범위 밖 (후속)
- **098 예정 — D 연동 표시**(D `segments.ts` 커밋 뒤): 막대 색 `exclusiveLabelAt`, 분류 띠(겹침 보존), 말풍선 `labelsAt` 전부, 범례 "미분류", 비율 칸(영상 길이 분모·결측 `—`). 계약은 [contract.md](contract.md) 7절.
- 재생/일시정지에 따른 커서 모양(`playback?: Playback`, B 090 1.4 "C 결정") — 필요 없다고 정했다.
- 트랙 마커 터치 크기 확대(082 `size-2.5` 유지 — 회귀 최소). 098 디자인 점검에서 다룬다.
- 분석 1 원본 비교, 0.1초 해상도, 외부 파형 라이브러리(091 FOLLOWUP 3·4).

## 미결 사항
없음. 091 FOLLOWUP 초안 대비 바꾼 점: `detailSpans(900)`은 초안 `[60,120,300,900]`이 아니라 `[60,120,300,600,900]` — 초안의 규칙(`s < end`)과 기대값이 어긋나 규칙을 따랐다.
상세 막대 수에 폭/2px 상한을 처음부터 넣었다(초안 AC-19 메모). 개요 `onViewChange`가 `follow` 값을 함께 넘긴다(누르기 = 다시 따라감, 끌기 = 끔).

## 검증 기록

**spec-verify 2026-12-23 (Claude, T15 포함) — 통과.** 커밋 범위 `c92550a..20a67fe`(첫 구현 T1 `a5efa46`의 부모 ~ T14 검토 기록). 원문 로그·스크린샷은 `.agent-reports/097-T15/`(gitignore).

격리 환경: Windows 워크트리 `20a67fe` 깨끗한 상태, Node 22.24.0, `corepack pnpm@10.30.1` 오프라인. 백엔드는 WSL Ubuntu 새 디렉터리에 `git archive 20a67fe`(`get-tar-commit-id` 일치, `tar -d` 차이 없음),
091 의존성 `.venv`만 복사(`uv.lock`·`pyproject.toml` `cmp` 일치, editable 경로를 새 `src`로, `setlister.__file__` 확인). 실행마다 새 `e2e.db`, 합성 데이터만, 실 YouTube·외부 네트워크 없음(T15 외부 요청 0건 기록).
실행 전후 Windows·WSL 모두 3000/8000/8099 리스너 없음, 남은 프로세스 없음, `frontend/e2e/.auth`·`data/e2e-mail` 원상태.

**테스트 파이프라인 — 프런트엔드(이 스펙이 바꾼 쪽, 고정 순서)**
- `pnpm lint` exit 0 · `pnpm typecheck` exit 0
- `pnpm test --pool forks --maxWorkers 1` — Test Files 87 passed (87), Tests 461 passed (461). 커버리지 Statements 100% (1577/1577), Branches 100% (1410/1410), Functions 100% (448/448), Lines 100% (1369/1369).
  (v8 리포터가 전부 100%인 파일 줄을 생략해 파일별 표는 요약 줄만 출력됨.)
- `pnpm build` exit 0
- Playwright 전체 — `Running 47 tests using 1 worker`, 47 passed (3.1m). `segment-timeline.spec.ts` #29, `segment-waveform.spec.ts` #30·#31 포함.
- 백엔드: 미실행. 이 범위에서 `src/`·`tests/`·`pyproject.toml`·`uv.lock` 변경 0파일(API·DB 변경 없음, test-pipeline "바꾼 스택만"). 격리 `.venv`(091 런타임 캐시)에 ruff·mypy·pytest가 없고 설치는 금지라 돌릴 수 없었다 — 백엔드 런타임은 위 Playwright 47건에서 실제 서버로만 확인.

**수용 기준 대조** (단위 테스트 이름은 097 파일 6개 verbose 재실행 `33 passed`에서 확인, 전체 실행 461건에 포함)

| AC | 테스트 | 결과 |
|---|---|---|
| AC-1 | `waveform.test.ts` sizes overview and detail bars from the rendered width | 통과 |
| AC-2 | `waveform.test.ts` lists the detail spans and keeps the centre when zooming | 통과 |
| AC-3 | `waveform.test.ts` pages the detail view to follow the playhead | 통과 |
| AC-4 | `waveform.test.ts` maps pointer x to time and pans the window | 통과 |
| AC-5 | `waveform.test.ts` steps the preview with arrow, home and end keys | 통과 |
| AC-6 | `loudness-bars.test.tsx` draws bars, skips missing ones and dims the unplayed part | 통과 |
| AC-7 | `use-element-width.test.tsx` reports the observed width or null | 통과 |
| AC-8 | `waveform-overview.test.tsx` draws the whole broadcast with the detail window, cursor and markers | 통과 |
| AC-9 | `waveform-overview.test.tsx` seeks once on a press and only pans on a window drag · ignores a cancelled pointer | 통과 |
| AC-10 | `waveform-detail.test.tsx` previews while dragging and seeks once on release · drops the preview on pointer cancel | 통과 |
| AC-11 | `waveform-detail.test.tsx` moves the preview with keys and seeks on enter · is read only without a player | 통과 |
| AC-12 | `waveform-detail.test.tsx` shows the time, label and raw loudness on hover | 통과 |
| AC-13 | `segment-timeline.test.tsx` assembles overview and detail waveforms with spans and following (+ draws a loudness waveform coloured by segment) | 통과 |
| AC-14 | `segment-timeline.test.tsx` 082 테스트 13건(zooms and pans the visible window 포함) · e2e `segment-timeline.spec.ts` seeks the player from the segment timeline and shows the measured shares | 통과 |
| AC-15 | e2e `segment-waveform.spec.ts` scrubs, seeks from the overview and markers without extra player calls · 기존 Playwright 47건 | 통과 |
| AC-16 | T15 화면 대조(아래) | 통과 |

**계약 대조** — contract 1절 상수·함수가 `waveform.ts`와 값·식 그대로, 2절 `LoudnessBars`(viewBox·`preserveAspectRatio="none"`·x+0.15·폭 0.7·`max(2,v)`·dim 식), 3절 `useElementWidth`(`Math.round`·`disconnect`·없으면 `null`),
4절 개요(클래스·`overview-window`·`overview-cursor`·4px 문턱·창 끌기 `onSeek` 0번), 5절 상세(slider 속성·드래그·호버 말풍선·키보드), 6절 조립(렌더 중 따라가기·폭 버튼·`aria-pressed`·안내 문구), 8절 문구 일치.
097 파일에 `any`·`@ts-ignore`·`transition`·`animate` 없음, `segments.ts`·`package.json`·락파일 변경 없음. 일치.

**화면 확인(T15, AC-16)** — 실제 프런트 production 빌드 + 격리 백엔드, 업로드 작업에 `/timeline` 가로채기(YouTube 흉내·길이 3600·음량 3600개 `i % 100` 또는 `null`).
- 행렬 20조합: 음량 있음·없음 × 라이트·다크 × 320·375·768·1440·1920, `prefers-reduced-motion: reduce`는 있음·라이트·375에서 한 번. 모든 조합 html 가로 넘침 0px, 카드 안 요소 화면 밖 0개, 콘솔·페이지 오류 0.
  음량 있음: 상세 막대 최소 렌더 폭 1.40px(≥ 1px), 막대 수가 렌더 폭 계산과 일치(개요 63/77/93/147/147, 상세 127/154/187/294/294 — 1440과 1920은 본문 최대 폭이 같음), 개요·상세 `touch-action: pan-y`, 마커가 화면 안. 음량 없음: `segment-bar` 표시, 음량 파형 img 0개.
- 상호작용(1440·375): 상세 끌기 중 `preview-cursor`·시각 말풍선 표시·`seekTo` 0번 → 놓을 때 1번, 개요 누르기 +1, 마커 +1(300초), 슬라이더 →·Shift+→로 `aria-valuetext` 변화·Escape 0번·→+Enter 1번(305초), 확대 "5분", `audio`·`video` 0개.
- 터치 375(CDP 터치, `hasTouch`): 가로 끌기 중 `seekTo` 0번·끝에서 1번(450초), 가로 스크롤 0.
- 스크린샷 45장(행렬 40 = 전체 화면 + 카드, 끌기·키보드·터치 5): 라이트·다크 모두 개요 보기 창 테두리·마커·막대 색이 구간 색과 맞고, 재생 중 커서 뒤(아직 안 지난) 막대 흐림(`opacity-50`, 계약 2절 dim 식)과 커서·포커스 링 보임, 320px에서도 머리 줄 버튼·비율 칸이 넘치지 않음. 음량 없음은 082 칸 막대·1×·안내 문구 그대로.
- 비차단 관찰(098 디자인 점검으로 넘김): ① 마우스 오른쪽 버튼 누르고 떼기도 상세에서 한 번 이동한다(T10 메모 ①, 계약에 버튼 규칙 없음) ② 개요 커서가 보기 창 위에 있어 그 2px은 누르기로 처리(T9 메모 ①, 스크린샷상 문제 없음) ③ 375px에서 위쪽 탭 줄이 가로로 잘려 보임 — 셸(B) 쪽 스크롤 탭이며 문서 넘침 0px. ④ 합성 음량이 톱니라 10분 보기에서 삼각형으로 보임 — 데이터 모양.
- 확인 못 함: 실제 모바일 기기·실 YouTube 플레이어 재생 중 따라가기(흉내 플레이어는 재생 시각을 진행시키지 않음 — 따라가기는 AC-3·AC-13 단위 테스트로만 확인), Escape가 모달 안에서 겹치는지(T11 메모 ②, 결과 화면에 모달 없음).

태스크 검토
- T1 (`a5efa46`, AC-1): 계약 1절과 일치, 범위·트레일러 정상, 091 동작 불변. 전체 VERIFY는 Codex 보고(406건·커버리지 100%), 검토 때는 `waveform.test.ts`만 재실행(5 passed). 자세한 내용은 tasks.md T1.
- T2 (`b2e1f4b`, AC-2): 계약 1절과 일치, 범위·트레일러 정상, 중심 유지·양 끝 자름 확인. 검토 때 `waveform.test.ts`만 재실행(6 passed). 전체 게이트는 Codex 증거(총괄 확인): RED `detailSpans is not a function`, lint·typecheck 통과, vitest 80파일 407건, 커버리지 구문·분기·함수·라인 100%. 자세한 내용은 tasks.md T2.
- T3 (`ae22f2b`, AC-3): 계약 1절과 일치, 범위·트레일러 정상, 0%·90% 경계 포함·`null` 유지·양 끝 자름 확인. 검토 때 `waveform.test.ts`만 재실행(7 passed). 전체 게이트는 Codex 증거: RED `followViewStart is not a function`, lint·typecheck 통과, vitest 80파일 408건, 커버리지 구문·분기·함수·라인 100%. 자세한 내용은 tasks.md T3.
- T4 (`e36b48b`, AC-4): 계약 1절과 일치, 범위·트레일러 정상, x 자름·영상 끝 자름·`end − span` 자름·폭 0/음수 확인, 끌기 시간 기준은 `end`. 검토 때 `waveform.test.ts`만 재실행(8 passed). 전체 게이트는 Codex 증거: RED `timeAtX is not a function`, lint·typecheck 통과, vitest 80파일 409건, 커버리지 구문·분기·함수·라인 100%. 자세한 내용은 tasks.md T4.
- T5 (`9968e51`, AC-5): 계약 1절과 일치, 범위·트레일러 정상, 작은/큰 걸음·양 끝 자름·Home/End·처리 안 하는 키 `null` 확인. 검토 때 `waveform.test.ts`만 재실행(9 passed). 전체 게이트는 Codex 증거: RED `keyPreview is not a function`, lint·typecheck 통과(보고), vitest 80파일 410건, 커버리지 구문·분기·함수·라인 100%. 자세한 내용은 tasks.md T5.
- T6 (`1027dff`, AC-6): 계약 2절과 일치, 범위·트레일러 정상, viewBox·`preserveAspectRatio`·aria-label, 결측 빈칸, 최소 높이 2·세로 가운데 정렬, 라벨/미분류 색, 재생 경계 뒤 `opacity-50`(끝점과 같으면 dim 없음) 확인. 검토 때 `loudness-bars.test.tsx`만 재실행(1 passed). 전체 게이트는 Codex 증거: RED `Failed to resolve import "./loudness-bars"`, lint·typecheck 통과, vitest 81파일 411건, 커버리지 구문·분기·함수·라인 100%. 자세한 내용은 tasks.md T6.
- T7 (`a9f61bc`, AC-7): 계약 3절과 일치, 범위·트레일러 정상, 반올림(374.6 → 375)·`ResizeObserver` 없음/요소 없음 `null`·언마운트 `disconnect` 1번 확인. 검토 때 `use-element-width.test.tsx`만 재실행(1 passed). 전체 게이트는 Codex 증거: RED `Failed to resolve import "./use-element-width"`, lint·typecheck 통과, vitest 82파일 412건, 커버리지 구문·분기·함수·라인 100%. 자세한 내용은 tasks.md T7.
- G1: B `01857a0` + T11 작업 diff 기준 `segment-timeline.tsx` 변경 없음, `currentTime`(초·`null`)·`onSeek(seconds)` 의미 같음(호출 쪽은 `playback.time`으로 값 출처만 바뀜). 자세한 내용은 tasks.md 관문 G1. T13 전 재확인: B `2b5ae14` + 미커밋 변경 기준 같은 결론(seek 때 `playback.time`을 바로 갱신하는 점만 메모).
- T9 (`41a3f8b`, AC-9): 계약 4절 포인터 규칙과 일치, 범위·트레일러 정상, 누르기 4px 문턱(≤4 이동·도중 4px 초과면 0번)·창 끌기 `panViewStart`·`onSeek` 없으면 누르기 0번·cancel/lostpointercapture 0번·다른 포인터 무시·마커 pointerdown 전파 차단(한 번 이동) 확인. 검토 때 `waveform-overview.test.tsx`만 재실행(3 passed). 전체 게이트는 Codex 증거: RED 2 failed, lint·typecheck 통과, vitest 83파일 415건, 커버리지 구문·분기·함수·라인 100%. 자세한 내용은 tasks.md T9.
- T12 (`004f055`, AC-12): 계약 5절 호버와 일치, 범위·트레일러 정상, 082 말풍선 클래스·5~95% 자름, `labelAt`/"미분류", 원본 `loudness[floor(t)]`(0 표시·배열 밖 생략), 누름·드래그 중 말풍선 없음, 읽기 전용에서도 호버 확인. 검토 때 `waveform-detail.test.tsx`만 재실행(5 passed). 전체 게이트는 Codex 증거: RED 1 failed, lint·typecheck 통과, vitest 84파일 420건, 커버리지 100%. 자세한 내용은 tasks.md T12.
