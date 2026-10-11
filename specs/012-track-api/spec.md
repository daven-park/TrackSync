---
id: "012"
title: 트랙 API (조회·추가·수정·삭제)
status: Done
milestone: M2
domains: [TRK]
prd: [FR-11]
depends_on: ["005"]
---

# 012 트랙 API

## 배경
결과 화면에서 트랙리스트를 직접 만들고 고치려면 트랙을 저장할 곳과 API가 필요하다. 지금은 `tracks` 테이블도
엔드포인트도 없다. 이 스펙이 TRK 도메인의 첫 구현이다.

## 사용자 스토리
- 사용자로서 영상의 몇 분에 어떤 곡을 불렀는지 직접 추가하고, 틀린 것은 고치고 지우고 싶다.

## 요구사항
- R1. `tracks` 테이블 ([erd.md](../../docs/erd.md#tracks--012)). 목록은 시작 시각, 같으면 id 오름차순.
- R2. 트랙 추가: 시작 시각·곡명 필수, 끝 시각·아티스트 선택. `method=manual`, `confidence=null`. 201.
- R3. 트랙 수정: 보낸 필드만 바꾼다. 곡명은 null로 바꿀 수 없다. 끝 시각·아티스트는 null로 지울 수 있다.
- R4. 트랙 삭제: 204.
- R5. 검증은 [tracklist.md 불변식](../../docs/contracts/domains/tracklist.md#track)을 따르고 위반 시 422.
- R6. 남의 작업, 없는 작업, 그 작업에 속하지 않은 트랙은 404. 비로그인 401.
- R7. `GET /timeline`이 `tracks[]`를 준다.
- R8. `GET /jobs` 항목에 `trackCount`를 준다.
- R9. 트랙 로직은 `src/setlister/tracklist/` 패키지에 두고 라우터는 얇게 유지한다 (015·016이 재사용).

## 수용 기준

| ID | 수용 기준 | 요구사항 | 티어 |
|---|---|---|---|
| AC-1 | Given 시작 시각이 뒤섞인 트랙 3개(같은 시각 2개 포함), When `list_tracks`, Then 시작 시각·id 순이다 | R1, R9 | unit |
| AC-2 | When `POST /jobs/{id}/tracks` `{startTime: 874, title: "사건의 지평선", artist: "윤하"}`, Then 201, `method: "manual"`, `confidence: null`, 저장된다 | R2 | integration |
| AC-3 | Given 곡명 없음 / `startTime < 0` / `endTime ≤ startTime` / `startTime ≥ 영상 길이` / 공백뿐인 곡명, Then 각각 422 (본문은 [계약](contract.md#422-에러-본문)) | R5 | integration |
| AC-4 | Given 트랙, When `PATCH` `{title: "To. X"}`, Then 곡명만 바뀌고 나머지는 그대로다 | R3 | integration |
| AC-5 | Given 트랙, When `PATCH` `{endTime: null}`, Then 끝 시각이 지워지고, `PATCH` `{title: null}`이나 결과적으로 `endTime ≤ startTime`이 되는 값은 422다 | R3, R5 | integration |
| AC-6 | When `DELETE`, Then 204이고 다시 조회되지 않는다 | R4 | integration |
| AC-7 | Given 남의 작업 / 없는 작업 / 다른 작업의 트랙 id / 비로그인, When POST·PATCH·DELETE, Then 404 / 404 / 404 / 401 | R6 | integration |
| AC-8 | Given 트랙 2개, When `GET /timeline/{id}`, Then `tracks`가 정렬 규칙대로 계약 필드와 함께 온다 | R7 | integration |
| AC-9 | Given 트랙 2개인 작업, When `GET /jobs`, Then 그 작업의 `trackCount`가 2다 | R8 | integration |

## 계약
[contract.md](contract.md). 도메인: [tracklist.md](../../docs/contracts/domains/tracklist.md).

## 데이터 변경
`tracks` 테이블 추가 (ERD 반영됨). 새 테이블이라 기존 로컬 DB도 시작 시 `create_all`로 자동 생성된다 (기존 테이블의 컬럼 변경 없음).

## 범위 밖
- 정정 기록 (016), 후보 트랙 생성 (015), 화면 (013)
- 챕터·메모·장르 (Post-MVP)

## 미결 사항
없음.

## 검증 기록
- 날짜: 2026-10-11. 커밋 범위 `eab5c1a..HEAD` (계약·태스크 문서 갱신 1개 + 구현 T1~T9 9개). 시작 커밋 `eab5c1a`.
- 백엔드: `ruff check`·`ruff format --check`·`mypy` 통과, unit `142 passed`, integration `108 passed`, 전체 게이트 `250 passed, 3 deselected`
  (라인·브랜치 TOTAL 1013 stmts / 144 branches, Miss 0, 파일 전부 100% — `api/routers/tracks.py` 41/0/4/0, `api/routers/jobs.py` 96/0/18/0, `api/routers/timeline.py` 16/0/2/0,
  `api/schemas.py` 75/0/0/0, `db/models.py` 72/0/0/0, `tracklist/schemas.py` 24/0/4/0, `tracklist/service.py` 36/0/10/0, `tracklist/__init__.py` 0), e2e(`pytest -m e2e`) `3 passed`.
- 프론트엔드: 코드를 고치지 않았다(가드가 모르는 필드를 허용 — `tracks`·`trackCount`는 013이 쓴다). 응답 모양이 바뀌었으므로 확인만: `pnpm lint`·`pnpm typecheck` 통과,
  Vitest `17 files, 88 passed`, Statements 212/212, Branches 229/229, Functions 61/61, Lines 190/190. build·Playwright는 돌리지 않았다(프론트 변경 없음).

| AC | 테스트 | 결과 |
|---|---|---|
| AC-1 | test_tracklist_service.py::test_list_tracks_orders_by_start_time_then_id | PASSED |
| AC-2 | test_tracks_api.py::test_add_track_creates_a_manual_track | PASSED |
| AC-3 | test_tracks_api.py::test_add_track_rejects_invalid_values[13가지], ::test_add_track_trims_text_and_skips_duration_rules_when_the_length_is_unknown, ::test_add_track_accepts_an_end_time_exactly_at_the_video_length | PASSED |
| AC-4 | test_tracks_api.py::test_update_track_changes_only_sent_fields | PASSED |
| AC-5 | test_tracks_api.py::test_update_track_clears_optional_fields_and_rejects_invalid_results[10가지], ::test_update_track_applies_valid_results_including_nulls_that_clear[5가지] | PASSED |
| AC-6 | test_tracks_api.py::test_delete_track_removes_it | PASSED |
| AC-7 | test_tracks_api.py::test_track_endpoints_hide_jobs_and_tracks_the_user_does_not_own[11가지: POST·PATCH·DELETE × 남의 작업·없는 작업·다른 작업의 트랙(POST 제외)·비로그인] | PASSED |
| AC-8 | test_timeline.py::test_get_timeline_includes_tracks_in_order | PASSED |
| AC-9 | test_job_list.py::test_list_jobs_includes_track_count, ::test_list_jobs_counts_chunk_progress_without_a_query_per_job (청크·트랙 쿼리 각 1개) | PASSED |

- 계약 대조: 경로·메서드·상태 코드(201/200/204/404/401/422)·camelCase 필드·`detail` 문자열 3개와 404 문구 2개가 contract.md와 같다. `TrackMethod`는 ERD 값 집합과 같은 테스트(`test_db_enums.py`)로 고정,
  `tracks` 컬럼은 ERD와 같다(`song_id`는 ML 보류라 제외). 등록은 계약대로 `jobs.router.include_router`(main.py는 다른 브랜치 작업 중이라 건드리지 않음 — 병합 뒤 main.py로 옮겨도 동작은 같다).
  010 계약의 `GET /jobs` 쿼리 수(4개)와 `trackCount`, ERD·도메인 계약·색인 갱신됨. CONTRIBUTING.md 3.1: `tracklist`는 `setlister.api`를 import하지 않고(`test_architecture.py`가 `tracklist`를 검사),
  diff에 `Any`·`# type: ignore`·맨 컬렉션·문자열 상태 리터럴 없음, 구현이 하나뿐인 추상화 없음(`tracklist/`는 모듈 함수).
- 마이그레이션: 기존 컬럼 변경 없음. 임시 파일 DB에서 `tracks`를 뺀 옛 스키마를 만들고 작업 행을 넣은 뒤 `Base.metadata.create_all`(startup과 같은 호출)을 부르자 `tracks`가 생기고 기존 작업 행은 그대로였다.
- 데이터 격리: 실행 전후 `data/setlister.db` 작업 행 0개, `data/sources` 수정 시각 그대로(Sep 7 14:18).
- 예시 요청·응답(임시 DB, TestClient): `POST /jobs/1/tracks {"startTime":874,"endTime":1096,"title":"사건의 지평선","artist":"윤하"}` → `201 {"id":1,"startTime":874.0,"endTime":1096.0,"title":"사건의 지평선","artist":"윤하","confidence":null,"method":"manual"}`;
  `PATCH …/1 {"title":"To. X","endTime":null}` → `200 {…"endTime":null,"title":"To. X"…}`; `PATCH …/1 {"title":null}` → `422 {"detail":[{"type":"value_error","loc":["body"],"msg":"Value error, title cannot be null",…}]}`;
  `POST … {"startTime":20000,"title":"x"}` → `422 {"detail":"startTime must be less than the video duration"}`; `GET /timeline/1` → `…"tracks":[{"id":2,"startTime":10.0,…},{"id":1,"startTime":874.0,…}]`;
  `GET /jobs` → `…"progress":null,"trackCount":2,…`; `DELETE …/1` → `204`, 다시 → `404 {"detail":"no track with that id"}`; 쿠키 없이 → `401`.
- 구현 중 보정: (1) T7은 소유권 확인을 T2·T4·T6의 라우터가 이미 하므로 확인 테스트가 됐다 — 커밋 type을 `fix`에서 `test`로 바꿨다. (2) T2에 404 테스트 하나를 더했다(소유권 분기를 테스트 없이 커밋하지 않으려고).
  (3) `Infinity`를 실은 요청은 FastAPI가 오류 본문을 직렬화하다 500이 된다(아래 범위 밖 참고) — 해당 케이스는 테스트하지 않았다.
- UI 없음: 화면 확인 해당 없음.

