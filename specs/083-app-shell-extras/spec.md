---
id: "083"
title: 공통 셸 보강 (서버 상태·PRO 업그레이드·알림·프로필·사이드바 메뉴·이번 달 사용량)
status: In Progress
milestone: Post-MVP
domains: [UI, ING, IDN]
prd: [FR-27, FR-28, NFR-08, NFR-10]
depends_on: ["082"]
---

# 083 공통 셸 보강

## 배경
시안 `~/Downloads/tracksync_UI/_1`·`_2`·`_4`의 공통 셸에는 상단바의 "음악 인식 엔진 활성화" 상태, "PRO 업그레이드", 알림 종, 프로필(이름·플랜)과
사이드바의 메뉴 4개(업로드 & 분석·분석 결과·요금제 & 멤버십·실시간 스트림 모니터), 아래쪽 "AI 할당량" 카드가 있다. 지금 셸(`components/topbar.tsx`·`sidebar.tsx`)은
이메일·로그아웃과 메뉴 2개뿐이다. 사용자 결정은 [UI-ROADMAP-2026-12](../UI-ROADMAP-2026-12.md) 083.

코드에서 확인한 사실:
- 작업의 끝 상태는 `ingest/pipeline.py`의 세 곳에서 정해진다: `finalize_source`(done·partial·failed)와 `process_youtube_job`·`process_upload_job`의 `except`(failed). 알림은 이 세 곳에서 만든다.
- 새 최상위 패키지를 만들면 아키텍처 가드(`tests/test_architecture.py` `test_every_domain_package_is_covered_by_the_layering_guards`)에 등록해야 한다 → 알림 생성 함수는 `ingest/notifications.py`에 둔다.
- 기존 e2e·단위 테스트가 상단바의 이메일 글자와 "로그아웃" 버튼을 직접 찾는다(`e2e/shell.spec.ts`·`login.spec.ts`·`share-link.spec.ts`, `topbar.test.tsx`) → 프로필을 드롭다운에 숨기지 않고 **이메일·"Free 플랜"·로그아웃을 그대로 상단바에** 둔다.
- `e2e/shell.spec.ts`는 375px에서 메뉴가 한 줄(로고 줄 아래)이고 문서 가로 스크롤이 없기를 기대한다 → 메뉴 4개는 375px에서 **가로 스크롤되는 한 줄**로 둔다.
- 요금제(`/pricing`)·스트림 모니터(`/monitor`) 페이지는 084·087에서 만든다. 이 스펙의 링크는 그 주소를 가리키고, 원격 push는 모든 스펙이 끝난 뒤라 중간 상태가 밖에 보이지 않는다(로드맵).

## 사용자 스토리
- 스트리머로서 어느 화면에서든 분석이 끝났는지 알림으로 알고 바로 결과로 가고 싶다.
- 스트리머로서 이번 달에 얼마나 분석했는지 보고 싶다.
- 스트리머로서 요금제·스트림 모니터로 바로 가고 싶다.

## 요구사항
- R1. **알림 데이터.** 작업이 끝 상태(done·partial·failed)가 되면 그 작업 주인에게 알림 하나(`job_done`·`job_partial`·`job_failed`)가 생긴다. (FR-27)
- R2. **알림 API.** `GET /notifications`는 내 최근 알림 20개(최신순)와 안 읽은 수, `POST /notifications/read-all`은 모두 읽음(204). 비로그인 401. (FR-27)
- R3. **사용량 API.** `GET /jobs/usage`는 이번 달(UTC 달력) 내가 제출해 done·partial로 끝난 작업의 영상 길이 합(초)을 준다. 비로그인 401. (FR-28, NFR-10)
- R4. **상단바.** 왼쪽에 분석 서버 상태(768px 이상), 오른쪽에 "PRO 업그레이드"(`/pricing`), 알림 종, 프로필(첫 글자 아바타·이메일·"Free 플랜", 이메일·플랜은 768px 이상), 로그아웃. 비로그인이면 PRO·종·프로필 대신 "로그인". (FR-27)
- R5. **알림 목록.** 종을 누르면 알림 목록이 열리고(안 읽은 것 점), 항목을 누르면 그 작업 결과로 가며, "모두 읽음"이 안 읽은 수를 0으로 만든다. Escape·바깥 클릭으로 닫힌다. 안 읽은 알림이 있으면 종에 점이 있다. (FR-27)
- R6. **사이드바.** 메뉴 4개(업로드 & 분석 `/` · 분석 결과 `/jobs` · 요금제 & 멤버십 `/pricing` · 실시간 스트림 모니터 `/monitor`), 현재 경로 표시. 768px 미만은 가로 스크롤 한 줄. (FR-28)
- R7. **이번 달 사용량 카드.** 768px 이상 사이드바 아래에 "이번 달 사용량" "N시간 M분"과 "분석한 영상 길이 · 한도 없음". 사용량을 못 받으면(비로그인 등) 카드가 없다. (FR-28, NFR-10)
- R8. **회귀.** 기존 이름(로고·"로그아웃"·"로그인"·이메일·메뉴 두 개·"주 메뉴")과 375px 두 줄 셸은 그대로다. (NFR-08)

## 수용 기준

| ID | 수용 기준 (Given / When / Then) | 요구사항 | 티어 |
|---|---|---|---|
| AC-1 | Given 작업이 `finalize_source`로 done/partial/failed가 되거나 처리 중 예외로 failed가 되면, Then 그 주인의 `notifications`에 kind가 맞는 행 하나가 생긴다 | R1 | integration |
| AC-2 | Given 내 알림 25개(3개 안 읽음)와 남의 알림, When `GET /notifications`, Then 20개 최신순·`unreadCount` 3·각 항목 `{id, kind, jobId, jobTitle, createdAt, read}`; 비로그인 401 | R2 | integration |
| AC-3 | Given 안 읽은 알림, When `POST /notifications/read-all`, Then 204이고 다시 조회하면 `unreadCount` 0; 남의 알림은 그대로 | R2 | integration |
| AC-4 | Given 이번 달 done 3600초·partial 600초·failed 900초·지난달 done 1200초·남의 작업, When `GET /jobs/usage`, Then `{"monthSeconds": 4200}`; 비로그인 401 | R3 | integration |
| AC-5 | Given `fetchServerStatus`가 홈 머리와 상단바에서 같은 규칙(200 `{status:"ok"}` → connected, 그 밖 down), Then 홈 머리 테스트가 그대로 통과하고 상단바에 "분석 서버 연결됨"이 보인다 | R4 | unit |
| AC-6 | Given 로그인 상태, Then 상단바에 링크 "PRO 업그레이드"(`href="/pricing"`), 버튼 "알림", 아바타 첫 글자, 이메일, "Free 플랜", "로그아웃"이 있고; 비로그인이면 "로그인"만 있다 | R4, R8 | unit |
| AC-7 | Given 안 읽은 알림 2개, Then 종 이름이 "알림 (안 읽음 2개)"이고 점이 있으며, When 종을 누르면 목록 "알림 목록"에 항목(작업 제목·문구)이 `/jobs/{id}` 링크로 보이고, "모두 읽음" → `markAllRead` 호출 후 점이 사라지며, Escape로 닫힌다 | R5 | unit |
| AC-8 | Given 알림 0개, Then 목록에 "아직 알림이 없어요"이고 "모두 읽음"이 비활성 | R5 | unit |
| AC-9 | Given 경로 `/pricing`·`/monitor`, Then 사이드바 메뉴 4개가 있고 해당 메뉴가 `aria-current="page"`이며 아이콘이 있다; 메뉴 줄이 `overflow-x-auto`이고 항목이 `shrink-0`(768px 미만) | R6 | unit |
| AC-10 | Given 사용량 `monthSeconds` 4200, Then 카드 "이번 달 사용량"에 "1시간 10분"과 "분석한 영상 길이 · 한도 없음"; 실패·401이면 카드 없음 | R7 | unit |
| AC-11 | Given 실제 프런트·백엔드와 로그인한 e2e 사용자, When 파일을 올려 작업이 끝나면, Then 종에 안 읽은 점이 생기고 목록에 그 작업 알림이 있으며 누르면 결과 화면으로 가고, "모두 읽음" 뒤 점이 없다; 사이드바에 "이번 달 사용량"이 보인다 | R1~R7 | e2e |
| AC-12 | Given 기존 pytest·Playwright 전체(셸 375·1280 배치 포함), Then 통과한다 | R8 | e2e |
| AC-13 | Given 갱신된 문서, Then PRD FR-27·28, ERD `notifications`, 계약 색인, DESIGN.md 11장 셸 행이 이 스펙과 같다 | R1~R7 | 문서 (spec-verify에서 확인) |
| AC-14 | Given 홈·결과 화면을 라이트·다크 × 1440·375px로 봄(알림 목록 열림 포함), Then 시안처럼 상단바·사이드바가 놓이고 375px 가로 스크롤이 없다 | R4~R7 | 문서 (설계 대조 점검·spec-verify 스크린샷) |

## 계약
[contract.md](contract.md).

## 데이터 변경
새 테이블 `notifications` — [docs/erd.md](../../docs/erd.md)를 같은 커밋에서 고친다.

## 범위 밖
- 브라우저 푸시 알림(사용자 결정: 앱 안 목록만), 알림 개별 읽음·삭제, 실시간 갱신(목록은 열 때 다시 부름), 프로필 드롭다운·설정 링크(086), 할당량 한도(로드맵: 한도 없음), 스트림 감지 알림 종류(087에서 추가), 엔진 버전 표시(측정값 없음).

## 미결 사항
없음. 결정: [UI-ROADMAP-2026-12](../UI-ROADMAP-2026-12.md) 083. Claude 기본값: 알림 20개, 달은 UTC 달력, 플랜은 모두 "Free"(결제 없음).

## 검증 기록
spec-verify가 채운다.
