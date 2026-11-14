---
id: "027"
title: 챕터 줄
status: Done
milestone: Post-MVP
domains: [TRK, EXP, UI, SEG]
prd: [FR-19, FR-11, FR-12, FR-16]
depends_on: ["012", "013", "014", "016", "026"]
---

# 027 챕터 줄

## 배경
W-75는 댓글의 `00:00 🎙️ 라이브 시작 및 오프닝`을 요구한다. 현재 `TrackRecord`에는 종류가 없고
`TrackForm`은 곡만 추가한다. `formatComment`도 모든 제목을 곡으로 취급한다. 026의 메모 흐름에 이어
같은 목록에 사용자가 추가하는 비노래 표식을 넣는다. 모델·학습 데이터는 필요 없다.

## 사용자 스토리
- 스트리머로서 오프닝·토크·마무리도 노래와 함께 시간순 댓글로 복사하고 싶다.

## 요구사항
- R1 (FR-19). `tracks.kind`는 `song`(기본) 또는 `chapter`, 기존 행의 의미는 song이다. 기존 StrEnum/_str_enum 패턴을 따른다.
- R2 (FR-19). 챕터는 trim 후 1~200자 제목 필수, artist/confidence null, method manual이다. 시각·메모 규칙은 012·026을 따른다.
- R3 (FR-11, FR-19). 조회/생성/부분 수정에 kind를 노출한다. 제목 없는 챕터·artist 있는 챕터·알 수 없는 kind는 422. 인증 401/소유권 404를 유지한다.
- R4 (FR-16). 정정 스냅샷에 kind를 포함하고 기계 트랙의 챕터 전환도 정정으로 기록한다.
- R5 (FR-19). 015는 song 후보만 만든다. 챕터는 보존하며 겹치는 노래 후보 생성을 막지 않는다.
- R6 (FR-11, FR-19). 기존 추가 동작 옆에 챕터 추가를 제공한다. 챕터 행은 🎙️로 구별하고 아티스트 입력 없이 수정·삭제한다.
- R7 (FR-12, FR-19). 댓글/TXT는 `시각 🎙️ 제목`을 노래와 함께 startTime순으로 출력한다. 메모는 026처럼 괄호로 붙인다.
- R8 (FR-19). 비노래 표식인 챕터는 곡 수·가창시간에 포함하지 않는다.

## 수용 기준

| ID | 수용 기준 (Given / When / Then) | 요구사항 | 티어 |
|---|---|---|---|
| AC-1 | Given 소유한 작업, When kind 없이/ song으로 트랙 생성, Then song이며 기존 동작 유지; When chapter로 생성, Then title trim, artist/confidence null, method manual, timeline에 kind 포함 | R1~R3 | integration |
| AC-2 | When chapter에 artist, 빈/누락/null 제목, 잘못된/null kind를 POST/PATCH, Then 422; 거부된 수정은 데이터·정정 불변 | R2, R3 | integration |
| AC-3 | Given 트랙, When PATCH kind 전환, Then 보낸 키만 적용하고 합친 값 검증; chapter는 manual/null confidence; kind 생략 시 유지 | R2, R3 | integration |
| AC-4 | Given 기계 song, When chapter 전환, Then before.kind song/after.kind chapter 스냅샷과 method/confidence 변화가 한 정정에 남음 | R4 | integration |
| AC-5 | Given 비인증/남의 작업, When chapter POST/PATCH/조회, Then 401/404 | R3 | integration |
| AC-6 | Given 챕터와 겹치는 singing, When 후보 재생성 두 번, Then 챕터 보존·song 후보 생성·중복 없음 | R5 | unit |
| AC-7 | Given 트랙 응답, When 프론트 가드, Then song/chapter 수용, 미지정/잘못된 kind 거절 | R1, R3 | unit |
| AC-8 | Given 추가 폼, When 챕터 추가 선택, Then 제목/시각만으로 kind chapter POST, 저장 중 비활성·오류 시 값 보존·성공 시 목록 반영; 곡 모드로 복귀 가능 | R6 | unit |
| AC-9 | Given chapter 행, When 보기/수정, Then 🎙️ 표시·아티스트 입력 없음·제목/메모 수정과 삭제는 기존 경로 | R6 | unit |
| AC-10 | Given chapter/song/후보 혼합, When formatComment, Then 시간순 🎙️ 제목 및 메모 출력, 제목 없는 후보 제외 | R7 | unit |
| AC-11 | Given chapter/song 혼합, When 결과 헤더 계산, Then 곡 수·가창시간은 song만 | R8 | unit |
| AC-12 | Given chapter/song 혼합 작업, When GET /jobs, Then trackCount는 song만 | R8 | integration |
| AC-13 | Given 실제 로그인, When 곡/챕터 추가 후 reload·챕터 수정·전체 복사·삭제, Then 저장 유지·🎙️ 시간순 댓글·삭제 반영 | R3, R6, R7 | e2e |

## 계약
[contract.md](contract.md), [TRK](../../docs/contracts/domains/tracklist.md), [EXP](../../docs/contracts/domains/export.md).

## 데이터 변경
`tracks.kind` NOT NULL, 기본 song. StrEnum을 VARCHAR로 저장한다. 기존 데이터의 의미는 모두 song이지만
create_all은 기존 테이블에 열을 추가하거나 기존 행을 갱신하지 않는다. 마이그레이션 도구 없음.
사용자 DB는 수정하지 않으며 이 제약을 보고한다. 테스트는 메모리 DB/전용 e2e DB만 쓴다.

## 결정 / 미결 사항
미결 사항: 없음. 사용자 지시대로 무인 진행하며 다음을 결정했다.
- 지시된 확정안: kind song/chapter·StrEnum/_str_enum, chapter 제목 필수/artist·confidence null/method manual, 수동 추가만, API kind와 422, 스냅샷 kind, 🎙️ 행/댓글, Post-MVP·의존성은 그대로 반영.
- PATCH 종류 전환 허용: kind를 PATCH에 노출하라는 요구를 실제 전환으로 해석. artist는 자동 삭제하지 않고 명시적 null을 요구하여 입력 실수를 422로 알린다. 기존 제목 없는 후보는 제목도 함께 보내야 한다.
- 기계→챕터는 method manual·confidence null로 정규화하며 변경 전 method 기준으로 정정 기록: 챕터 불변식과 016의 학습 기록을 함께 유지한다. chapter→song은 manual/null을 유지한다. UI 전환 선택기는 범위 밖이다.
- 챕터는 후보 생성을 막지 않음: 토크 표식의 시점이 노래 구간 안에 있어도 노래 후보를 잃으면 안 된다.
- 챕터는 곡 수·가창시간에서 제외: 비노래 표식의 의미에 맞춘다. 후보 song은 기존처럼 곡 수에 포함한다.
- 폼은 모드 버튼 `트랙 추가`/`챕터 추가`와 기존 저장 버튼 `추가`를 재사용: 중복 폼·요청 로직을 만들지 않는다. 모드 변경 때 입력·오류를 초기화한다.
- 챕터도 endTime·note 허용: 공통 시간/메모 규칙 재사용. CSV 열/파일명은 유지하며 챕터도 한 행으로 포함, CSV에 kind·🎙️를 새로 넣지 않는다(댓글 요청 범위).
- FR-19 추가: PRD에 비노래 표식 요구가 없어 문서에 먼저 기록한다.

## 범위 밖
- 자동 챕터 감지, 플레이어 동기화, UI 종류 변환, CSV 새 열, 사용자 DB 마이그레이션 실행.

## 검증 기록
- 날짜: 2026-11-14. 구현 범위: `fd9aa4f..5ac4932`.
- 사전 조건: T1~T10 모든 체크 완료, 구현 커밋 후 clean 상태에서 검증 시작.
- 고정 backend 순서: ruff check → format --check → mypy → unit `188 passed` → integration `158 passed` → 전체 `346 passed, 4 deselected` → e2e `4 passed`. 라인·브랜치 100%, TOTAL `1193 / 0 / 168 / 0 / 100%`.
- 고정 frontend 순서: lint → typecheck → Vitest `27 passed (27)` 파일 / `176 passed (176)` 테스트 → build → Playwright `22 passed` (저장소 테스트 21개 + 임시 화면 검사 1개). 구문 `468/468`, 브랜치 `438/438`, 함수 `142/142`, 라인 `406/406` 모두 100%.
- 원문: `/tmp/setlister-027-backend.log`, `/tmp/setlister-027-backend-e2e.log`, `/tmp/setlister-027-frontend.log`, `/tmp/setlister-027-playwright.log`. 파일별 frontend 표는 Vitest 생성 coverage-final.json을 설치된 동일 @vitest/istanbul-lib-report로 출력한 `/tmp/setlister-027-frontend-per-file.log` (기본 text 출력은 파일 행 생략). 기존 async 라우트는 측정 항목 0개인 제외 래퍼라 별도 표에서 0 표시, 전체 게이트 100% 유지.

| AC | 실제 실행된 테스트 | 결과 |
|---|---|---|
| AC-1 | test_create_track_kind[None/song/chapter], test_get_timeline_includes_tracks_in_order | 통과 |
| AC-2 | test_create_chapter_rejects_invalid_values, test_patch_track_kind, 기존 test_add_track_rejects_invalid_values/test_update_track_clears_optional_fields_and_rejects_invalid_results | 통과 |
| AC-3 | test_patch_track_kind | 통과 |
| AC-4 | test_kind_conversion_records_a_correction | 통과 |
| AC-5 | test_track_endpoints_hide_jobs_and_tracks_the_user_does_not_own (chapter 본문), test_get_timeline_without_auth_returns_401/test_get_timeline_returns_404_for_another_users_video | 통과 |
| AC-6 | test_chapters_do_not_block_song_candidates | 통과 |
| AC-7 | narrows track kinds | 통과 |
| AC-8 | adds a chapter without an artist; keeps chapter input on failure and disables mode changes while saving | 통과 |
| AC-9 | renders and edits a chapter without an artist; deletes a chapter | 통과 |
| AC-10 | exports chapters alongside songs | 통과 |
| AC-11 | excludes chapters from singing time; excludes chapters from the song count | 통과 |
| AC-12 | test_job_track_count_excludes_chapters | 통과 |
| AC-13 | copies and edits a chapter alongside songs | 통과 |

- 계약↔코드: kind enum/default/nullable, camelCase·상태 코드·detail, 합친 값 검증, 수동 전환 및 변경 전 method 기준 정정, 후보 생성, UI 문구/상태, 댓글·메모·정렬·곡 통계 모두 일치. ERD/도메인 계약 일치. 금지 타입/역방향 의존/새 단일 구현 추상화 없음. PRD·스펙 색인 표의 행 사이 공백도 바로잡음.
- 화면: preview_start 도구가 없어 Playwright 실제 전용 e2e 서버/세션/3초 무음 업로드 사용(목 아님). 빈 목록·챕터 추가·422 시각 오류 표시·편집·메모 저장·노래와 섞인 댓글 확인. 스크린샷 `/tmp/setlister-ui/027/{light,dark}-{1280,375}.png` 및 `edit-{light,dark}-375.png` 총 6장 직접 확인. 가로 넘침·pageerror·예상 밖 console error 없음. 의도한 422 검증 요청의 브라우저 네트워크 로그 한 건은 별도 확인.
- 화면 검사 첫 실행은 예상한 422 로그까지 오류로 판정하여 `1 failed, 21 passed`. 제품 테스트는 모두 통과했으며 임시 검사 기대값을 정확한 422 한 건으로 보정한 뒤 같은 Playwright 전체 단계를 재실행하여 `22 passed`. 제품 수정/검증 실패 보완 태스크는 필요 없었음. 첫 로그 `/tmp/setlister-027-playwright-first.log` 보존.
- 로딩/네트워크 실패 화면은 기존 JobView/TrackForm 단위 테스트로 확인했고 브라우저에서 별도로 재현하지 않음.
- 사용자 DB 읽기 점검 sources 0행. 기존 사용자 DB는 수정하지 않음(수정 시각도 작업 전과 동일). 새 열이 없는 전용 data/e2e.db만 재생성. backend e2e도 전용 DB/DATA_ROOT 환경으로 실행. 기존 로컬 DB의 note/kind 자동 추가·기존 행 backfill은 지원하지 않아 사용자가 적용할 마이그레이션이 필요함.
- 공유 e2e 잠금 대기 후 정상 해제되어 진행했으며 30분 초과 stale 잠금 제거는 하지 않음.
