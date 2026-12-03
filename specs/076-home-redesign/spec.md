---
id: "076"
title: 홈 화면 개편 (시안 _4 구조 + 분석 모델 카드)
status: Done
milestone: Post-MVP
domains: [UI]
prd: [FR-02, FR-03, FR-10, FR-22, NFR-08, NFR-10]
depends_on: ["075"]
---

# 076 홈 화면 개편

## 배경
사용자가 서비스 첫 화면 시안을 정했다(`~/Downloads/tracksync_UI/_4/screen.png`·`code.html`, 2026-12-03). 지금 홈(`frontend/src/app/page.tsx`)은
폭 `max-w-3xl` 한 열에 제목·설명·제출 패널·최근 작업 목록을 쌓은 구조라, 시안의 **히어로 → 제출 카드 | 분석 모델 카드(2단) → 최근 작업 표** 구조와 다르다.
색·버튼 모양은 075 서비스 테마를 그대로 쓰고(사용자 결정), 시안의 보라색은 따르지 않는다.

시안 요소 중 넣는 것과 빼는 것은 사용자와 정했다(2026-12-03).
- **넣는다**: 두 줄 히어로 제목과 강조 단어, 제출 카드의 붙여넣기 버튼·파일 안내, **분석 모델 카드**(표준 = 지금 파이프라인, Pro = 준비 중; 사용자의 비즈니스 모델),
  최근 작업 표(열 머리, 썸네일 위 영상 길이, 결과 보기, 자동 갱신 표시, 표 아래 안내 줄).
- **빼다**(실측값 없음·기능 없음, NFR-10·DESIGN.md 11장): 오늘 추출 곡 수·평균 정확도 카드, "1분 만에"·"보컬 핑거프린팅"·"4K/60FPS"·"생방송 종료 직후 즉시 분석" 문구,
  엔진 버전 배지, 빠른 가져오기(최근 내 라이브·치지직/트위치), 스마트 가창 구간 감지기 토글, 분석 소요·예상 남은 시간·대기열 순번·우선 분석, 전체 히스토리 링크,
  Pro 가속 크레딧, 멤버십 옵션 관리, 공통 셸의 PRO 업그레이드·알림·할당량·요금제·스트림 모니터 메뉴(셸은 이 스펙에서 바꾸지 않는다).

분석 모델 카드는 화면 표시만 한다: 표준만 선택돼 있고 Pro는 비활성("준비 중")이다. 제출 요청에는 모델 값을 보내지 않는다(Pro가 열릴 때 별도 스펙에서 백엔드와 함께).

## 사용자 스토리
- 스트리머로서 첫 화면에서 이 서비스가 무엇을 해 주는지 한눈에 알고 바로 링크를 넣고 싶다.
- 스트리머로서 지금 쓰는 모델과 앞으로 열릴 Pro 요금제의 차이를 알고 싶다.
- 스트리머로서 최근 작업을 표로 훑어보고 끝난 결과로 바로 가고 싶다.

## 요구사항
- R1. **히어로.** `h1`은 두 줄 "유튜브 라이브 다시보기에서 부른 곡의" / "타임라인을 자동으로 정리하세요"이고 "타임라인"은 포인트 글자색(`text-secondary`)이다.
  설명은 "링크를 붙여넣거나 파일을 올리면 노래 구간을 찾아 유튜브 댓글·챕터에 바로 붙여넣을 수 있는 타임스탬프 목록을 만들어요." (FR-02, NFR-10)
- R2. **2단 배치.** 1024px(`lg`) 이상에서 제출 카드(왼쪽, 넓게)와 분석 모델 카드(오른쪽)가 나란히, 그 미만에서는 위아래로 놓인다. 본문 최대 폭은 `max-w-6xl`. (FR-02, FR-22)
- R3. **링크 칸.** 링크 입력칸 위에 보이는 라벨 "YouTube 다시보기 링크"가 있고, 입력칸 옆 "붙여넣기" 버튼이 클립보드 글자를 입력칸에 넣는다.
  클립보드를 읽지 못하면 "클립보드를 읽을 수 없어요. 직접 붙여넣어 주세요"를 보인다. (FR-02)
- R4. **파일 칸.** 파일 놓기 칸에 안내 "영상·오디오 파일 · 500MB 이하"가 있다(실제 제한, 001·009). (FR-03, FR-04)
- R5. **분석 시작 버튼**은 카드 폭을 채우는 큰 주 버튼(`BUTTON_PRIMARY_LG`)이다. 이름("분석 시작")·동작은 그대로다. (FR-02)
- R6. **분석 모델 카드.** 제목 "분석 모델", 라디오 두 개: "표준"(선택됨, 배지 "기본 · 무료")과 "Pro"(비활성, 배지 "준비 중"). 각 설명은 contract.md 문구 그대로.
  카드는 표시만 하고 제출 요청 본문은 지금과 같다. (FR-22, NFR-10)
- R7. **최근 작업 표.** 768px(`md`) 이상에서 열 머리(영상 정보·플랫폼·분석 상태·길이)가 보이고, 각 행 끝에 "결과 보기"가 보인다.
  썸네일은 112×63이고 영상 길이를 아는 작업은 썸네일 오른쪽 아래에 시각(`formatTimestamp`)을 겹쳐 보인다. 표 아래 안내 줄은 카드 안 마지막 줄이다. (FR-10)
- R8. **자동 갱신 표시.** 끝나지 않은 작업이 있어 목록이 5초마다 다시 불러오는 동안에만 "5초마다 자동 갱신"을 보인다. (FR-10, NFR-10: 실제 동작만 표시)
- R9. **접근성·회귀.** 새 버튼·라디오는 075 포커스 외곽선(`FOCUS`)을 가진다. 기존 접근 가능한 이름(탭 "YouTube 링크"·"파일 업로드", 버튼 "분석 시작",
  "파일 선택", 영역 "최근 작업", "총 N건")은 그대로라 기존 e2e는 셀렉터를 고치지 않고 통과한다. 행 전체 링크(`role="link"`) 동작도 그대로다. (NFR-08)

## 수용 기준

| ID | 수용 기준 (Given / When / Then) | 요구사항 | 티어 |
|---|---|---|---|
| AC-1 | Given 홈, Then `h1`의 이름이 "유튜브 라이브 다시보기에서 부른 곡의 타임라인을 자동으로 정리하세요"이고 "타임라인" 글자가 `text-secondary` 요소 안에 있으며 R1의 설명 문장이 보인다 | R1 | unit |
| AC-2 | Given 홈, Then 제출 패널과 "분석 모델" 영역이 `lg:grid-cols-[minmax(0,3fr)_minmax(0,2fr)]` 격자의 두 칸이고 `main`이 `max-w-6xl`이다 | R2 | unit |
| AC-3 | Given 링크 탭, When "붙여넣기"를 누르고 클립보드가 `https://youtu.be/x`를 주면, Then 링크 입력칸 값이 그 글자가 되고 "분석 시작"이 활성화된다 | R3 | unit |
| AC-4 | Given 링크 탭, When "붙여넣기"를 눌렀는데 클립보드 읽기가 실패(거절·미지원)하면, Then "클립보드를 읽을 수 없어요. 직접 붙여넣어 주세요"가 보이고 입력칸 값은 그대로다 | R3 | unit |
| AC-5 | Given 링크 탭, Then "YouTube 다시보기 링크" 라벨이 입력칸과 연결돼 있고(`getByLabelText`), 입력칸의 이름에 "YouTube"가 들어 있다 | R3, R9 | unit |
| AC-6 | Given 파일 탭, Then 놓기 칸에 "영상·오디오 파일 · 500MB 이하"가 보인다 | R4 | unit |
| AC-7 | Given 제출 패널, Then "분석 시작" 버튼이 `w-full`과 `h-12` 클래스를 갖고 `BUTTON_PRIMARY_LG`가 `focus-visible:outline-secondary`·`bg-primary`를 포함한다 | R5, R9 | unit |
| AC-8 | Given 분석 모델 카드, Then `radiogroup` "분석 모델 선택" 안에 "표준" 라디오는 선택·활성, "Pro" 라디오는 비활성이고, "기본 · 무료"·"준비 중" 배지와 contract.md의 설명 문구가 보인다 | R6 | unit |
| AC-9 | Given 분석 모델 카드, When "Pro"를 누르면, Then 선택은 "표준"에 그대로 있다 | R6 | unit |
| AC-10 | Given 작업 목록(작업 1개 이상), Then 열 머리 "영상 정보"·"플랫폼"·"분석 상태"·"길이"가 `aria-hidden` 머리 줄에 있고 각 행에 "결과 보기"가 보이며, 안내 줄이 목록 카드 안에 있다 | R7 | unit |
| AC-11 | Given `durationSeconds`가 3725인 작업과 `null`인 작업, Then 앞 행 썸네일 위에 "01:02:05"가 겹쳐 보이고 뒤 행에는 겹친 시각이 없다 | R7 | unit |
| AC-12 | Given 끝나지 않은 작업이 있는 목록, Then "5초마다 자동 갱신"이 보이고, Given 모두 끝난 목록, Then 보이지 않는다 | R8 | unit |
| AC-13 | Given "붙여넣기" 버튼과 두 라디오, Then 포커스 외곽선 클래스(`focus-visible:outline-secondary`)가 있다 | R9 | unit |
| AC-14 | Given 실제 프런트·백엔드와 로그인한 e2e 사용자, When 홈을 열면, Then 새 `h1`, "분석 모델" 영역의 비활성 "Pro" 라디오가 보이고, 파일을 올려 만든 작업 행의 "결과 보기"가 보이며 그 행을 누르면 `/jobs/<id>`로 간다 | R1, R6, R7 | e2e |
| AC-15 | Given 실제 프런트·백엔드로 도는 기존 Playwright 스펙 전체, Then 셀렉터를 고치지 않고 통과한다 | R9 | e2e |
| AC-16 | Given 갱신된 문서, Then DESIGN.md 11장 "화면별 범위"의 업로드 & 분석 행과 PRD FR-22가 이 스펙의 넣는 것·빼는 것과 같다 | R6 | 문서 (spec-verify에서 확인) |
| AC-17 | Given 홈을 라이트·다크 × 1440·375px로 띄워 시안 `_4/screen.png`와 나란히 봄, Then 히어로 → 제출·모델 2단 → 최근 작업 표의 구조·순서가 같고, 빼기로 한 요소가 없으며, 375px에서 가로 스크롤이 없다 | R2, R7 | 문서 (설계 대조 점검·spec-verify 스크린샷) |

## 계약
[contract.md](contract.md). API·도메인 계약 변경 없음.

## 데이터 변경
없음.

## 범위 밖
- 공통 셸(사이드바·상단바) 변경: PRO 업그레이드·알림·할당량·요금제·스트림 모니터 메뉴. 요금제·결제·할당량은 결제 스펙 뒤.
- Pro 모델 실제 동작, 작업에 모델 저장(ERD) — ML 보류 "Pro 모델".
- 분석 소요 시간·예상 남은 시간(백엔드 시각 필드 없음·추정값), 대기열 순번·우선 분석, 전체 히스토리 화면, 빠른 가져오기.
- 아이콘(시안의 Material Symbols) — 075에 따라 아이콘 세트를 들이지 않는다.
- 결과 화면(077).

## 미결 사항
없음. 사용자 결정(2026-12-03~04): 시안 구조 + 정직한 문구, 분석 모델 카드를 076에 합침(081 흡수), 075 테마 유지, Pro는 "준비 중".

## 검증 기록
- 날짜: 2026-12-04. 커밋 범위: `5a0e104..HEAD` (Codex 구현 커밋 12개 + Claude 문서·하네스 커밋). 구현은 codex-relay(Codex gpt-6.1-sol medium, 태스크 하나씩), 검토·점검은 Claude.
- 백엔드(변경 없음, 회귀 확인): ruff·format(614 files)·mypy(77 files) 통과, `1025 passed, 8 deselected`, `TOTAL 3469 0 718 0 100%`
  (`Required test coverage of 100% reached. Total coverage: 100.00%`), e2e `8 passed`.
- 프런트엔드: lint·typecheck 통과, vitest `40 files, 259 passed`, 구문 641/641·분기 567/567·함수 183/183·라인 558/558(100%), build 통과,
  Playwright `31 passed`(기존 30 + home.spec 1, T11 뒤 재실행; 기존 스펙 셀렉터 변경 없음).
- 수용 기준:

| AC | 테스트 | 결과 |
|---|---|---|
| AC-1 | page.test.tsx "shows the intro, the submit panel and the recent jobs without a song table" | 통과 |
| AC-2 | page.test.tsx "puts the submit panel and the model card side by side on wide screens" | 통과 |
| AC-3 | submit-panel.test.tsx "labels the link field and pastes the clipboard into it" | 통과 |
| AC-4 | submit-panel.test.tsx "explains when the clipboard cannot be read" | 통과 |
| AC-5 | submit-panel.test.tsx "labels the link field and pastes the clipboard into it" | 통과 |
| AC-6 | submit-panel.test.tsx "shows the file limits and a full-width start button" | 통과 |
| AC-7 | ui.test.ts "has a large primary button that fills its card" + submit-panel.test.tsx "shows the file limits and a full-width start button" | 통과 |
| AC-8 | analysis-model-card.test.tsx "shows the standard model selected and Pro as coming soon", "lays out each option with the radio beside a stacked title and description" | 통과 |
| AC-9 | analysis-model-card.test.tsx "keeps the standard model selected when Pro is clicked" | 통과 |
| AC-10 | job-list.test.tsx "draws the jobs as a table with column heads and a result cue" | 통과 |
| AC-11 | job-list.test.tsx "overlays the video length on the thumbnail" | 통과 |
| AC-12 | job-list.test.tsx "shows the auto-refresh note only while it refreshes" | 통과 |
| AC-13 | analysis-model-card.test.tsx(포커스 클래스) + submit-panel.test.tsx(붙여넣기 `BUTTON_OUTLINE`) | 통과 |
| AC-14 | e2e/home.spec.ts "shows the new home and opens a job from its row" | 통과 |
| AC-15 | Playwright 전체 31개 | 통과 |
| AC-16 | DESIGN.md 11장 업로드 & 분석 행·PRD FR-22를 스펙의 넣는 것·빼는 것과 대조 | 확인 |
| AC-17 | 설계 대조 점검(아래) | 확인 |

- **설계 대조 점검**(테스트 통과 뒤 Claude): contract.md 항목을 코드와 하나씩 대조 — 히어로 구조·문구·강조, 2단 격자·`max-w-6xl`, `BUTTON_PRIMARY_LG`, 링크 라벨(`useId`)·붙여넣기·실패 문구,
  파일 안내, 모델 카드 구조·문구·라디오 상태, 작업 표 6칸 격자·`aria-hidden` 머리·결과 보기·길이 배지·자동 갱신 조건(`isRefreshing` 하나로 표시와 폴링 공유)·카드 안 안내 줄 모두 일치.
  어긋남 3건은 모두 설계(계약) 쪽 원인이라 문서를 먼저 고치고 Codex가 다시 구현했다: ① label 안 `<p>`·`<ul>`(HTML 규칙 위반, T2 검토, `10882a5`→`e7ed0c8`)
  ② 길이 배지 `bg-primary text-on-primary`가 075 버튼 가드와 충돌(Codex STOPPED, `2a326cf`→`4f6db5f`) ③ 화면 대조에서 모델 카드 선택지 배치 누락(라디오·제목·배지가 한 줄에 붙음, `74d610a`→T11 `b3c69a1`).
  diff에 `any`·`@ts-ignore`·hex 색 없음, 범위 검사(`agent_scope --range`) 전 구간 통과.
- 화면 확인: 실제 e2e 백엔드(`data/e2e.db`, 시드 사용자 세션 쿠키)·프로덕션 빌드로 홈을 라이트·다크 × 1440·375px 캡처(`<scratchpad>/076/`, 커밋 안 함)해 시안 `_4/screen.png`와 비교.
  히어로 → 제출·모델 2단 → 최근 작업 표의 구조·순서가 시안과 같고 빼기로 한 요소(통계·빠른 가져오기·감지기 토글·크레딧 등)는 없다. 가로 스크롤 0px, 콘솔 오류 0건, Tab 포커스 외곽선 2px `rgb(69, 77, 186)`.
  **확인 못 함**: e2e 데이터가 모두 끝난 파일 작업이라 진행 중 행·진행 바·"5초마다 자동 갱신"·실제 YouTube 썸네일은 화면에서 보지 못함(단위 테스트로 확인), 실제 클립보드 권한 팝업(브라우저별), Safari·Firefox.
