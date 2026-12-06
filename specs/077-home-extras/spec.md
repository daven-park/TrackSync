---
id: "077"
title: 홈 보강 (시안 _4 실데이터 표시 + 전체 작업 기록 + 아이콘)
status: Done
milestone: Post-MVP
domains: [UI, ING]
prd: [FR-02, FR-10, FR-23, FR-24, NFR-08, NFR-10]
depends_on: ["076"]
---

# 077 홈 보강

## 배경
076은 시안 `~/Downloads/tracksync_UI/_4`의 뼈대(히어로 · 제출|모델 2단 · 작업 표)만 옮겼다. 사용자가 시안의 나머지 표시·기능도 원했고(2026-12-04),
실제 값으로 보여 줄 수 있는 것만 넣기로 정했다(NFR-10). 사용자 선택: 실데이터 표시, 히어로 통계 카드, 전체 히스토리 화면, 엔진 상태·대기열 순번, **아이콘 도입**(075의 "아이콘 세트 없음"을 바꾼다).

코드에서 확인한 사실:
- `GET /jobs`(`api/routers/jobs.py` `list_jobs`)는 최근 `JOB_LIST_LIMIT = 20`개만 주고 페이지 이동이 없다. 그래서 전체 기록 화면을 만들 수 없다.
- 누적 곡 수·영상 수를 주는 API가 없다. 목록은 20개까지라 화면에서 합칠 수 없다.
- `GET /health`는 인증 없이 `{"status":"ok"}`를 준다. 서버 연결 상태 확인에 그대로 쓴다.
- **대기열이 없다**: 제출은 `BackgroundTasks`로 바로 실행되고 작업끼리 순서를 기다리지 않는다(`ingest/pipeline.py`에 잠금·큐 없음). 그래서 "대기열 N번째"는
  실제 값이 아니다. 대신 **분석 중인 작업 수**(내 작업 중 끝나지 않은 것)를 보인다. 사용자에게 이 차이를 알렸다.
- `sources.updated_at`은 파이프라인이 상태를 바꿀 때만 바뀐다(`ingest/pipeline.py`, `resume.py`). 따라서 `done`·`partial` 작업의 `updatedAt - createdAt`은
  제출부터 완료까지 실제로 걸린 시간이다. `resume.py`가 재시작 때 `failed`로 바꾼 작업은 그 시각이 재시작 시각이라, 걸린 시간은 `done`·`partial`에만 보인다.
- 파일 탭에 076 이전 문구 "최대 500MB · 영상 또는 오디오 파일"이 076 안내 "영상·오디오 파일 · 500MB 이하"와 겹쳐 남아 있다(`submit-panel.tsx`). 이번에 지운다.
- 사이드바 "분석 결과"는 "결과 목록 화면이 없어서" 링크가 아니다(`sidebar.tsx` 주석). 전체 기록 화면이 생기면 링크가 된다.

## 사용자 스토리
- 스트리머로서 첫 화면에서 지금까지 정리한 곡·영상 수와 서버가 살아 있는지 보고 싶다.
- 스트리머로서 지난 작업 전체를 페이지로 넘겨 보고 싶다.
- 스트리머로서 작업마다 번호와 분석에 걸린 시간을 알고 싶다.

## 요구사항
- R1. **누적 통계 API.** `GET /jobs/stats`가 로그인한 사용자의 `videoCount`(`done`·`partial` 작업 수), `songCount`(그 사용자 작업의 `song` 트랙 수),
  `activeCount`(끝나지 않은 작업 수)를 준다. 비로그인 401. (FR-23)
- R2. **목록 페이지 조회.** `GET /jobs`가 `limit`(1~100, 기본 20)과 `offset`(0 이상, 기본 0)을 받는다. 범위 밖은 422. 매개변수 없는 응답은 지금과 같다. (FR-24)
- R3. **서버 상태 배지.** 홈 히어로 위에 배지가 `GET /health` 결과에 따라 "분석 서버 확인 중" / "분석 서버 연결됨" / "분석 서버에 연결할 수 없어요"를 보이고,
  연결됨이고 통계를 받았으면 "분석 중 N개"(N>0) 또는 "진행 중인 작업 없음"을 덧붙인다. (FR-23, NFR-10)
- R4. **히어로 통계 카드.** 통계를 받으면 히어로 오른쪽(`lg` 이상, 그 미만은 아래)에 "지금까지 정리한 곡" N곡과 "분석한 영상" N개를 보인다. 못 받으면(로딩·401·실패) 카드가 없다. (FR-23, NFR-10)
- R5. **작업 행 실데이터.** 날짜 뒤에 작업 번호 `#<jobId>`, `done`·`partial` 작업은 길이 아래 "걸린 시간 <formatElapsed>"를 보인다. 열 머리 "길이"는 "길이 / 걸린 시간"이 된다. (FR-10)
- R6. **제출 패널 안내.** 링크 칸 아래 "다른 플랫폼" 줄에 비활성 칩 "치지직·트위치 지원 예정", 제출 버튼 위에 안내 줄 "가창 구간 자동 감지 · 기본 적용"과
  설명 "토크·BGM 구간을 나눠 노래 구간만 트랙 후보로 만들어요"를 보인다. 파일 탭의 겹친 옛 문구를 지운다. (FR-02, NFR-10)
- R7. **홈 목록과 전체 기록.** 홈 "최근 작업"은 5개만 보이고 머리 줄에 "전체 기록" 링크(`/jobs`, 뒤에 화살표 아이콘)가 있다. `/jobs` 화면은 제목 "전체 작업 기록", 한 페이지 20개,
  "이전"·"다음" 버튼과 "<현재> / <전체> 페이지"를 보인다. 상태(로딩·401·실패·0개)와 5초 자동 갱신·행 이동은 홈 목록과 같다. (FR-24)
- R8. **사이드바.** "분석 결과"가 `/jobs` 링크가 되고 `/jobs`와 `/jobs/<id>`에서 현재 페이지로 표시된다. (FR-24)
- R9. **아이콘.** `lucide-react`를 들여 contract.md 표의 자리에 장식 아이콘을 붙인다. 아이콘은 모두 `aria-hidden`이고 접근 가능한 이름을 바꾸지 않는다. (NFR-08)
- R10. **회귀.** 기존 접근 가능한 이름(탭·"붙여넣기"·"분석 시작"·"파일 선택"·영역 "최근 작업"·"총 N건"·"결과 보기 →"·"5초마다 자동 갱신")과 행 이동은 그대로다. 기존 e2e는 셀렉터를 고치지 않고 통과한다. (NFR-08)

## 수용 기준

| ID | 수용 기준 (Given / When / Then) | 요구사항 | 티어 |
|---|---|---|---|
| AC-1 | Given 로그인 사용자 A의 작업(done 2·partial 1·failed 1·segmenting 1, A의 song 트랙 4·chapter 1)과 사용자 B의 작업, When `GET /jobs/stats`, Then `{"videoCount":3,"songCount":4,"activeCount":1}` | R1 | integration |
| AC-2 | Given 비로그인, When `GET /jobs/stats`, Then 401 | R1 | integration |
| AC-3 | Given 작업 25개, When `GET /jobs?limit=10&offset=20`, Then `total` 25, `jobs` 5개가 최신순 21~25번째이고, 매개변수 없이 부르면 20개다 | R2 | integration |
| AC-4 | Given `limit=0`, `limit=101`, `offset=-1` 각각, When `GET /jobs`, Then 422 | R2 | integration |
| AC-5 | Given `/health`가 200 `{"status":"ok"}`이고 통계 `activeCount` 2, Then 배지에 "분석 서버 연결됨"과 "분석 중 2개"가 보이고, `activeCount` 0이면 "진행 중인 작업 없음"이 보인다 | R3 | unit |
| AC-6 | Given `/health` 요청이 실패(네트워크 오류 또는 200 아님), Then 배지가 "분석 서버에 연결할 수 없어요"(`text-error`)이고, 응답 전에는 "분석 서버 확인 중"이다 | R3 | unit |
| AC-7 | Given 통계 `songCount` 1234·`videoCount` 7, Then 통계 카드에 "지금까지 정리한 곡"·"1,234"·"분석한 영상"·"7"이 보이고, 통계가 401이면 카드와 배지의 작업 수가 없다 | R4, R3 | unit |
| AC-8 | Given `jobId` 12인 행, Then 날짜 줄에 "#12"가 보이고, `done` 작업(`createdAt`~`updatedAt` 78초)은 "걸린 시간 1분 18초", `segmenting`·`failed` 작업은 걸린 시간이 없다 | R5 | unit |
| AC-9 | Given `formatElapsed`, Then 45 → "45초", 78 → "1분 18초", 3725 → "1시간 2분" | R5 | unit |
| AC-10 | Given 링크 탭, Then "치지직·트위치 지원 예정" 칩이 `aria-disabled="true"`이고, "가창 구간 자동 감지 · 기본 적용" 안내가 보이며, 파일 탭에 "최대 500MB · 영상 또는 오디오 파일"이 없다 | R6 | unit |
| AC-11 | Given 홈 목록(작업 8개, total 8), Then `GET /jobs?limit=5`를 부르고 행 5개와 `/jobs`로 가는 "전체 기록" 링크가 보인다 | R7 | unit |
| AC-12 | Given `/jobs` 화면(total 45), Then 제목 "전체 작업 기록"과 "1 / 3 페이지"가 보이고 "이전"은 비활성이며, When "다음"을 누르면 `GET /jobs?limit=20&offset=20`을 부르고 "2 / 3 페이지"가 된다 | R7 | unit |
| AC-13 | Given 마지막 페이지, Then "다음"이 비활성이다 | R7 | unit |
| AC-14 | Given 경로 `/jobs`와 `/jobs/3`, Then 사이드바 "분석 결과"가 `/jobs` 링크이고 `aria-current="page"`이며, `/`에서는 현재 표시가 없다 | R8 | unit |
| AC-15 | Given 홈·`/jobs`, Then contract.md 아이콘 표의 자리마다 `svg[aria-hidden="true"]`가 있고 버튼·탭·링크의 접근 가능한 이름이 076과 같다 | R9, R10 | unit |
| AC-16 | Given 실제 프런트·백엔드와 로그인한 e2e 사용자, When 홈을 열면, Then "분석 서버 연결됨"과 통계 카드가 보이고, When "전체 기록"을 누르면 `/jobs`에 "전체 작업 기록"과 작업 행이 보인다 | R3, R4, R7 | e2e |
| AC-17 | Given 기존 Playwright 스펙 전체, Then 셀렉터를 고치지 않고 통과한다. 예외 하나: `e2e/job-list.spec.ts`의 "영역의 첫 링크 = 가장 새 작업 행"은 같은 영역에 "전체 기록" 링크가 생겨, 그 링크를 빼고 첫 행을 고른다(의도·기대값 그대로, 2026-12-04 T13 STOPPED에서 발견) | R10 | e2e |
| AC-18 | Given 갱신된 문서, Then PRD FR-23·FR-24, DESIGN.md 11장 업로드 행·아이콘 규칙, 계약 색인이 이 스펙과 같다 | R1~R9 | 문서 (spec-verify에서 확인) |
| AC-19 | Given 홈·`/jobs`를 라이트·다크 × 1440·375px로 띄워 시안 `_4`와 나란히 봄, Then 배지 → 히어로|통계 카드 → 2단 → 작업 표 순서가 같고, 375px에서 가로 스크롤이 없다 | R3~R9 | 문서 (설계 대조 점검·spec-verify 스크린샷) |

## 계약
[contract.md](contract.md). API: `GET /jobs/stats` 추가, `GET /jobs`에 `limit`·`offset` 추가([010 계약](../010-job-history/contract.md)에 있던 응답 필드는 그대로).

## 데이터 변경
없음(기존 테이블 집계만).

## 범위 밖
- 지어낸 숫자: 평균 인식 정확도, "1분 만에", 예상 남은 시간, Pro 가속 크레딧, 할당량(NFR-10).
- 대기열 순번: 대기열이 없다(배경). 분석 중인 작업 수로 대신한다.
- 빠른 가져오기 "최근 내 라이브": 유튜브 채널 연동이 먼저 필요하다.
- 엔진 버전·GPU 표시, "4K/60FPS", "보컬 핑거프린팅" 문구, 멤버십 옵션 관리.
- 공통 셸의 PRO 업그레이드·알림·할당량·프로필 요금제(결제·Pro 모델 뒤). 사이드바는 "분석 결과" 링크만 바꾼다.
- 통계·배지의 자동 새로고침: 홈을 열 때 한 번 부른다.
- 결과 화면(078).

## 미결 사항
없음. 사용자 결정(2026-12-04): 홈 보강을 결과 화면보다 먼저(077), 실데이터 표시·통계 카드·전체 기록·엔진 상태 모두 포함, 아이콘 도입. 대기열 순번은 대기열이 없어 분석 중 작업 수로 바꿨다.

## 검증 기록
- 날짜: 2026-12-04. 커밋 범위: `8e4f2d0..HEAD` (Codex 구현 커밋 14개 `3011bbe`~`ca1b301` + Claude 문서·하네스 커밋). 구현은 codex-relay(Codex gpt-6.1-sol medium, 태스크 하나씩), 검토·점검은 Claude.
- 백엔드: ruff·format(618 files)·mypy(77 files) 통과, unit `831 passed`, integration `200 passed`, 전체 `1031 passed, 8 deselected`,
  `TOTAL 3482 0 718 0 100%` (`Required test coverage of 100% reached. Total coverage: 100.00%`; `api/routers/jobs.py 109 0 16 0 100%`, `api/schemas.py 94 0 0 0 100%`), e2e `8 passed`.
- 프런트엔드: lint·typecheck 통과, vitest `42 files, 276 passed`, 구문 677/677·분기 609/609·함수 192/192·라인 592/592(100%), build 통과(`/jobs` 정적 경로), Playwright `32 passed`(기존 31 + home-extras 1, T14 뒤 재실행).

| AC | 테스트 | 결과 |
|---|---|---|
| AC-1 | tests/test_job_stats.py::test_stats_count_only_my_jobs | 통과 |
| AC-2 | tests/test_job_stats.py::test_stats_require_login | 통과 |
| AC-3 | tests/test_job_list.py::test_list_pages_with_limit_and_offset | 통과 |
| AC-4 | tests/test_job_list.py::test_list_rejects_out_of_range_paging | 통과 |
| AC-5·6 | home-header.test.tsx "shows the server as connected…", "shows checking, then a connection error" | 통과 |
| AC-7 | home-header.test.tsx "shows my totals in a card", "hides the card…" | 통과 |
| AC-8 | job-list.test.tsx "shows the job number and how long finished jobs took" | 통과 |
| AC-9 | format.test.ts "formats an elapsed time" | 통과 |
| AC-10 | submit-panel.test.tsx "shows the coming-soon platforms…" | 통과 |
| AC-11 | job-list.test.tsx "asks for five jobs and links to the full history" | 통과 |
| AC-12·13 | job-list.test.tsx "pages through all jobs", "disables next on the last page"; app/jobs/page.test.tsx | 통과 |
| AC-14 | sidebar.test.tsx "links the result menu to the job history…" | 통과 |
| AC-15 | 각 컴포넌트의 아이콘 테스트(T3·T6·T7·T8·T10·T11·T12) | 통과 |
| AC-16 | e2e/home-extras.spec.ts | 통과(확인 테스트, 가드: 문구 한 글자 변경 → 1 failed) |
| AC-17 | Playwright 전체 32개 | 통과(예외 1: job-list.spec.ts 첫 행 셀렉터에서 "전체 기록" 링크 제외 — AC-17 본문) |
| AC-18 | PRD FR-23·24, DESIGN.md 11장 업로드 행·아이콘 규칙, 계약 색인 | 일치(`f58c055`; 색인 `/jobs/stats` 상태는 아래에서 "구현됨"으로 갱신) |
| AC-19 | 스크린샷 대조 | 통과(T14 뒤) |

- 계약 대조: `/jobs/stats`가 `/{job_id}` 위, 쿼리 3개·남의 작업 제외, `limit`·`offset` 검증, 화면 트리·문구·아이콘 표 일치. diff에 `Any`·`any`·`@ts-ignore`·hex 색 없음. `agent_scope --range` 전 구간 통과.
- 설계 대조 점검에서 고친 것(모두 설계·하네스 쪽): 401 문구 대소문자(계약), Next `Link` 타이머와 기존 타이머 테스트 충돌(태스크 지시), `- 테스트:` 이어지는 줄을 못 읽던 scope 훅(`443b472`),
  e2e 확인 테스트 표기 누락, 홈 "전체 기록" 링크가 기존 e2e의 "영역 첫 링크"를 가로챔(AC-17 예외), 자동 갱신 아이콘이 블록으로 밀림(계약 → T11), 안내 줄이 375px에서 세 칸으로 쪼개짐(계약 → T14).
- 화면 확인: e2e DB(`data/e2e.db`, 작업 124개)와 e2e 세션으로 라이트·다크 × 1440·375px, 홈·`/jobs` 8장 — 가로 넘침 0px, 콘솔 오류 0. 시안 `_4`와 구조·순서 같음.
  `/jobs`에서 "다음" → "2 / 7 페이지" 확인. "걸린 시간 0초"·"0분"은 3초 테스트 파일의 실제 값이다.
- 확인 못 함: 서버가 꺼진 상태의 배지(단위 테스트로만), 실제 YouTube 썸네일·진행 중 작업이 섞인 목록(e2e 데이터에 없음), Safari·Firefox.
