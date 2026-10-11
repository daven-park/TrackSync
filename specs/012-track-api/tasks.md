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
- 테스트: unit — tests/test_tracklist_service.py::test_list_tracks_orders_by_start_time_then_id, tests/test_db_enums.py (TrackMethod 값 집합을 ERD와 대조)
- 수정 파일: src/setlister/db/models.py (`TrackMethod`, `TrackRecord`), src/setlister/tracklist/__init__.py, src/setlister/tracklist/service.py, tests/test_architecture.py (`tracklist`를 도메인 패키지 목록에 추가)
- 커밋: feat(tracklist): store tracks and list them in time order
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T2 `POST /jobs/{id}/tracks`로 수동 트랙을 추가한다
- AC: AC-2
- 테스트: integration — tests/test_tracks_api.py::test_add_track_creates_a_manual_track
- 수정 파일: src/setlister/tracklist/schemas.py, src/setlister/tracklist/service.py, src/setlister/api/routers/tracks.py, src/setlister/api/schemas.py (`TrackOut`), src/setlister/api/routers/jobs.py (`include_router` — main.py는 다른 브랜치가 고치는 중이라 건드리지 않는다)
- 메모: 작업 소유권 확인(404)은 여기서 함께 만든다 — 소유권 없는 임시 엔드포인트를 만들지 않는다.
- 커밋: feat(api): add tracks to a job manually
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T3 잘못된 트랙 추가 요청을 422로 거절한다
- AC: AC-3
- 테스트: integration — tests/test_tracks_api.py::test_add_track_rejects_invalid_values (parametrize 5가지, 계약의 `detail` 원문까지 대조). "곡명 없음"은 T2의 필수 필드로 이미 422라 `N/A (T2에서 구현)`일 수 있다
- 수정 파일: src/setlister/tracklist/schemas.py (범위·길이·공백·NaN), src/setlister/tracklist/service.py (`TrackValidationError`), src/setlister/api/routers/tracks.py (422 변환)
- 커밋: feat(tracklist): validate track times and titles
- [x] RED (13건 중 10건 실패 확인; 곡명 없음·null 곡명·모르는 키는 N/A (T2에서 구현))  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T4 `PATCH`는 보낸 필드만 바꾼다
- AC: AC-4
- 테스트: integration — tests/test_tracks_api.py::test_update_track_changes_only_sent_fields
- 수정 파일: src/setlister/tracklist/schemas.py (`TrackUpdate`, `model_fields_set`), src/setlister/tracklist/service.py, src/setlister/api/routers/tracks.py
- 커밋: feat(api): edit a track partially
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T5 `PATCH`로 끝 시각을 지울 수 있고, 곡명 지우기와 순서가 뒤집히는 값은 거절한다
- AC: AC-5
- 테스트: integration — tests/test_tracks_api.py::test_update_track_clears_optional_fields_and_rejects_invalid_results, test_update_track_applies_valid_results_including_nulls_that_clear. 보낸 키만 적용하는 방식이 T4에서 `null`도 그대로 적용하므로 "끝 시각 지우기"는 `N/A (T4에서 구현)`일 수 있고, `title: null`·합친 결과 검증이 RED다
- 수정 파일: src/setlister/tracklist/schemas.py (null 불가 필드), src/setlister/tracklist/service.py (합친 값 검증)
- 커밋: feat(tracklist): validate partial track updates against stored values
- [x] RED (10건 중 6건 실패 확인; 끝 시각·아티스트 지우기는 N/A (T4에서 구현))  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T6 `DELETE`로 트랙을 지운다
- AC: AC-6
- 테스트: integration — tests/test_tracks_api.py::test_delete_track_removes_it
- 수정 파일: src/setlister/tracklist/service.py, src/setlister/api/routers/tracks.py
- 커밋: feat(api): delete a track
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T7 남의 작업·없는 작업·다른 작업 트랙은 404, 비로그인은 401이다
- AC: AC-7
- 테스트: integration — tests/test_tracks_api.py::test_track_endpoints_hide_jobs_and_tracks_the_user_does_not_own (parametrize: POST·PATCH·DELETE × 남의 작업·없는 작업·다른 작업의 트랙·비로그인)
- 수정 파일: tests/test_tracks_api.py만. 소유권 확인은 T2·T4·T6의 라우터가 이미 하므로 이 태스크는 그 동작을 못 박는 테스트다 — RED는 `N/A (T2·T4·T6에서 구현)`
- 커밋: test(api): pin job and track ownership on track endpoints
- [x] RED N/A (T2·T4·T6에서 구현)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T8 타임라인이 트랙 목록을 준다
- AC: AC-8
- 테스트: integration — tests/test_timeline.py::test_get_timeline_includes_tracks_in_order
- 수정 파일: src/setlister/api/routers/timeline.py, src/setlister/api/schemas.py (`TimelineOut.tracks`)
- 커밋: feat(api): include tracks in the timeline
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T9 작업 목록 항목에 트랙 수를 넣는다
- AC: AC-9
- 테스트: integration — tests/test_job_list.py::test_list_jobs_includes_track_count, 그리고 N+1 테스트(`test_list_jobs_counts_chunk_progress_without_a_query_per_job`)에 트랙을 더해 `FROM tracks` 쿼리가 1개임을 확인
- 수정 파일: src/setlister/api/routers/jobs.py (청크 집계 옆에 트랙 수 집계 쿼리 1개), src/setlister/api/schemas.py (`JobSummaryOut.trackCount`)
- 커밋: feat(api): include track counts in the job list
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT
