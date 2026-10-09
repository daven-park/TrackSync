# 005 태스크

기존 테스트 중 `check_youtube_size`를 patch하는 것(`tests/test_jobs_youtube.py`)은 T3에서 `probe_youtube` 기준으로
바꾼다 — 동작이 바뀌는 게 아니라 같은 경계를 새 이름으로 mock하는 것이다.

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

## 태스크

### T1 Source가 제목·플랫폼·URL·길이를 저장한다
- AC: AC-1
- 테스트: unit — tests/test_ingestion_models.py::test_source_record_persists_video_metadata
- 수정 파일: src/setlister/api/models.py
- 커밋: feat(api): store title, platform, url, and duration on Source
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT

### T2 YouTube 정보 조회가 용량 판정과 함께 제목·길이를 돌려준다
- AC: AC-2
- 테스트: unit — tests/test_size_check.py::test_probe_youtube_returns_title_duration_and_size_verdict
  (기존 `check_youtube_size` 테스트들은 `probe_youtube` 기준으로 옮긴다)
- 수정 파일: src/setlister/ingest/size_check.py
- 커밋: feat(ingest): probe YouTube title, duration, and size in one call
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT

### T3 YouTube 제출이 영상 메타데이터를 Source에 저장한다
- AC: AC-3
- 테스트: integration — tests/test_jobs_youtube.py::test_submit_youtube_job_stores_video_metadata
- 수정 파일: src/setlister/api/routers/jobs.py
- 커밋: feat(api): store YouTube metadata when a job is submitted
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT

### T4 정보를 읽을 수 없는 YouTube 링크는 422로 거절한다
- AC: AC-4
- 테스트: integration — tests/test_jobs_youtube.py::test_submit_youtube_job_rejects_unreadable_link_with_422
- 수정 파일: src/setlister/api/routers/jobs.py
- 커밋: fix(api): reject unreadable YouTube links with 422 instead of 500
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT

### T5 업로드 제출이 파일명을 제목으로, 플랫폼을 `upload`로 저장한다
- AC: AC-5
- 테스트: integration — tests/test_jobs_video.py::test_submit_video_job_stores_filename_as_title
- 수정 파일: src/setlister/api/routers/jobs.py
- 커밋: feat(api): store the upload filename as the job title
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT

### T6 업로드 파일명의 경로 요소를 버려 업로드 디렉터리 밖에 쓰지 않는다
- AC: AC-6
- 테스트: integration — tests/test_jobs_video.py::test_submit_video_job_ignores_path_components_in_filename
- 수정 파일: src/setlister/api/routers/jobs.py
- 커밋: fix(api): prevent path traversal through upload filenames
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT

### T7 청크 분할 후 비어 있는 길이를 마지막 청크 끝 시각으로 채운다
- AC: AC-7
- 테스트: unit — tests/test_upload_pipeline.py::test_process_upload_job_fills_duration_from_last_chunk
- 수정 파일: src/setlister/ingest/pipeline.py
- 커밋: feat(ingest): derive missing duration from the last chunk
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT

### T8 타임라인이 제목·플랫폼·URL·길이를 준다
- AC: AC-8
- 테스트: integration — tests/test_timeline.py::test_get_timeline_includes_video_metadata
- 수정 파일: src/setlister/api/routers/timeline.py, src/setlister/api/schemas.py
- 커밋: feat(api): include video metadata in the timeline
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT
