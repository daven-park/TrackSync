# 016 태스크

## 수용 기준 → 태스크

| AC | 태스크 |
|---|---|
| AC-1 | T1 |
| AC-2 | T2 |
| AC-3 | T3 |
| AC-4 | T4 |
| AC-5 | T5 |

## 태스크

### T1 정정 기록을 저장하고 읽는다
- AC: AC-1
- 테스트: unit — tests/test_tracklist_service.py::test_track_correction_record_persists
- 수정 파일: src/setlister/api/models.py
- 커밋: feat(tracklist): add track correction records
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT

### T2 기계 트랙을 수정하면 변경 전·후를 기록한다
- AC: AC-2
- 테스트: integration — tests/test_tracks_api.py::test_updating_a_machine_track_records_a_correction
- 수정 파일: src/setlister/tracklist/service.py, src/setlister/api/routers/tracks.py
- 커밋: feat(tracklist): record corrections to machine-made tracks
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT

### T3 기계 트랙을 지우면 삭제를 기록한다
- AC: AC-3
- 테스트: integration — tests/test_tracks_api.py::test_deleting_a_machine_track_records_a_correction
- 수정 파일: src/setlister/tracklist/service.py, src/setlister/api/routers/tracks.py
- 커밋: feat(tracklist): record deletions of machine-made tracks
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT

### T4 수동 트랙의 변경은 기록하지 않는다
- AC: AC-4
- 유형: 확인 테스트 — T2·T3가 method로 거르면 처음부터 통과할 수 있다
- 테스트: integration — tests/test_tracks_api.py::test_manual_track_changes_are_not_recorded
- 수정 파일: tests/test_tracks_api.py
- 커밋: test(tracklist): skip corrections for manual tracks
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT

### T5 검증에 실패한 수정은 기록을 남기지 않는다
- AC: AC-5
- 유형: 확인 테스트 — 검증이 기록보다 먼저면 처음부터 통과할 수 있다
- 테스트: integration — tests/test_tracks_api.py::test_rejected_update_leaves_no_correction
- 수정 파일: tests/test_tracks_api.py
- 커밋: test(tracklist): leave no correction for rejected updates
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT
