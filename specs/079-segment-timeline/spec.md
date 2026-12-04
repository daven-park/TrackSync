---
id: "079"
title: 감지 구간 타임라인 (시안 _1 왼쪽 아래)
status: Done
milestone: Post-MVP
domains: [UI, SEG]
prd: [FR-14, FR-20, NFR-08, NFR-10]
depends_on: ["078"]
---

# 079 감지 구간 타임라인

## 배경
시안 `~/Downloads/tracksync_UI/_1`의 플레이어 아래에는 "전체 4시간 오디오 파형 & 감지 구간"과 범례(완곡 가창·짧은 허밍/후렴·대화/소통), 클릭 이동, 비율 카드가 있다.
지금 결과 화면은 구간 분류 결과를 전혀 보여 주지 않는다: `GET /timeline/{id}`가 이미 `segments`(시작·끝·라벨·점수, 015)를 주고 `job-view.tsx`가 가드로 받지만
`ResultArea`에 넘기지 않는다.

코드에서 확인한 사실:
- **파형은 만들 수 없다**: 처리 뒤 오디오를 지운다(004). 그래서 실제 파형 대신 **구간 막대**(라벨별 색 칸)를 그린다(백로그 결정).
- 라벨은 `singing`·`humming`·`talk`·`bgm` 네 가지(`db/models.py` `SegmentLabel`). 범례 이름은 [구간 분류 도메인 계약](../../docs/contracts/domains/segmentation.md)의 "범례" 열
  (완곡 가창·짧은 허밍/후렴·대화/소통)을 따르고, 계약에 범례가 없던 `bgm`은 "BGM"으로 이 스펙에서 정한다(도메인 계약 표 갱신).
- 구간은 영상 전체를 빈틈없이 덮지 않을 수 있다(분류 안 된 곳). 비율은 **분류된 시간 기준**으로 계산하고 그렇게 표기한다.
- e2e 환경의 분류기(`SETLISTER_SEGMENT_CLASSIFIER=stub`)는 구간을 만들지 않는다(`ingest/orchestrator.py` `stub_processor`). 수동 작업도 구간이 없다 → 구간이 없으면 카드를 숨긴다.

시안 요소 분류:
- **넣는다**: 구간 막대(라벨별 색), 범례, 시각 눈금(시작·1/4·1/2·3/4·끝), 현재 재생 위치 표시, 막대 클릭으로 그 시각 이동(플레이어가 있을 때), 라벨별 비율(분류된 시간 기준, 실측).
- **뺀다(NFR-10)**: 실제 오디오 파형(오디오 없음), 줌 레벨, "평균 인식 시간 2.4초"·"MR/반주 분리율"·"저작권 상태" 카드, "인스턴트 핑거프린트" 문구.

## 사용자 스토리
- 스트리머로서 4시간 방송에서 노래·토크가 어디 몰려 있는지 한눈에 보고, 그 자리를 눌러 바로 확인하고 싶다.
- 스트리머로서 방송에서 노래한 비율을 실제 값으로 알고 싶다.

## 요구사항
- R1. **비율 계산.** `segmentShares(segments)`가 라벨별 길이 합을 분류된 전체 길이로 나눈 백분율(정수 반올림)을 준다. 구간이 없으면 모두 0. (FR-14, NFR-10)
- R2. **막대.** 구간이 하나 이상이면 카드 "감지 구간"에 막대를 그린다. 각 구간은 `(시작 / 길이)%` 위치에 `(구간 길이 / 길이)%` 폭으로, 라벨 색으로 칠한다.
  길이는 `durationSeconds`, 없으면 가장 늦은 구간 끝. 구간이 없으면 카드가 없다. (FR-14)
- R3. **범례·눈금.** 범례 네 개(완곡 가창·짧은 허밍/후렴·대화/소통·BGM, 색 점)와 막대 아래 눈금 다섯 개(0·1/4·1/2·3/4·끝, `formatTimestamp`)를 보인다. (FR-14)
- R4. **현재 위치·이동.** 재생 중 위치(`currentTime`)가 있으면 막대 위에 세로 표시를 둔다. 플레이어가 있으면 막대를 누른 가로 위치의 시각으로 이동하고 안내 "막대를 누르면 그 시각으로 이동해요"를 보인다.
  플레이어가 없으면 막대는 보기만 한다. (FR-20)
- R5. **비율 줄.** 막대 아래에 라벨별 비율 네 칸과 "분류된 시간 기준"을 보인다. (FR-14, NFR-10)
- R6. **배치.** 유튜브 작업은 왼쪽 칸(플레이어·지금 재생 중 아래), 업로드 작업은 한 열의 맨 위에 놓인다. (FR-20)
- R7. **회귀.** 기존 이름·동작(재생 동기화·트랙 클릭 이동·편집)은 그대로다. (NFR-08)

## 수용 기준

| ID | 수용 기준 (Given / When / Then) | 요구사항 | 티어 |
|---|---|---|---|
| AC-1 | Given 구간 singing 0–600·talk 600–900·humming 900–1000·bgm 1000–1200, When `segmentShares`, Then `{singing: 50, humming: 8, talk: 25, bgm: 17}`; 빈 목록이면 모두 0 | R1 | unit |
| AC-2 | Given `timelineEnd(segments, 3600)` → 3600, `timelineEnd(segments, null)` → 가장 늦은 끝(1200), 빈 목록·null → 0 | R2 | unit |
| AC-3 | Given 길이 1200과 위 구간, Then 영역 "감지 구간"에 칸 4개가 각각 `left: 0%`·`50%`·`75%`·`83.33…%`와 폭 `50%`·`25%`·`8.33…%`·`16.66…%`이고 라벨 색 클래스를 갖는다 | R2 | unit |
| AC-4 | Given 구간 없음, Then 영역 "감지 구간"이 없다 | R2 | unit |
| AC-5 | Given 카드, Then 범례 네 이름과 색 점, 눈금 "00:00"·"05:00"·"10:00"·"15:00"·"20:00"(길이 1200)이 보인다 | R3 | unit |
| AC-6 | Given `currentTime` 300, Then 현재 위치 표시가 `left: 25%`이고, null이면 없다 | R4 | unit |
| AC-7 | Given `onSeek`가 있는 카드(길이 1200, 막대 폭 400px), When 막대의 x=100px를 누르면, Then `onSeek(300)`이 불리고 안내 문구가 보이며; `onSeek`가 없으면 안내가 없고 눌러도 아무것도 불리지 않는다 | R4 | unit |
| AC-8 | Given 위 구간, Then 비율 칸에 "완곡 가창 50%"·"짧은 허밍/후렴 8%"·"대화/소통 25%"·"BGM 17%"와 "분류된 시간 기준"이 보인다 | R5 | unit |
| AC-9 | Given 유튜브 작업 결과, Then "감지 구간"이 왼쪽 칸에서 "지금 재생 중" 다음이고, 업로드 작업이면 한 열의 첫 자식이다; 막대를 누르면 플레이어 `seekTo`가 그 시각으로 불린다 | R6, R4 | unit |
| AC-10 | Given 실제 프런트·백엔드와 끝난 작업, `/timeline` 응답에 구간과 유튜브 플랫폼을 넣고 플레이어를 흉내 냄, When 결과 화면에서 막대 가운데를 누르면, Then 플레이어 `seekTo`가 길이의 절반 근처 시각으로 불리고 비율 칸이 보인다 | R2, R4, R5 | e2e |
| AC-11 | Given 기존 Playwright 스펙 전체, Then 셀렉터를 고치지 않고 통과한다 | R7 | e2e |
| AC-12 | Given 갱신된 문서, Then DESIGN.md 11장 "분석 결과" 행과 구간 분류 도메인 계약의 범례 열이 이 스펙과 같다 | R3 | 문서 (spec-verify에서 확인) |
| AC-13 | Given 결과 화면(유튜브 흉내·업로드, 구간 있음)을 라이트·다크 × 1440·375px로 봄, Then 시안 `_1`처럼 플레이어 아래 막대·범례·비율이 놓이고 375px 가로 스크롤이 없다 | R2~R6 | 문서 (설계 대조 점검·spec-verify 스크린샷) |

## 계약
[contract.md](contract.md). API 변경 없음(`GET /timeline`의 `segments`를 쓴다).

## 데이터 변경
없음.

## 범위 밖
- 실제 오디오 파형, 줌, 구간 하나하나에 키보드 포커스(구간이 수백 개일 수 있다 — 키보드 사용자는 트랙 목록으로 이동한다).
- 구간 위 트랙 표시, 구간 편집.
- 배경의 "뺀다" 목록.

## 미결 사항
없음. 결정(2026-12-04): 파형 대신 구간 막대(백로그), `bgm` 범례 이름 "BGM", 비율은 분류된 시간 기준, 구간이 없으면 카드를 숨긴다. 색은 상태 색(완료·부분·실패)과 겹치지 않게 포인트·무채색 토큰만 쓴다.

## 검증 기록
- 날짜: 2026-12-04. 커밋 범위: `8bc5d0b..HEAD` (Codex 구현 커밋 8개 `a68aa10`~`8a067fb` + Claude 문서 커밋). 구현은 codex-relay(Codex gpt-6.1-sol medium), 검토·점검은 Claude. Codex STOPPED 0회.
- 백엔드(변경 없음, 회귀 확인): ruff·format(624 files)·mypy(77 files) 통과, unit `831 passed`, integration `200 passed`, 전체 `1031 passed, 8 deselected`,
  `TOTAL 3482 0 718 0 100%` (`Required test coverage of 100% reached. Total coverage: 100.00%`), e2e `8 passed`.
- 프런트엔드(T8 뒤): lint·typecheck 통과, vitest `46 files, 300 passed`, 구문 716/716·분기 656/656·함수 206/206·라인 626/626(100%), build 통과, Playwright `34 passed`(기존 33 + segment-timeline 1).

| AC | 테스트 | 결과 |
|---|---|---|
| AC-1·2 | segments.test.ts "computes label shares…", "finds the timeline end" | 통과 |
| AC-3·4·5 | segment-timeline.test.tsx "draws one coloured block per segment", "shows the legend and five ticks, or nothing without segments", "hides the quarter ticks on narrow screens" | 통과 |
| AC-6·7 | segment-timeline.test.tsx "marks the current position", "seeks to the clicked time only with a player" | 통과 |
| AC-8 | segment-timeline.test.tsx "shows the measured shares" | 통과 |
| AC-9 | result-area.test.tsx "puts the segment timeline under the player and seeks the player", "puts the segment timeline first for uploads" | 통과 |
| AC-10 | e2e/segment-timeline.spec.ts | 통과(확인 테스트; 가운데 클릭 → `seekTo` 598.6초, 가드: 범위 900~960 → 1 failed) |
| AC-11 | Playwright 전체 34개 | 통과(셀렉터 변경 없음) |
| AC-12 | DESIGN.md 11장 "분석 결과" 행, 구간 분류 도메인 계약 `bgm` 범례 | 일치(`10584f6`) |
| AC-13 | 스크린샷 대조 | 통과(T7·T8 뒤) |

- 계약 대조: 라벨 표·트리·문구·아이콘 일치(허밍 색·좁은 화면 눈금은 계약 보완 뒤 반영). 상태 색 미사용. diff에 `any`·`@ts-ignore`·hex 색 없음. `agent_scope --range` 전 구간 통과.
- 설계 대조 점검에서 고친 것(모두 계약 쪽): 다크에서 `secondary`와 `primary-container`가 같은 #b3b9f4라 완곡 가창·짧은 허밍/후렴이 같은 색(T7 → `bg-secondary/45`), 375px에서 `04:12:38` 눈금 다섯 개가 붙음(T8 → 1/4·3/4 숨김).
- 화면 확인: e2e DB의 업로드 작업에 `/timeline` 가로채기로 4시간(15158초) 구간 10개를 넣고, 유튜브는 078과 같은 플레이어 흉내로 유튜브·업로드 × 라이트·다크 × 1440·375px 8장 — 가로 넘침 0px, 콘솔 오류 0.
  시안 `_1`처럼 플레이어·지금 재생 중 아래 막대·범례·비율. 업로드는 한 열 맨 위. 임시 스크린샷 스크립트는 지웠다.
- 확인 못 함: 실제 PANNs 분류기가 만든 구간(가로채기로만, e2e 분류기는 stub), 실제 유튜브 플레이어, Safari·Firefox.
