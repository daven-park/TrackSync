---
id: "016"
title: 정정 기록 (기계 트랙을 사람이 고친 내역)
status: Done
milestone: M4
domains: [TRK]
prd: [FR-16]
depends_on: ["012", "015"]
---

# 016 정정 기록

## 배경
DESIGN.md 3장의 제품 전략: 사용자가 기계 결과를 고친 내역은 그대로 라벨 데이터가 된다. 구간 분류 후보(015)와
이후 곡 인식(ML)이 만든 트랙을 사용자가 고치거나 지울 때, 변경 전후를 남긴다. 모델과 무관하게 지금 만들 수 있다.

## 사용자 스토리
- 개발자로서 사용자가 기계 결과를 어떻게 고쳤는지 모아, 분류기·인식 모델을 평가하고 개선하고 싶다.

## 요구사항
- R1. `track_corrections` 테이블 ([erd.md](../../docs/erd.md#track_corrections--016)).
- R2. `method != manual` 트랙을 수정하면 `update` 기록(변경 전·후 전체 값)을 남긴다.
- R3. `method != manual` 트랙을 지우면 `delete` 기록(변경 전 값, `trackId = null`, `sourceId` 유지)을 남긴다.
- R4. 수동 트랙의 변경은 기록하지 않는다.
- R5. 기록은 트랙 변경과 같은 세션·같은 트랜잭션이다 — 검증이 실패하면(422) 아무것도 쓰지 않고, 기록을 쓰다 실패하면 트랙 변경도
  함께 취소된다.
- R6. 값이 실제로 바뀌지 않은 수정(`PATCH {}`, 같은 값 재전송)은 기록하지 않는다 — 전후가 같은 기록은 라벨이 아니라 잡음이다.
- R7. 트랙이 지워지면(사용자 삭제든 시스템 삭제든) 그 트랙을 가리키던 모든 정정 기록의 `track_id`를 같은 트랜잭션에서
  NULL로 만든다. SQLite는 지운 행의 id를 재사용하므로(`tracks`에 AUTOINCREMENT 없음), 안 그러면 기록이 나중에 생긴
  **다른** 트랙을 가리킨다. 외래 키 `ON DELETE SET NULL`에 기대지 않고 `tracklist` service가 직접 한다.
- R8. 시스템이 후보를 지우는 일(015 `replace_candidate_tracks`)은 사용자 정정이 아니므로 `delete` 기록을 만들지 않는다. 다만 R7은
  적용된다 — 사용자가 시각만 고친 뒤 재생성으로 지워진 후보의 `update` 기록은 `track_id = null`, `source_id` 유지로 남는다.

## 수용 기준

| ID | 수용 기준 | 요구사항 | 티어 |
|---|---|---|---|
| AC-1 | Given 정정 기록, When 저장 후 읽으면, Then 값이 보존되고 `track_id`는 null일 수 있다 | R1 | unit |
| AC-2 | Given `segment` 트랙, When `PATCH {title}`, Then `update` 기록 1개, `before.title = null`, `after.title = 새 곡명`, `user_id`가 요청자다 | R2 | integration |
| AC-3 | Given `segment` 트랙, When `DELETE`, Then `delete` 기록 1개, `after_json = null`, `track_id = null`, `source_id`가 남는다 | R3 | integration |
| AC-4 | Given `manual` 트랙, When 수정·삭제, Then 기록이 생기지 않는다 | R4 | integration |
| AC-5 | Given `segment` 트랙, When 검증에 실패하는 `PATCH`(422), Then 기록이 생기지 않는다 | R5 | integration |
| AC-6 | Given `segment` 트랙, When 값이 바뀌지 않는 `PATCH {}`, Then 기록이 생기지 않는다 | R6 | integration |
| AC-7 | Given 정정 기록이 있는 `segment` 트랙, When `DELETE`, Then 이전 `update` 기록도 `track_id = null`이 되고 `source_id`는 남는다 | R7 | integration |
| AC-8 | Given 사용자가 시각만 고친 후보, When `replace_candidate_tracks`가 그 후보를 지우면, Then 그 `update` 기록은 `track_id = null`·`source_id` 유지이고 `delete` 기록은 생기지 않는다 | R7, R8 | unit |
| AC-9 | Given 정정된 후보가 재생성으로 지워지고, When 새 트랙이 같은 id를 받으면, Then 옛 정정 기록은 그 트랙을 가리키지 않는다 | R7 | unit |
| AC-10 | Given `segment` 트랙, When 정정 기록 저장이 실패하면(수정·삭제 모두), Then 트랙은 바뀌지도 지워지지도 않는다 | R5 | unit |

## 계약
[contract.md](contract.md). 도메인: [tracklist.md](../../docs/contracts/domains/tracklist.md#trackcorrection).

## 데이터 변경
`track_corrections` 테이블 추가 (ERD 반영됨). 새 테이블이라 `create_all`이 기존 DB에도 만든다. 기존 `tracks` 스키마는 바꾸지 않는다
(AUTOINCREMENT를 붙이려면 테이블을 다시 만들어야 해서 R7의 애플리케이션 규칙으로 대신한다).

## 범위 밖
- 정정 데이터 조회 API·내보내기 CLI — 평가 스펙(ML 보류 021)에서 필요해질 때
- 화면 변화 없음
- 작업(sources) 삭제 — MVP에 없다 (업로드 용량 초과 413이 방금 만든 작업 행을 지우는 경로는 트랙·정정이 아직 없다)

## 미결 사항
없음.

## 검증 기록

- 날짜: 2026-10-11
- 커밋 범위: `12e87f1..58ca689` (스펙·계약 갱신 `acb3fee`, 태스크 계획 `6bb9cd6`·`80e15a7`, 태스크 T1~T10)
- 백엔드 test-pipeline (고정 7단계 전부 통과)
  - ruff check / ruff format --check / mypy: 통과 (44 source files)
  - unit `186 passed`, integration `116 passed`, 커버리지 게이트 `302 passed, 4 deselected` — 라인·브랜치 100.00%, TOTAL 1152 stmts / 162 branches / 0 miss
    (`db/models.py` 102/0/0/0, `tracklist/schemas.py` 33/0/4/0, `tracklist/service.py` 57/0/16/0, `api/routers/tracks.py` 41/0/4/0 — 모두 100%)
  - e2e `4 passed`
- 프론트엔드 (코드 변경 없음, 회귀 확인): lint·typecheck 통과, Vitest `26 files, 159 passed` (구문 448/448, 브랜치 403/403, 함수 136/136, 라인 390/390), `next build` 통과, Playwright `16 passed`
- 수용 기준

  | AC | 테스트 | 결과 |
  |---|---|---|
  | AC-1 | test_tracklist_service.py::test_track_correction_record_persists, test_db_enums.py::test_correction_action_enum_matches_the_erd_value_set | 통과 |
  | AC-2 | test_tracks_api.py::test_updating_a_machine_track_records_a_correction | 통과 |
  | AC-3 | test_tracks_api.py::test_deleting_a_machine_track_records_a_correction | 통과 |
  | AC-4 | test_tracks_api.py::test_manual_track_changes_are_not_recorded | 통과 (확인 테스트) |
  | AC-5 | test_tracks_api.py::test_rejected_update_leaves_no_correction | 통과 (확인 테스트) |
  | AC-6 | test_tracks_api.py::test_unchanged_update_leaves_no_correction[2가지] | 통과 |
  | AC-7 | test_tracks_api.py::test_deleting_a_track_detaches_its_earlier_corrections | 통과 |
  | AC-8 | test_tracklist_service.py::test_replacing_candidates_detaches_their_corrections_without_logging_a_delete | 통과 |
  | AC-9 | test_tracklist_service.py::test_a_reused_track_id_does_not_inherit_old_corrections[2가지] | 통과 (확인 테스트) |
  | AC-10 | test_tracklist_service.py::test_failing_correction_write_rolls_back_the_track_change[2가지] | 통과 (확인 테스트) |

- 계약 대조: 응답은 012와 같다(외부 계약 변화 없음). `TrackCorrectionRecord`·`CorrectionAction`은 `db/models.py`에 ERD와 같은 열로, `before_json`/`after_json`은 `JSON` 열(`Mapped[dict[str, JsonValue]]`)이고 쓰기는 `TrackSnapshot.model_dump(mode="json")`, 읽기는 `TrackSnapshot.model_validate`로 좁힌다.
  `update_track(session, source, track, data, user)`·`delete_track(session, track, user)` 시그니처가 계약과 같고 라우터는 사용자만 넘긴다. 트랙 변경과 기록은 한 번의 `session.commit()`이다. 3.1: diff에 `Any`·`# type: ignore`·`cast`·맨 컬렉션·문자열 상태 리터럴 없음, 도메인의 `setlister.api` import 없음, 단일 구현 추상화 없음.
- 끊어진 `track_id` 방지: `PRAGMA foreign_keys`는 앱 엔진에서 꺼져 있다(`db/database.py`에 설정 없음, 확인값 0)이고 `tracks`에 AUTOINCREMENT가 없다. 그래서 외래 키에 기대지 않고 `delete_track`(그 트랙을 가리키던 기록 전부)과 `replace_candidate_tracks`(지울 후보를 가리키던 기록)가 같은 트랜잭션에서 `track_id`를 NULL로 만든다.
  `tracks` 스키마는 바꾸지 않았다. 수정 없이 AC-9 테스트를 돌리면 기록이 `track_id = 1`로 남아 재사용된 id 1의 트랙을 가리킴을 확인했다(`assert (1, 1) == (None, 1)`).
- 마이그레이션: 임시 파일 DB에 `track_corrections`를 뺀 옛 스키마와 작업 행을 만든 뒤 `Base.metadata.create_all`(startup과 같은 호출)을 부르자 `track_corrections`만 생기고 기존 작업 행은 그대로였다.
- 화면 확인: UI 변화 없음 — 해당 없음. 대신 임시 DB + TestClient 스크립트로 확인: (1) segment 후보 PATCH → `update` 기록 1개(전·후 전체 값, `user_id` = 요청자), (2) segment 트랙 DELETE → `delete` 기록(`track_id` null, `source_id` 유지, `after_json` null), (3) 수동 트랙 PATCH·DELETE → 기록 없음, (4) 422 PATCH → 기록 없음, (5) 시각만 고친 후보를 재생성으로 지우고 같은 id를 받은 후보·새 트랙이 생겨도 옛 기록은 `track_id` null.
- 데이터 격리: 테스트·스크립트는 임시 DB만 썼다. e2e 전 `data/setlister.db`의 `sources`는 비어 있었다.
- 구현 중 보정: (1) 기록 키는 ERD의 snake_case(`start_time` …)로 정했다(내부 라벨 데이터). (2) 값이 안 바뀐 PATCH는 기록하지 않는다(R6, 계약에 추가). (3) 분기가 생기는 T3 커밋이 브랜치 100%를 유지하도록 수동 트랙 확인 테스트(T4→T2)를 앞으로 옮겼다. (4) T5·T9·T10은 확인 테스트다. T9·T10은 수정을 되돌린 상태(T8 이전 코드, `commit` 순서를 바꾼 변형)에서 실패함을 확인했다.
