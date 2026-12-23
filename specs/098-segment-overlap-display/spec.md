---
id: "098"
title: 겹친 구간 표시 — 배타 색·분류 띠·겹친 라벨 말풍선·미분류·영상 길이 기준 비율 (C/D 화면 연동)
status: Done
milestone: Post-MVP
domains: [UI, SEG]
prd: [FR-14, FR-20, FR-26, NFR-08, NFR-10]
depends_on: ["082", "090", "097", "103"]
---

# 098 겹친 구간 표시

> C(파형) 담당 화면 전환. 기준 `integration/frontend-waveform` `e3e7528`(103 Done). 근거: 원 위임서 B·C·D절, 097 contract 7절·검증 기록 비차단 관찰,
> 103 contract 6절·HANDOFF, 090 contract 1·7절(재생 제어·공용 정의), D 092 contract 1·5·6절(`../segmentation-evaluation` `6dd9b61`, 읽기 전용).
> 계산은 103이 검토를 마친 `EXCLUSIVE_PRIORITY`·`labelsAt`·`exclusiveLabelAt`·`segmentCoverage`·`percentOf`를 **import만** 한다.
> `frontend/src/lib/segments.ts`·`segments.test.ts`(D 소유)와 백엔드는 이 스펙에서 한 줄도 바꾸지 않는다.

## 배경

- 백엔드 구간은 겹친다(같은 라벨끼리, 다른 라벨끼리, 영상 끝 넘김). Dev 분석 1은 라벨별 합 27,968초가 영상 21,845초보다 6,123초 길었다(위임서 D).
- 지금 화면은 이를 모른다.
  - 막대 색은 `labelAt`(배열에서 처음 찾은 구간) — 겹친 시각의 색이 API 응답 순서에 따라 달라진다(`waveform-overview.tsx:25`, `waveform-detail.tsx:29`).
  - 말풍선은 한 라벨만 보인다(`waveform-detail.tsx:23`, `segment-timeline.tsx:88`). 겹쳐서 "가창 + 대화"인 시각을 알 길이 없다.
  - 비율 칸은 `segmentShares`(분모 = 구간 길이 합)라 겹친 시간을 두 번 세고 영상 길이·미분류를 모른다(`segment-timeline.tsx:177`). 길이를 몰라도 숫자가 나온다.
  - 음량 없는 082 칸 막대는 겹친 구간을 배열 순서로 덧칠한다(`segment-timeline.tsx:120-131`).
- 097 화면 대조(T15)의 비차단 관찰: 마우스 오른쪽 버튼으로도 이동한다, 터치에서는 말풍선이 없다, 길게 누르기, 320·375px 높이·범례 줄바꿈, 막대별 라벨 계산 비용.
- 말풍선은 `whitespace-nowrap`에 5~95% 고정이라, 라벨이 여럿 붙으면 좁은 화면에서 카드 밖으로 나갈 수 있다.

## 사용자 스토리

- 결과 화면을 보는 사람으로서, 한 시각에 가창과 대화가 함께 감지됐으면 둘 다 보고 싶다. 막대 색은 하나라도 어느 라벨이 겹쳤는지 띠로 보고 싶다.
- 비율은 **영상 길이 기준**이고, 겹친 시간을 두 번 세지 않으며, 아무 분류도 없는 시간은 "미분류"로 따로 보고 싶다. 길이를 모르면 지어낸 숫자 대신 "—"를 보고 싶다.
- 키보드·터치 사용자로서, 미리보기 위치의 라벨을 호버 없이 알고 싶다. 마우스 오른쪽 버튼(메뉴 열기)으로 영상이 움직이지 않으면 좋겠다.

## 요구사항

- R1. **배타 색.** 개요·상세 막대 색 = 그려진 막대 가운데 시각(분모는 실제 막대 수 `values.length` — SVG 위치·재생 흐림과 같은 기준)의 `exclusiveLabelAt`(우선순위 singing → humming → bgm → talk), 없으면 `UNCLASSIFIED_FILL`. 입력 순서와 무관하다.
  음량 없는 082 칸 막대는 구간을 그대로 그리되 쌓임 순서(`z-index`)를 우선순위로 정해 겹친 곳 맨 위가 배타 라벨이 되게 한다. (FR-26)
- R2. **분류 띠.** 음량 경로에서 개요와 상세 사이에 라벨마다 한 줄(우선순위 순, 구간이 하나라도 있는 라벨만)을 그린다. 각 줄은 그 라벨 구간을 상세 보기 범위로 잘라
  같은 라벨끼리 합쳐 그린다. 다른 라벨 겹침은 두 줄에 함께 보인다. 장식이며(`aria-hidden`) 정보는 말풍선·값 글자로도 준다. (FR-14, FR-26)
- R3. **겹친 라벨 전부.** 상세 호버 말풍선, 상세 미리보기(끌기·키보드) 말풍선, 상세 슬라이더 `aria-valuetext`, 082 칸 막대 말풍선은 `labelsAt` 전부를 우선순위 순
  `" + "`로 잇는다. 없으면 "미분류"(082 경로의 "분류 안 됨"도 "미분류"로 통일). 겹친 시간 자체를 따로 표시하지 않는다. (FR-26, 접근성)
- R4. **말풍선이 카드 밖으로 나가지 않음.** 말풍선은 포인터 위치 비율에 따라 왼쪽 맞춤(< 1/3)·가운데(1/3~2/3)·오른쪽 맞춤(> 2/3)으로 붙고 최대 폭은 파형 폭의 66%,
  넘치면 줄바꿈(한글 단어 단위)한다. (NFR-08)
- R5. **영상 길이 기준 비율.** 비율 칸 = `percentOf(exclusiveSeconds[label], D)`(`segmentCoverage`), 범례 순서(가창·허밍·대화·BGM) 그대로. 미분류가 0초보다 크면(1e-9 초과)
  "미분류 N%" 칸을 덧붙인다(0%여도 보임). 합 보정·최소 1% 올림 없음. 하단 문구 "영상 길이 기준". (FR-14, NFR-10)
- R6. **길이 결측.** `durationSeconds`가 `null`·0 이하·유한하지 않으면(`segmentCoverage` = `null`) 네 칸 모두 "—", 미분류 칸 없음, 문구 "영상 길이를 몰라 비율을 계산하지 않았어요".
  구간 길이 합 같은 다른 분모로 대신하지 않는다. 띠·막대 색은 그대로 그린다. (NFR-10)
- R7. **범례 미분류.** 음량 경로 범례 맨 뒤에 "미분류"(점 `bg-outline-variant`)를 둔다. 082 칸 막대 경로는 미분류가 빈 바탕이라 범례를 바꾸지 않는다. (FR-14)
- R8. **주 버튼만 이동.** 개요·상세에서 `pointerType === "mouse"`이고 `button !== 0`인 `pointerdown`은 무시한다(이동·창 끌기·미리보기 0번). 브라우저 메뉴(`contextmenu`)는 막지 않는다.
  터치·펜은 097 R9 `touch-pan-y`이고, **짧은 탭과 끌기는 놓을 때 한 번 이동, 길게 누르기는 0번 이동**이다 — 길게 누르기 = `pointerType`이 `"touch"`·`"pen"`이고
  누른 뒤 `LONG_PRESS_MS`(500ms) 이상 지났으며 그동안 누른 x에서 `TAP_SLOP_PX`(4px) 넘게 움직인 적이 없는 누름(contract 3.3절). 움직인 뒤에는 오래 걸려도(느린 끌기) 끌기다.
  상세는 누르는 동안 미리보기 말풍선을 그대로 보여 주고(라벨 확인), 놓으면 지운다. 마우스·키보드 동작은 바뀌지 않는다. 상세에 `[-webkit-touch-callout:none]`을 더해 길게 누르기 말풍선 메뉴를 줄인다. (FR-20, NFR-08)
- R9. **렌더 비용.** 막대 라벨은 `useMemo`로 (구간, 막대 수, 범위)가 바뀔 때만 다시 계산한다 — 재생 폴링(500ms)으로 `currentTime`만 바뀌면 `exclusiveLabelAt`를 다시 부르지 않는다.
  띠 구간과 `segmentCoverage`도 같은 방식으로 메모한다. 칸 목록 캐시 export는 만들지 않는다(필요하면 화면 점검 뒤 D에 요청). (NFR-10)
- R10. **보존.** 막대 높이 = 원본 음량(`aggregateBars`, 절대 척도), 말풍선 음량 = 원본 1초 값. 플레이어는 B의 하나뿐이며 한 동작에 `onSeek` 최대 한 번(097 R4).
  `SegmentTimeline` props·`result-area.tsx`(B)·`segments.ts`(D)·백엔드·API·의존성은 바꾸지 않는다. 기존 게이트(lint·typecheck·커버리지 100%·build·기존 e2e)를 유지한다. (FR-20, NFR-08)

## 수용 기준

| ID | 수용 기준 (Given / When / Then) | 요구사항 | 티어 |
|---|---|---|---|
| AC-1 | `laneIntervals`: contract 1.1절 표(F1 0~25.4·10~13 창, 맞닿음 합치기, 길이 0·`NaN` 제외, 입력 순서 무관) 값 그대로 | R2 | unit |
| AC-2 | `tooltipAnchor`: −0.1 → `{0, start}`, 0.25 → `{25, start}`, 1/3 → `{33.33…, center}`, 0.5 → `{50, center}`, 0.75 → `{75, end}`, 1.2 → `{100, end}`; `TOOLTIP_ALIGN`·`TOOLTIP` 문자열이 contract 1.2절과 같다 | R4 | unit |
| AC-3 | `describeLabels`: `[]` → "미분류", `["singing"]` → "완곡 가창", `["singing","bgm","talk"]` → "완곡 가창 + BGM + 대화/소통"(받은 순서 그대로) | R3 | unit |
| AC-4 | `SegmentLanes` F1·`from` 0·`to` 25.4: `aria-hidden` 컨테이너, 줄 `data-lane` 순서 singing·humming·bgm·talk(humming 줄은 비어 있음), 각 줄 span left/width가 contract 2절 표와 같다(소수 3자리); 같은 라벨 겹침 talk 10–15·14–16이 span 하나 | R2 | unit |
| AC-5 | 개요: 끝 240초·`[talk 0–240, singing 120–240]`(배열 순서 talk 먼저)·막대 240 → 120초 앞 `fill-outline`, 뒤 `fill-secondary`(배타); 짧은 끝 100초·`[talk 0–100, singing 50–100]` → 막대 100개, 50초 경계(rect[49] outline·[50] secondary). 상세: 끝 100 같은 구간, 보기 `{0, 100}`·`{0, 50}`·0이 아닌 시작 `{25, 50}`에서 그려진 막대 가운데 기준 50초 경계. `currentTime`만 바꿔 다시 그리면 `exclusiveLabelAt` 추가 호출 0번, 구간 배열·보기를 바꾸면 막대 수만큼 다시 호출 | R1, R9 | unit |
| AC-6 | 개요·상세에서 `pointerType: "mouse"`·`button` 2 또는 1로 누르고 떼면 `onSeek`·`onViewChange` 0번·미리보기 없음·캡처 없음; 같은 좌표 `button` 0(마우스)·`pointerType: "touch"`는 지금처럼 한 번 이동; `contextmenu`는 `defaultPrevented` 아님; 상세 루트에 `[-webkit-touch-callout:none]` | R8, R10 | unit |
| AC-7 | 상세 호버: 겹친 시각에서 "{시각} · 완곡 가창 + 대화/소통 · 음량 n", 라벨 없음 "· 미분류", 말풍선 `style.left` = `tooltipAnchor` 값·정렬 클래스·`TOOLTIP` 클래스; 기존 호버 문구 그대로 | R3, R4, R10 | unit |
| AC-8 | 상세 미리보기(끌기·키보드): 말풍선 "{시각} · {describeLabels}", `aria-valuetext`도 같은 글자, 앵커 규칙 적용, 음량 글자 없음 | R3, R4 | unit |
| AC-9 | `SegmentTimeline` 음량 경로: 개요와 상세 사이 `segment-lanes`가 상세 보기 범위를 따라 바뀐다(contract 4.1절 값), 범례 5개 맨 뒤 "미분류"·`bg-outline-variant`; 음량 없는 경로 범례는 4개 그대로 | R2, R7 | unit |
| AC-10 | 비율 칸: SEGMENTS·D 1200 → 50·8·25·17%, 미분류 칸 없음, `sm:grid-cols-4`, "영상 길이 기준"; D 2400 → 25·4·13·8%·미분류 50%, `sm:grid-cols-5`; F1·D 25.4 → 88·0·2·4%·미분류 6%; 가창 0–3599.9·D 3600 → 100%·미분류 0%(칸 보임); D `null` → "—" 네 칸, 미분류 없음, "영상 길이를 몰라 비율을 계산하지 않았어요" | R5, R6 | unit |
| AC-11 | 082 칸 막대(음량 없음): `[talk 0–600, singing 300–900]`에서 칸 span `zIndex` talk 1·singing 4, 커서 `z-[5]`; 말풍선 450초 "07:30 · 완곡 가창 + 대화/소통", 빈 곳 "미분류", 앵커 규칙(0.25 → left 25%·왼쪽 맞춤, 0.75 → 75%·오른쪽 맞춤) | R1, R3, R4 | unit |
| AC-12 | E2E(합성 겹침 고정 입력, 실 YouTube·네트워크 없음): 비율 칸 50·4·4·13·미분류 29%와 "영상 길이 기준", 띠 4줄, 상세 겹친 시각 호버 "완곡 가창 + 대화/소통", 오른쪽 클릭 `seekTo` 0번 뒤 왼쪽 클릭 정확히 1번; 길이 `null` 응답이면 "—" 네 칸과 결측 문구; 320px에서 문서 가로 넘침 0px | R1~R8, R10 | e2e |
| AC-13 | 화면 대조(Claude): 320·375·390·768·1024·1280·1440·1920 × 라이트·다크, 기준 `e3e7528`과 이후의 스크린샷 쌍; 가로 넘침 0px, 양 끝·가운데 말풍선이 카드 안, 범례·비율 칸 줄 수와 카드 높이 변화 기록, BGM 띠 식별 가능, 키보드(Tab·←/→·Enter 한 번)·터치 흉내(끌기 말풍선 라벨, 길게 누르기 이동 0번) | R2~R8 | 화면 |
| AC-14 | 비용·회귀(Claude): 합성 863구간·21,846초 음량으로 재생 흉내 30초 동안 긴 작업(>50ms) 수와 `currentTime` 리렌더 시간 기록; 전체 게이트(lint·typecheck·vitest 커버리지 100%·build·Playwright 전체) 통과; 범위 diff가 contract 7절 파일뿐이고 `segments.ts`·`segments.test.ts`·백엔드 0줄; 컴포넌트에서 `labelAt`·`segmentShares` import 0건 | R9, R10 | 전체 + 검토 |
| AC-15 | 가짜 타이머(`vi.useFakeTimers`)로: 상세·개요에서 `pointerType` `"touch"`·`"pen"` 누름을 `LONG_PRESS_MS`만큼 흘리고 4px 이내에서 놓으면 `onSeek`·`onViewChange` 0번(상세는 누르는 동안 미리보기 보임·놓으면 없음, 캡처 해제); `LONG_PRESS_MS − 1`에서 놓으면 지금처럼 한 번 이동; 오래 누른 뒤 4px 넘게 움직인 느린 끌기(상세)는 놓을 때 한 번; 4px 넘게 움직였다 제자리로 돌아온 누름(상세)도 끌기로 한 번; 마우스 주 버튼은 오래 눌러도 한 번; 개요 창 길게 누른 뒤 끌기는 지금처럼 이동만; 놓은 뒤 남은 타이머 0개 | R8, R10 | unit |
| AC-16 | E2E(합성 겹침 고정 입력, 터치 문맥 375px, CDP 터치): 상세 짧은 탭 `seekTo` 정확히 1번, 상세·개요 900ms 길게 누르기 각 0번(1.5초 기다린 뒤), 상세 700ms 누른 뒤 끌기 정확히 1번 | R8 | e2e |

## 계약

[contract.md](contract.md). 계산 정의 원본: 103 contract 1~2절(=D 092 1~2·6절). 공용 재생 계약: 090 contract 1절(`seek` 하나, `currentTime` 500ms 폴링).

## 범위 밖

- `segments.ts`·`segments.test.ts` 편집 — D 소유. `labelAt`·`segmentShares` 삭제는 이 스펙이 마지막 호출부를 옮긴 뒤 **D가 별도 태스크로**(HANDOFF "D로 넘기는 것").
- 칸 목록 캐시 export(`exclusiveLabelAt` 일괄 계산) — R9 메모로 충분하지 않다고 AC-14가 보이면 그때 D에 요청.
- 겹친 시간(`multiLabelSeconds`)·합집합 시간 숫자 표시 — 097 7절 결정(따로 표시하지 않음).
- 0.1초 음량 해상도(091 후속), 백엔드·API·DB, 트랙 점수 문구(B), 375px 위쪽 탭 줄 잘림(B 셸, 097 관찰 ③).
- 픽셀 비교 시각 회귀 테스트(`toHaveScreenshot`) — 저장소에 기준 이미지 체계가 없고 OS·폰트마다 달라 게이트로 쓰지 않는다. 대신 AC-13 스크린샷 쌍과 AC-12 구조·넘침 검사.
- `specs/README.md` 현황 행·도메인 계약 `segmentation.md` — 공용 문서, 통합 때 총괄.

## 미결 사항

없음. 설계 결정(이 스펙에서 확정, 바꾸려면 contract를 먼저 고친다):
1. 띠 위치 = 개요와 상세 사이, 상세 보기 범위로 자름(097 7절). 개요에는 띠를 두지 않는다(높이·비용).
2. 미분류 칸 표시 기준 = `unclassifiedSeconds > 1e-9`(103 6절 부동소수 잔여 제외), 반올림 0%여도 보임 — 숨기면 "다 분류됐다"로 읽혀 정직하지 않다.
3. 082 경로는 범례를 바꾸지 않고 쌓임 순서만 우선순위로 — 097 R8 "082 경로 그대로"를 최소한으로 깨는 방법. 신뢰도 투명도가 있으면 아래 색이 비칠 수 있고, 정확한 라벨은 말풍선이 준다.
4. 말풍선 문구 "분류 안 됨" → "미분류" 통일(범례·비율 칸과 같은 말).

## 검증 기록

**spec-verify 재검증 2026-12-23 (Claude, T19) — 판정: 통과, 상태 Done.** 대상 HEAD `b54710a`(T18 검토 기록), 재개 범위 `4b3c975..b54710a`.
T15 원문(`.agent-reports/098-T15/`)은 그대로 두고, 새 측정은 `.agent-reports/098-T19/`(로그·`findings.jsonl`·스크린샷 6장), 스크립트는 `.agent-reports/098-T19-prep/`(`run.py`·`t19.spec.ts`·`pw-t19.ts`)에 따로 둔다(gitignore).

격리: 실행 전 워크트리 깨끗함·Node 22.24.0·`corepack pnpm@10.30.1` 오프라인, Windows·WSL 3000/8000/8099 리스너 없음, 워크트리 `data/e2e.db`·`setlister.db` 없음(존재 확인만).
`git archive HEAD`(`get-tar-commit-id` = `b54710a…`, tar sha256 `f48723e6…`)를 WSL 새 폴더 `snap-full`·`snap-t19`에 풀어 단계마다 새 `data/`·새 `e2e.db`, `.venv`는 `uv.lock`·`pyproject.toml` `cmp` 일치 확인 뒤 복사(설치 없음).
측정 빌드는 같은 tar의 `frontend/` + `node_modules` 연결, `next build --webpack`(T15와 같은 번들러). 합성 고정 입력(contract 8절)·YouTube 흉내만, 외부 요청 0건.
`data/e2e-mail`(0파일)·`frontend/e2e/.auth`(1파일)는 단계마다 옆으로 옮겼다가 `finally`에서 되돌리고 sha256 전부 같음을 단언(내용 출력 없음, `user.json` 해시 실행 전후 동일). 단계 전후·마감 리스너 0, 워크트리 DB 없음(`runner.log`·`teardown.log`).

**테스트 파이프라인 — 프런트엔드(고정 순서, 워크트리 HEAD)**
- `pnpm lint` exit 0 · `pnpm typecheck` exit 0
- `pnpm test --pool forks --maxWorkers 2` — Test Files 88 passed (88), Tests 483 passed (483). 커버리지 Statements 100% (1676/1676), Branches 100% (1480/1480), Functions 100% (474/474), Lines 100% (1452/1452).
- `pnpm build` exit 0 (Turbopack)
- Playwright 전체 — `Running 50 tests using 1 worker`, **50 passed** (3.5m), `segment-overlap.spec.ts` #29·#30·#31(T18 터치) 포함.
  첫 시도는 하네스가 `--config`를 상대 경로로 넘겨 Playwright가 설정 파일을 못 찾고 테스트 0건으로 끝났다(`frontend-5-playwright-attempt1-config-path.log`, 제품 무관) → 절대 경로로 고쳐 같은 새 스냅숏으로 재실행.

**재측정(contract 9절 "재개(T19)", AC-13 터치·마우스·키보드)** — `t19.spec.ts` 4건 통과(터치 375·1440, 마우스·키보드 1440·375). 모든 수는 동작 뒤 1.5초 기다린 `seekTo` 증가량(늦은 중복 포함).
터치는 CDP 원시 `Input.dispatchTouchEvent`와 `Input.synthesizeTapGesture`(900ms) 두 방식, 375px는 `isMobile`·`hasTouch`, 1440px는 `hasTouch`. 두 폭 같은 결과:

| 동작 | 375 | 1440 |
|---|---|---|
| 상세 끌기 20%→75%(끌기 중 / 놓은 뒤), 말풍선 | 0 / 1, "07:30 · 완곡 가창 + 대화/소통" | 0 / 1, "06:56 · 완곡 가창 + 대화/소통" |
| 상세 짧은 탭 50% | 1 | 1 |
| 상세 원시 터치 900ms 길게 누르기 | **0**, 누르는 동안 미리보기 1개·"05:00 · 완곡 가창 + 대화/소통", 놓은 뒤 미리보기 0 | **0**, 같음 |
| 상세 `synthesizeTapGesture` 900ms | **0** | **0** |
| 길게 누른 뒤 짧은 탭(초기화) | 1 | 1 |
| 상세 700ms 누른 뒤 끌기(끌기 중 / 놓은 뒤) | 0 / 1, 말풍선 라벨 있음 | 0 / 1 |
| 개요 창 밖 원시 터치 900ms | **0** | **0** |
| 개요 창 밖 `synthesizeTapGesture` 900ms | **0** | **0** |
| 개요 같은 창 밖 지점 짧은 탭(대조) | 1 (900초) | 1 (≈900초) |
| `scrollX` · 콘솔 오류 · `[-webkit-touch-callout:none]` | 0 · 0 · 있음 | 0 · 0 · 있음 |

개요 누름 지점 DOM 판정(`elementFromPoint` + 기록한 `pointerdown` 대상): T18의 x 5%는 기본 보기(창 0–50%)에서 **창 위**다 — 375px 점 (48.5, 276.9)·1440px 점 (370.4, 498) 모두 `div[overview-window]`, `pointerdown` 대상 `overview-window`(창 끌기 경로라 원래 0번).
그래서 창 밖 측정은 창과 개요 사이 넓은 빈 구간의 가운데를 매번 다시 골라 판정했다: 375px (264.8, 276.9) = 개요 폭 75%, 창 [33, 187.5]px 밖(빈 폭 154.5px), 1440px (782.3, 498) = 75%, 창 [341, 635.2]px 밖(294.2px).
두 점 모두 맨 위 요소 `rect`(막대)·`isWindow` false, `pointerdown` 대상 `waveform-overview`·`pointerType` touch. 같은 점의 짧은 탭이 1번 이동해 이 지점이 실제 이동 경로임을 대조했다.
→ T18 e2e의 개요 x 5% 단언은 창 끌기를 재므로 "창 밖 길게 누르기" 구분력은 없고(비차단, 제품·테스트 고치지 않음), 창 밖 길게 누르기 0번은 이 재측정과 T17 단위 테스트가 보인다.
`synthesizeTapGesture`는 이 환경에서 `pointerdown`·`pointerup`만 내고 `pointercancel`·`contextmenu`가 없다 — 즉 0번은 플랫폼 취소가 아니라 contract 3.3절 타이머 규칙에서 나온다.

마우스·키보드(1440·375, T15와 같은 값): Tab 13번에 슬라이더, ←/→ 뒤 `aria-valuetext` = 미리보기 "03:40 · 완곡 가창", 화살표 중 0번, Enter 정확히 1번(220초); 상세·개요 오른쪽 0번·미리보기 0, `contextmenu` 막지 않음 `[false, false]`;
상세 왼쪽 클릭 1번(450초); 끌기 중 0·놓은 뒤 1번("08:00 · 완곡 가창 + 대화/소통"); 가운데 버튼 0번; 개요 x 95% 클릭 1번(1140초, 판정 창 밖 `rect`/`svg`). 추가: 마우스 900ms 길게 누르기 상세 1번·개요 창 밖(판정 `rect`) 1번 — 마우스는 그대로(AC-15 마우스 행).
렌더·레이아웃 경로는 `4b3c975..HEAD`에서 gesture ref·타이머만 바뀌어 폭 행렬·비용 측정은 contract 9절대로 다시 하지 않았다(T15 값 유지).

**범위(AC-14 재확인, `.agent-reports/098-T19/scope-review.log`)** — `git diff --stat 4b3c975..HEAD` 제품·테스트 6파일 전부 contract 7절 재개 행 안(`waveform.ts` +2 상수만, 상세·개요와 그 테스트, `segment-overlap.spec.ts` +41 −0);
`e3e7528..HEAD` 11파일 전부 7절 표 안. `segments.ts`·`segments.test.ts`·`loudness-bars.tsx`·`result-area.tsx`·`ui.ts`·`globals.css`·백엔드·`package.json`·락파일 0줄, 기존 e2e는 `segment-overlap.spec.ts`(098 새 파일)만.
기존 테스트 본문 0줄 변경(`waveform-detail.test.tsx`의 −1은 import 줄 `TOOLTIP` → `LONG_PRESS_MS, TOOLTIP`). `agent_scope.py --range` `4b3c975..HEAD`·`f91f40f..HEAD`·`e3e7528..HEAD` 각 exit 0. 컴포넌트 `labelAt`·`segmentShares` 0건.

**AC-15·16 대조** — AC-15: `waveform-detail.test.tsx`·`waveform-overview.test.tsx` `keeps a touch long press from seeking`(위 483건에 포함, T16·T17 검토 기록). AC-16: e2e `tells a touch long press from a tap and a drag`(위 50건 #31) — 브라우저 수는 이 재측정과 일치.

**남은 것** — 098 안 없음. 비차단: T18 e2e 개요 x 5%가 창 위 누름(위), 라이트 BGM 대비(T15), 실기기 길게 누르기 메뉴는 미확인(흉내만). 098 밖 D: `labelAt`·`segmentShares` 삭제. `specs/README.md` 현황 행은 총괄.
임시 폴더 `%TEMP%\t19vb54710a`·WSL `~/.orca-scratch/t19vb54710a`는 저장소 밖에 남김.

**재개 (2026-12-23, 설계 정정)** — 아래 첫 spec-verify의 "통과"는 **철회한다.** AC-13과 contract 9절 마지막 줄은 터치 흉내 "길게 누르기 이동 0번"을 요구하는데 T15 측정은 1번이었다
(기준 빌드도 1번). 기준과 같다는 것은 AC를 면제하지 않으며, R8 "터치 = 놓을 때 한 번"과 AC-13의 충돌은 결함을 받아들일 근거가 아니라 스펙 모호함이었다. 해소: R8에 길게 누르기 규칙을 더하고(contract 3.3절),
AC-15(단위)·AC-16(E2E)을 더해 T16~T18(Codex)로 구현하고 T19(Claude)가 AC-13 터치 항목·영향 측정·전체 게이트를 다시 본다. 그때까지 상태 In Progress, AC-13은 미충족이다.
그 밖 AC-1~12·14 결과와 아래 기록은 `4b3c975` 기준 사실로 유지하고, T19가 고친 빌드에서 게이트·회귀를 다시 확인한다.

**spec-verify 2026-12-23 (Claude, T15 포함) — 철회됨(위 "재개"). 당시 판정: 통과(아래 "확인 못 함" 1항목 명시).** 커밋 범위 `78fff42..4b3c975`(첫 구현 T1 `393ee2f`의 부모 ~ T14 검토 기록), 화면 대조 기준 `e3e7528`.
원문 로그·스크린샷·측정값은 `.agent-reports/098-T15/`(gitignore), 스크립트는 `.agent-reports/098-T15-prep/`(RUNBOOK·`t15.spec.ts`·`synthetic.ts`).

격리 환경: 워크트리 `4b3c975` 깨끗한 상태, Node 22.24.0, `corepack pnpm@10.30.1` 오프라인. 백엔드는 WSL 새 디렉터리에 단계마다 `git archive 4b3c975`(`get-tar-commit-id` 일치, tar sha256 동일)
— `e3e7528..4b3c975`에서 `src`·`tests`·`pyproject.toml`·`uv.lock`·`package.json`·락파일 0줄이라 기준·이후 빌드에 같은 백엔드. 098-T14의 `.venv`를 복사(`uv.lock`·`pyproject.toml` `cmp` 일치, editable 경로를 새 `src`로, `setlister.__file__` 확인).
단계마다 새 `e2e.db`, 합성 입력만, 실 YouTube·외부 네트워크 없음(외부 요청 0건 기록). 실행 전후 Windows·WSL 3000/8000/8099 리스너 없음, `data/e2e-mail` 비어 있음(전후 동일).
`frontend/e2e/.auth/user.json`은 e2e globalSetup이 실행마다 새로 쓰는 시험용 세션이라 내용이 바뀌었다(실행 전 바이트를 따로 보관하지 않아 그대로 되돌리지 못함, 다음 e2e 실행이 다시 씀).

**테스트 파이프라인 — 프런트엔드(고정 순서)**
- `pnpm lint` exit 0 · `pnpm typecheck` exit 0
- `pnpm test --pool forks --maxWorkers 1` — Test Files 88 passed (88), Tests 481 passed (481). 커버리지 Statements 100% (1659/1659), Branches 100% (1462/1462), Functions 100% (472/472), Lines 100% (1438/1438).
- `pnpm build` exit 0 (워크트리, Turbopack)
- Playwright 전체 — `Running 49 tests using 1 worker`, 49 passed (3.6m). `segment-overlap.spec.ts` #29·#30 포함.
- 백엔드: 이 범위 변경 0파일이라 미실행(API·DB 변경 없음). 백엔드 런타임은 위 Playwright 49건에서 실제 서버로 확인.

**수용 기준 대조** (단위 테스트는 위 481건 실행에 포함, 이름은 `git grep`으로 파일 위치 확인)

| AC | 테스트 | 결과 |
|---|---|---|
| AC-1 | `waveform.test.ts` clips and merges one label's segments into lane intervals | 통과 |
| AC-2 | `waveform.test.ts` anchors a tooltip inside the waveform | 통과 |
| AC-3 | `waveform.test.ts` describes the labels at a moment | 통과 |
| AC-4 | `segment-lanes.test.tsx` draws one lane per present label in priority order | 통과 |
| AC-5 | `waveform-overview.test.tsx` colours bars by the exclusive label and memoises them · labels a short overview at the centres of the bars it draws · `waveform-detail.test.tsx` colours bars by the exclusive label and memoises them | 통과 |
| AC-6 | `waveform-overview.test.tsx` ignores secondary mouse buttons · `waveform-detail.test.tsx` ignores secondary mouse buttons and keeps touch drags | 통과 |
| AC-7 | `waveform-detail.test.tsx` lists overlapping labels in the hover tooltip | 통과 |
| AC-8 | `waveform-detail.test.tsx` names the labels at the preview for touch and keyboard | 통과 |
| AC-9 | `segment-timeline.test.tsx` shows segment lanes and the unclassified legend with loudness | 통과 |
| AC-10 | `segment-timeline.test.tsx` shows shares of the video length with unclassified time · shows the measured shares | 통과 |
| AC-11 | `segment-timeline.test.tsx` stacks overlapping blocks by priority and lists their labels · shows a time and label tooltip on hover | 통과 |
| AC-12 | e2e `segment-overlap.spec.ts` shows overlapping segments, unclassified time and seeks with the primary button · shows dashes without a video length | 통과 |
| AC-13 | T15 화면 대조(아래) · T19 터치·마우스·키보드 재측정(위 "재검증") | T15 시점 **미충족**(길게 누르기 1번) → T19에서 **통과**(길게 누르기 두 방식 모두 0번) |
| AC-14 | T15 비용·회귀(아래) | 통과 |

**계약 대조** — 7절 변경 파일: `git diff --stat e3e7528..4b3c975` 11파일 전부 7절 표 안(+756 −54). `segments.ts`·`segments.test.ts`·`loudness-bars.tsx`·`result-area.tsx`·`ui.ts`·`globals.css`·백엔드·`package.json`·락파일·기존 e2e 0줄.
`scripts/agent_scope.py --range e3e7528..4b3c975` exit 0. 컴포넌트(`frontend/src/components`)의 `labelAt`·`segmentShares` 0건 — 남은 곳은 `segments.ts` 정의와 `segments.test.ts`뿐(D 소유).
3.2절 상세(`useMemo` 키·`values.length` 분모·`start` 포함·주 버튼 규칙·`[-webkit-touch-callout:none]`·말풍선 앵커), 4.2절 비율 칸(1e-9·열 클래스·문구), 2절 띠(`aria-hidden`·우선순위 줄)는 코드와 일치. 5절 문구는 화면에서 그대로 보임.

**화면 대조(T15, AC-13)** — production 빌드 쌍(기준 `e3e7528`·이후 `4b3c975`, 각 `git archive` + 같은 `node_modules`; Turbopack이 바깥을 가리키는 `node_modules` 연결을 거부해 쌍 둘 다 `next build --webpack`으로 같은 번들러).
업로드 작업 + `/timeline` 가로채기, 입력 3종: contract 8절 고정(D 1200), 같은 구간·길이 `null`, 합성 Dev 규모(시드 98015, 구간 863·음량 21,846개·D 21,845.4, 라벨 합 24,295초, 같은 라벨 겹침 119·다른 라벨 겹침 271·끝 넘김 2, sha256 `e739db91…`).
폭 320·375·390·768·1024·1280·1440·1920 × 라이트·다크 = 16조합 × 3입력 × 2빌드 = 96 측정, 스크린샷(전체·카드·말풍선)은 `098-T15/{before,after}/shots`, 쌍 표 `098-T15/pairs.md`.
- 가로 넘침: 이후 48조합 전부 문서 0px, 카드 안 요소 중 화면 밖 0개, 콘솔 오류 0건(기준도 0px).
- 말풍선 경계(x = 2%·50%·98%): 이후 144건 전부 카드 안(기준은 96건이 카드 밖 — 양 끝 `whitespace-nowrap`·가운데 고정). 320px에서 2~3줄로 줄바꿈, 375px 이상 대부분 2줄.
- 비율 칸: 고정 입력 50·4·4·13·미분류 29%(기준은 구간 합 분모라 50·4·33·13%), 결측 "—" 네 칸과 결측 문구, 합성 67·2·20·8·미분류 3% = 103 `segmentCoverage` 계산값. 열 `sm:grid-cols-5`/결측 `-4`.
- 범례·비율 칸 줄 수와 카드 높이(고정 입력 라이트, 기준 → 이후): 320 590→703, 375·390 550→683, 768 504→563, 1024 520→583, 1280 464→523, 1440·1920 428→507px.
  이후 범례 줄 수 320~390·1024px 2줄, 768·1280px 이상 1줄; 비율 칸 320~390px 3줄(5칸 2열), 768px 이상 1줄. 라이트·다크 높이 차이 없음.
- 분류 띠: 줄 순서 singing·humming·bgm·talk(구간 있는 라벨만), 높이 4px(sm 6px). 최대로 축소하면 BGM 띠 span 보임(고정 1개, 합성 106개).
  BGM 띠는 보이지만 옅다 — 카드 바탕 대비 라이트 1.48:1·다크 2.01:1, 막대에서 BGM과 미분류 색 대비 라이트 1.16:1(비차단 관찰, 띠는 장식이고 라벨은 말풍선·값 글자가 준다).
- 키보드(1440·375): Tab 13번에 슬라이더, ←/→ 미리보기 말풍선 = `aria-valuetext` "03:40 · 완곡 가창", 화살표 중 `seekTo` 0번, Enter 뒤 1.5초 기다려도 정확히 1번.
- 마우스(1440·375, 각 동작 뒤 1.5초 기다린 수로 늦은 중복 확인): 상세 오른쪽 누르기 미리보기 0·`seekTo` 0번, 개요 오른쪽 0번, 가운데 버튼 0번, 앱이 `contextmenu`를 막지 않음;
  상세 왼쪽 클릭 정확히 1번, 끌기 중 0번·놓은 뒤 1번(말풍선 "08:00 · 완곡 가창 + 대화/소통"), 개요 창 밖 누르기 1번. 기준 빌드는 오른쪽 2번·가운데 1번 이동(R8 결함 재현).
- 터치 흉내(375, CDP): 끌기 중 말풍선 "06:57 · 완곡 가창 + 대화/소통"·`seekTo` 0번, 놓은 뒤 1번, 가로 스크롤 0, 상세에 `[-webkit-touch-callout:none]`.
  **확인 못 함 — 길게 누르기 0번:** 흉내 900ms 누름(원시 touch 이벤트와 `Input.synthesizeTapGesture` 둘 다)은 `pointerdown`·`pointerup`만 생기고 `contextmenu`·`pointercancel`이 없어, 앱이 R8대로 "놓을 때 한 번 이동"으로 처리해 1번 이동했다(기준 빌드도 1번).
  실제 기기의 길게 누르기 메뉴가 `pointercancel`을 내는지는 이 환경에서 확인할 수 없다. contract에는 길게 누르기를 이동과 구분하는 규칙이 없고(3.2절은 메뉴를 줄이는 클래스만), R8 "터치 = 놓을 때 한 번"과 맞는 동작이라 결함으로 보지 않았다 — 0번을 보장하려면 별도 스펙에서 누름 시간 규칙을 정해야 한다.
  → **정정(재개):** 이 판단은 틀렸다. AC-13이 0번을 요구하므로 미충족이며, 규칙은 별도 스펙이 아니라 이 스펙 contract 3.3절·T16~T19에서 정한다.

**비용·회귀(AC-14)** — 합성 입력, 1440 라이트, 재생 흉내(시계가 흐르는 YouTube 흉내, 500ms 폴링) 30초: 폴링 60번, 긴 작업(>50ms) **0건**(쉬는 10초도 0건),
폴링 → 화면 커밋(MutationObserver) p50 2.2ms·p95 8.9ms·최대 10.4ms, CDP TaskDuration +459ms·ScriptDuration +184ms/30초. 기준 빌드: 긴 작업 0건, p50 3.1·p95 12.1·최대 22.4ms.
막대 라벨 계산이 긴 작업 원인이 아니므로 D에 칸 목록 export를 요청하지 않는다(R9 메모로 충분). 전체 게이트는 위 파이프라인, 범위 diff는 위 계약 대조.

**남은 것** — 098 안: T16~T19(길게 누르기, 재개). 098 밖 D: `labelAt`·`segmentShares` 삭제(HANDOFF "D로 넘기는 것"). `specs/README.md` 현황 행은 총괄.
