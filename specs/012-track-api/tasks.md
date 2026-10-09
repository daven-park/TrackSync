# 012 태스크

## 수용 기준 → 태스크

| AC | 태스크 |
|---|---|
| AC-1 | T1 |
| AC-2 | T2 |
| AC-3 | T3 |
| AC-4 | T4 |
| AC-5 | T5 |
| AC-6 | T6 |
| AC-7 | T7 |
| AC-8 | T8 |
| AC-9 | T9 |

## 태스크

### T1 트랙을 저장하고 시작 시각·id 순으로 조회한다
- AC: AC-1
- 테스트: unit — tests/test_tracklist_service.py::test_list_tracks_orders_by_start_time_then_id
- 수정 파일: src/setlister/api/models.py, src/setlister/tracklist/service.py
- 커밋: feat(tracklist): store tracks and list them in time order
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT

### T2 `POST /jobs/{id}/tracks`로 수동 트랙을 추가한다
- AC: AC-2
- 테스트: integration — tests/test_tracks_api.py::test_add_track_creates_a_manual_track
- 수정 파일: src/setlister/tracklist/schemas.py, src/setlister/tracklist/service.py, src/setlister/api/routers/tracks.py, src/setlister/api/main.py
- 커밋: feat(api): add tracks to a job manually
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT

### T3 잘못된 트랙 추가 요청을 422로 거절한다
- AC: AC-3
- 테스트: integration — tests/test_tracks_api.py::test_add_track_rejects_invalid_values (parametrize 5가지)
- 수정 파일: src/setlister/tracklist/schemas.py, src/setlister/tracklist/service.py
- 커밋: feat(tracklist): validate track times and titles
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT

### T4 `PATCH`는 보낸 필드만 바꾼다
- AC: AC-4
- 테스트: integration — tests/test_tracks_api.py::test_update_track_changes_only_sent_fields
- 수정 파일: src/setlister/tracklist/schemas.py, src/setlister/tracklist/service.py, src/setlister/api/routers/tracks.py
- 커밋: feat(api): edit a track partially
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT

### T5 `PATCH`로 끝 시각을 지울 수 있고, 곡명 지우기와 순서가 뒤집히는 값은 거절한다
- AC: AC-5
- 테스트: integration — tests/test_tracks_api.py::test_update_track_clears_optional_fields_and_rejects_invalid_results
- 수정 파일: src/setlister/tracklist/schemas.py, src/setlister/tracklist/service.py
- 커밋: feat(tracklist): validate partial track updates against stored values
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT

### T6 `DELETE`로 트랙을 지운다
- AC: AC-6
- 테스트: integration — tests/test_tracks_api.py::test_delete_track_removes_it
- 수정 파일: src/setlister/tracklist/service.py, src/setlister/api/routers/tracks.py
- 커밋: feat(api): delete a track
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT

### T7 남의 작업·없는 작업·다른 작업 트랙은 404, 비로그인은 401이다
- AC: AC-7
- 테스트: integration — tests/test_tracks_api.py::test_track_endpoints_hide_jobs_and_tracks_the_user_does_not_own (parametrize)
- 수정 파일: src/setlister/api/routers/tracks.py
- 커밋: fix(api): enforce job and track ownership on track endpoints
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT

### T8 타임라인이 트랙 목록을 준다
- AC: AC-8
- 테스트: integration — tests/test_timeline.py::test_get_timeline_includes_tracks_in_order
- 수정 파일: src/setlister/api/routers/timeline.py, src/setlister/api/schemas.py
- 커밋: feat(api): include tracks in the timeline
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT

### T9 작업 목록 항목에 트랙 수를 넣는다
- AC: AC-9
- 테스트: integration — tests/test_job_list.py::test_list_jobs_includes_track_count
- 수정 파일: src/setlister/api/routers/jobs.py, src/setlister/api/schemas.py
- 커밋: feat(api): include track counts in the job list
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT
