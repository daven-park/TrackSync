# 016 태스크

공통: 백엔드만. VERIFY = `uv run ruff check . && uv run ruff format --check . && uv run mypy && uv run pytest -q`.
API 테스트는 `tests/test_tracks_api.py`의 `authed_client` 픽스처(in-memory DB + 로그인 쿠키), service 테스트는
`tests/test_tracklist_service.py`의 `session` 픽스처를 쓴다. `before_json`/`after_json`은 `TrackSnapshot.model_validate(...)`로 읽어 단언한다.
SQLite id 재사용: `tracks`에 AUTOINCREMENT가 없어 가장 큰 id를 지우면 다음 insert가 같은 id를 받는다 (T9가 이걸 재현한다).

## 수용 기준 → 태스크

| AC | 태스크 |
|---|---|
| AC-1 | T1 |
| AC-2 | T3 |
| AC-3 | T4 |
| AC-4 | T2 |
| AC-5 | T5 |
| AC-6 | T6 |
| AC-7 | T7 |
| AC-8 | T8 |
| AC-9 | T9 |
| AC-10 | T10 |

## 태스크

### T1 정정 기록을 저장하고 읽는다
- AC: AC-1
- 테스트: unit — tests/test_tracklist_service.py::test_track_correction_record_persists, tests/test_db_enums.py::test_correction_action_enum_matches_the_erd_value_set
- 수정 파일: src/setlister/db/models.py (`CorrectionAction`, `TrackCorrectionRecord`)
- 커밋: feat(tracklist): add track correction records
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T2 수동 트랙의 변경은 기록하지 않는다
- AC: AC-4
- 유형: 확인 테스트 — 아직 아무것도 기록하지 않으므로 처음부터 통과한다. 기계 트랙 기록(T3·T4)이 생기기 전에 "수동은 거른다" 분기를 테스트가 먼저 지키게 한다(분기가 생기는 커밋이 브랜치 100%를 유지하려면 수동 쪽 테스트가 이미 있어야 한다)
- 테스트: integration — tests/test_tracks_api.py::test_manual_track_changes_are_not_recorded
- 수정 파일: tests/test_tracks_api.py
- 커밋: test(tracklist): skip corrections for manual tracks
- [x] RED N/A (T3에서 구현)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T3 기계 트랙을 수정하면 변경 전·후를 기록한다
- AC: AC-2
- 테스트: integration — tests/test_tracks_api.py::test_updating_a_machine_track_records_a_correction
- 수정 파일: src/setlister/tracklist/schemas.py (`TrackSnapshot`), src/setlister/tracklist/service.py, src/setlister/api/routers/tracks.py (3개: 스냅샷 타입이 같은 동작에 필요)
- 커밋: feat(tracklist): record corrections to machine-made tracks
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T4 기계 트랙을 지우면 삭제를 기록한다
- AC: AC-3
- 테스트: integration — tests/test_tracks_api.py::test_deleting_a_machine_track_records_a_correction
- 수정 파일: src/setlister/tracklist/service.py, src/setlister/api/routers/tracks.py
- 커밋: feat(tracklist): record deletions of machine-made tracks
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T5 검증에 실패한 수정은 기록을 남기지 않는다
- AC: AC-5
- 유형: 확인 테스트 — 검증이 기록보다 먼저면 T3 이후 통과한다
- 테스트: integration — tests/test_tracks_api.py::test_rejected_update_leaves_no_correction
- 수정 파일: tests/test_tracks_api.py
- 커밋: test(tracklist): leave no correction for rejected updates
- [x] RED N/A (T3에서 구현)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T6 값이 바뀌지 않는 수정은 기록하지 않는다
- AC: AC-6
- 테스트: integration — tests/test_tracks_api.py::test_unchanged_update_leaves_no_correction (`PATCH {}`와 현재와 같은 값 재전송)
- 수정 파일: src/setlister/tracklist/service.py
- 커밋: feat(tracklist): skip corrections that change nothing
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T7 트랙을 지우면 그 트랙의 이전 정정 기록이 트랙을 가리키지 않는다
- AC: AC-7
- 테스트: integration — tests/test_tracks_api.py::test_deleting_a_track_detaches_its_earlier_corrections (PATCH 뒤 DELETE: 두 기록 모두 `track_id = null`, `source_id` 유지)
- 수정 파일: src/setlister/tracklist/service.py (`delete_track`)
- 커밋: feat(tracklist): detach earlier corrections when a track is deleted
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T8 후보를 시스템이 재생성하며 지워도 정정 기록은 남고 트랙을 가리키지 않는다
- AC: AC-8
- 테스트: unit — tests/test_tracklist_service.py::test_replacing_candidates_detaches_their_corrections_without_logging_a_delete
- 수정 파일: src/setlister/tracklist/service.py (`replace_candidate_tracks`)
- 커밋: feat(tracklist): detach corrections from candidates the system replaces
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T9 지운 트랙의 id를 새 트랙이 받아도 옛 정정 기록은 그 트랙을 가리키지 않는다
- AC: AC-9
- 유형: 확인 테스트 — T8 이후 통과한다 (id 재사용 시나리오 재현: 후보 정정 → 재생성 → 새 후보·수동 트랙이 같은 id를 받음)
- 테스트: unit — tests/test_tracklist_service.py::test_a_reused_track_id_does_not_inherit_old_corrections
- 수정 파일: tests/test_tracklist_service.py
- 커밋: test(tracklist): a reused track id inherits no old corrections
- [x] RED N/A (T8에서 구현)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T10 정정 기록 저장이 실패하면 트랙 변경도 반영되지 않는다
- AC: AC-10
- 유형: 확인 테스트 — 트랙 변경과 기록이 한 번의 commit이면 T2·T3 이후 통과한다
- 테스트: unit — tests/test_tracklist_service.py::test_failing_correction_write_rolls_back_the_track_change (수정·삭제 각각. 저장 안 된 `UserRecord`(id 없음)로 `user_id` NOT NULL 위반을 일으키고, 새 세션으로 트랙이 그대로인지 본다. 임시 파일 DB)
- 수정 파일: tests/test_tracklist_service.py
- 커밋: test(tracklist): roll back the track change when its correction fails
- [x] RED N/A (T3·T4에서 구현)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT
