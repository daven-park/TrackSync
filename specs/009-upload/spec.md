---
id: "009"
title: 업로드 & 분석 화면 (링크·파일 제출)
status: Done
milestone: M2
domains: [ING, UI]
prd: [FR-02, FR-03, FR-04, FR-05]
depends_on: ["005", "006", "007", "008"]
---

# 009 업로드 & 분석 화면

## 배경
홈(`/`, `frontend/src/app/page.tsx`)은 Phase 0의 임시 곡 카탈로그 표다(`getSongs`·`SongsTable`·async `Home`, e2e `catalog.spec.ts`).
와이어프레임([upload-dark.png](../../docs/design/wireframes/upload-dark.png))의 홈은 YouTube 링크/파일 업로드 제출 화면이다.
백엔드 제출 API(`POST /jobs/youtube`·`/jobs/video`)는 001·005에 있고 로그인(세션 쿠키)을 요구한다. 006~008이 셸(사이드바·상단바·
375px 헤더)과 `lib/auth.ts`를 만들었으므로 홈은 그 셸 안에 들어가기만 하면 된다 — 셸 e2e(`shell.spec.ts`)는 `/`의 `<h1>`을
본문 시작점으로 쓰므로 새 홈에도 `<h1>`이 있어야 한다.

e2e AC-14는 실제 wav를 실제 백엔드로 올려 ffmpeg·프로세스 풀·`DATA_ROOT` 아래 오디오 파일까지 도는 진짜 수집 파이프라인을 탄다.
`DATA_ROOT`(`ingest/pipeline.py`)는 `Path("data/sources")`로 박혀 있어 e2e 백엔드가(DB는 `data/e2e.db`로 분리돼 있어도) 개발용
`data/sources/<id>`를 쓰고 지운다 — 작업 id가 개발 DB의 것과 겹칠 수 있다. 그래서 데이터 루트를 환경 변수로 바꿀 수 있어야 한다(R9).

## 사용자 스토리
- 방송을 마친 스트리머로서 다시보기 링크를 붙여넣거나 녹화 파일을 끌어다 놓아 바로 분석을 시작하고 싶다.
- 실수로 너무 큰 파일이나 잘못된 링크를 넣으면 왜 안 되는지 바로 알고 싶다.

## 요구사항
- R1. 홈의 카탈로그 화면을 걷어내고 소개 문구 + 제출 패널로 바꾼다 (백엔드 `/songs`는 유지).
- R2. "YouTube 링크" / "파일 업로드" 탭으로 입력 방식을 고른다 (기본: YouTube 링크).
- R3. 링크 탭: URL 입력 + "분석 시작". 입력이 비면 버튼 비활성. 제출하면 `POST /jobs/youtube`.
- R4. 파일 탭: 드래그 앤 드롭 영역 + "파일 선택". 고른 파일 이름·크기 표시. 제출하면 `POST /jobs/video`.
- R5. 파일 여러 개를 놓으면 거절, 500MB 초과 파일은 요청 없이 거절.
- R6. 제출이 성공하면 `/jobs/{jobId}`로 이동한다.
- R7. 실패하면 이유를 보여준다 (401 로그인 안내, 413 용량, 422 링크, 그 외, 네트워크).
- R8. 제출 중엔 버튼을 비활성화하고 "제출 중…"을 보여준다.
- R9. 수집 파이프라인의 데이터 루트(`ingest/pipeline.py`의 `DATA_ROOT`)는 환경 변수 `SETLISTER_DATA_ROOT`로 정하고(import 시점에 읽음),
  없으면 지금과 같은 `data/sources`다. e2e 백엔드는 `data/e2e-sources`(gitignore)를 써서 개발용 데이터 디렉터리를 건드리지 않는다.

## 수용 기준

| ID | 수용 기준 | 요구사항 | 티어 |
|---|---|---|---|
| AC-1 | Given 홈, Then 소개 제목과 제출 패널이 보이고 곡 카탈로그 표는 없다 | R1 | unit |
| AC-2 | When "파일 업로드" 탭을 누르면, Then 드롭 영역이 보이고 링크 입력은 사라진다 (다시 누르면 반대) | R2 | unit |
| AC-3 | Given 링크 입력, When "분석 시작", Then `POST /jobs/youtube`를 `{"url": …}` 본문·credentials include로 부른다 | R3 | unit |
| AC-4 | Given 빈 링크, Then "분석 시작"이 비활성이다 | R3 | unit |
| AC-5 | Given "파일 선택"으로 고른 파일, When "분석 시작", Then `POST /jobs/video`를 `file` 필드 FormData로 부른다 (파일이 없으면 "분석 시작"은 비활성) | R4 | unit |
| AC-6 | When 파일 하나를 드롭 영역에 놓으면, Then 그 파일 이름과 크기가 보인다 | R4 | unit |
| AC-7 | When 파일 두 개를 놓으면, Then "파일은 한 번에 하나만 올릴 수 있어요"가 보이고 선택되지 않는다 | R5 | unit |
| AC-8 | Given 500MB 초과 파일, Then "500MB 이하 파일만 올릴 수 있어요"가 보이고 요청하지 않는다 | R5 | unit |
| AC-9 | Given 202 `{jobId: 12}`, Then `/jobs/12`로 이동한다 | R6 | unit |
| AC-10 | Given 413, Then "500MB를 넘는 영상은 아직 처리할 수 없어요"가 보인다 | R7 | unit |
| AC-11 | Given 422 (링크 탭), Then "영상 정보를 읽을 수 없어요. 링크를 확인해 주세요"가 보인다 | R7 | unit |
| AC-12 | Given 401, Then "로그인이 필요해요"와 `/login` 링크가 보인다 | R7 | unit |
| AC-13 | Given 네트워크 오류, Then "서버에 연결할 수 없어요"가 보이고 버튼이 다시 활성화된다 | R7, R8 | unit |
| AC-14 | Given 로그인 상태, When 짧은 wav 파일을 올리면, Then 주소가 `/jobs/<숫자>`가 된다 | R4, R6 | e2e |
| AC-15 | Given `SETLISTER_DATA_ROOT`가 없으면 데이터 루트는 `data/sources`, 있으면 그 값이다. e2e 환경(`E2E_ENV`)으로 import한 `DATA_ROOT`는 `data/e2e-sources`이고 그 아래 경로는 gitignore된다 | R9 | unit, e2e |
| AC-16 | Given 202인데 본문이 `{jobId: 숫자}`가 아니거나 500 같은 그 밖의 상태, Then "요청을 처리하지 못했어요 (상태 코드 N)"가 보이고 이동하지 않는다 | R7 | unit |
| AC-17 | Given 응답을 기다리는 중, Then 버튼 문구가 "제출 중…"이고 비활성이다 | R8 | unit |

## 계약
[contract.md](contract.md). 백엔드 계약: [001](../001-ingestion-core/contract.md), [005](../005-video-metadata/contract.md).

## 데이터 변경
없음.

## 범위 밖
- 붙여넣기 버튼, 최근 내 라이브 가져오기, 치지직·트위치, AI 모델 설정, 가창 감지기 토글, 통계 (Post-MVP/제외, W-21~W-31)
- 업로드 진행률 표시 — Post-MVP
- 최근 작업 목록(`JobList`) — 010이 홈의 제출 패널 아래에 붙인다
- 드롭 영역 드래그 강조 — 없어도 놓기·선택은 동작한다 (필요해지면 추가)

## 미결 사항
없음.

## 검증 기록
- 날짜: 2026-10-10. 커밋 범위 `06f84b5..a8cb868` (문서 갱신 2개 + 구현 T1~T16 16개). 시작 커밋 `06f84b5`.
- 백엔드: `ruff check`·`ruff format --check`·`mypy` 통과, unit `139 passed`, integration `43 passed`, 전체 게이트 `182 passed`
  (라인·브랜치 TOTAL 844 stmts / 124 branches, Miss 0, 파일 전부 100% — `ingest/pipeline.py` 77/0/8/0), e2e(`pytest -m e2e`) `3 passed`.
- 프론트엔드: `pnpm lint`·`pnpm typecheck` 통과, Vitest `11 files, 54 passed`, 라인·브랜치·함수·구문 100%
  (Statements 101/101, Branches 74/74, Functions 23/23, Lines 93/93; `submit-panel.tsx` 64/64·44/44·12/12·58/58),
  `pnpm build` 통과 (`/` 정적 페이지), Playwright `9 passed` (auth 2·data-root 2·login 2·shell 2·submit 1).

| AC | 테스트 | 결과 |
|---|---|---|
| AC-1 | page.test.tsx › Home › shows the intro and the submit panel without a song table | PASSED |
| AC-2 | submit-panel.test.tsx › switches between link and file inputs | PASSED |
| AC-3 | submit-panel.test.tsx › submits a YouTube link | PASSED |
| AC-4 | submit-panel.test.tsx › disables submit for an empty link | PASSED |
| AC-5 | submit-panel.test.tsx › uploads the chosen file, …disables submit without a file | PASSED |
| AC-6 | submit-panel.test.tsx › selects a dropped file and shows its name and size, …ignores a drop without files | PASSED |
| AC-7 | submit-panel.test.tsx › rejects dropping multiple files | PASSED |
| AC-8 | submit-panel.test.tsx › rejects files over 500MB without uploading | PASSED |
| AC-9 | submit-panel.test.tsx › navigates to the job page after submitting, …does not navigate when the 202 body has the wrong shape | PASSED |
| AC-10 | submit-panel.test.tsx › explains 413 and 422 responses | PASSED |
| AC-11 | submit-panel.test.tsx › explains 413 and 422 responses | PASSED |
| AC-12 | submit-panel.test.tsx › prompts sign-in on 401 | PASSED |
| AC-13 | submit-panel.test.tsx › recovers from a network error | PASSED |
| AC-14 | e2e/submit.spec.ts › uploading a wav file opens its result page | PASSED |
| AC-15 | tests/test_data_root.py › defaults the data root to data/sources, …reads the data root from SETLISTER_DATA_ROOT (unit) / e2e/data-root.spec.ts › points the pipeline at the e2e data root, …git-ignores the e2e data root | PASSED |
| AC-16 | submit-panel.test.tsx › reports other statuses and clears the error when the link is edited, …reports a 202 whose body has the wrong shape | PASSED |
| AC-17 | submit-panel.test.tsx › shows a busy button while the request is pending | PASSED |

- 계약 대조: `SubmitPanel`(탭·링크/파일 패널·`label` 파일 선택·드롭 영역·검증 문구·에러 표·`role="alert"`·`router.push`·"제출 중…"),
  `Home`(동기 서버 컴포넌트, `<h1>`·설명·`SubmitPanel`, 카탈로그 코드·`catalog.spec.ts` 삭제), `data_root()`/`DATA_ROOT`, `E2E_ENV`의
  `SETLISTER_DATA_ROOT`, `.gitignore`의 `data/e2e-sources/` — 코드와 일치. 백엔드 `/songs`와 그 테스트는 그대로.
  CONTRIBUTING.md 3.1: diff에 `any`·`@ts-ignore`·`as` 단언·hex 색·`Any`·`# type: ignore` 없음(202 본문은 `isJobCreated` 가드), 새 추상화 없음.
  한국어 문구에는 컴포넌트 단위 `break-keep`(`main`·`section`)을 썼다 (전역 CSS 변경 없음).
- 계약 수정: 구현 전 갱신(`e002e72`) — 드롭 영역 드래그 강조는 뺐고(범위 밖), 파일 선택은 `<label>` 버튼, 선택 대화상자를 파일 없이 닫으면 선택을 바꾸지 않는다.
  구현 중 태스크 보정: Vitest v8 브랜치 커버리지가 `if`의 암묵적 else도 세므로 T7에 "모양이 다른 202에서 이동하지 않는다" 테스트를 함께 넣었다 (문구는 T8).
- 데이터 격리 증거: e2e 전체 실행 전후 `data/sources`(및 `1`, `1/upload`)의 수정 시각이 그대로다 (Sep 7 14:18 / Oct 10 14:17, 이번 실행 이전 값).
  e2e 업로드는 `data/e2e-sources/<id>`에만 생겼고(루트 `.gitignore`, `git check-ignore` 확인), `data/setlister.db`에는 진행 중인 작업이 없었다.
- 화면 확인 (Playwright Chromium, 로그인 쿠키는 e2e CLI 토큰, 백엔드는 e2e DB·`data/e2e-sources`): 로그인 상태 `/`를 라이트 1280px(링크 탭, URL 입력),
  다크 1280px(파일 탭, 12.3MB 파일 선택 — "파일명 · 12.3MB"와 "최대 500MB · 영상 또는 오디오 파일"), 375px(가로 스크롤 0, 제목·설명 단어 중간 줄바꿈 없음),
  422 에러(Playwright 라우트 mock, 빨간 `role="alert"` 문구)를 확인했다. 콘솔 error·warning 없음
  (422 mock 화면의 "Failed to load resource … 422"는 mock 응답에 대한 브라우저 네트워크 로그). 스크린샷은 커밋하지 않음.
  확인 못 함: 실제 YouTube 링크 제출(e2e는 네트워크를 쓰지 않는다), 413·401 화면을 실제 서버 응답으로 띄워 보는 것(unit만), 드래그 앤 드롭을 실제 마우스로 끄는 동작(RTL drop 이벤트만).
