# 005 태스크

공통
- 파이프라인 테스트는 `setlister.ingest.pipeline.DATA_ROOT`를 `tmp_path / "sources"`로 monkeypatch한다
  (`tests/test_upload_pipeline.py`의 `isolated_data_root`).
- 업로드 라우트(`api/routers/jobs.py`)는 지금 `DATA_ROOT`를 import 시점 값으로 가져와서 위 monkeypatch가 닿지 않고,
  `tests/test_jobs_video.py`가 실제 `data/sources/<id>/upload/`에 쓴다. T5가 라우트를 호출 시점의
  `pipeline.DATA_ROOT`로 바꾸고 `test_jobs_video.py`에 같은 격리 fixture를 넣는다 — T6·T7의 RED(특히 T7의
  `../../evil.wav`)가 실제 `data/`에 쓰지 않게 하려는 선행 작업이다.
- yt-dlp는 `subprocess.run`을, 라우터 테스트는 `setlister.api.routers.jobs.probe_youtube`를 patch한다.

기존 테스트 변경
- T2: `tests/test_size_check.py`의 `check_youtube_size` 테스트 6개를 `probe_youtube` 기준으로 옮긴다. 라우터가 아직
  `check_youtube_size`를 부르므로 T2에서는 `check_youtube_size`를 `probe_youtube(url).within_limit` 래퍼로 남기고
  그 래퍼 테스트 1개를 둔다.
- T3: `tests/test_jobs_youtube.py`의 `check_youtube_size` patch를 `probe_youtube` patch로 바꾸고(같은 경계를 새 이름으로
  mock), 쓸 곳이 없어진 `check_youtube_size`와 그 래퍼 테스트를 지운다.

## 수용 기준 → 태스크

| AC | 태스크 |
|---|---|
| AC-1 | T1 |
| AC-2 | T2 |
| AC-3 | T3 |
| AC-4 | T4 |
| AC-5 | T6 (선행 T5) |
| AC-6 | T7 (선행 T5) |
| AC-7 | T8 |
| AC-8 | T9 |

## 태스크

### T1 Source가 제목·플랫폼·URL·길이를 저장한다
- AC: AC-1
- 테스트: unit — tests/test_ingestion_models.py::test_source_record_persists_video_metadata
- 수정 파일: src/setlister/api/models.py
- 커밋: feat(api): store title, platform, url, and duration on Source
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T2 YouTube 정보 조회가 용량 판정과 함께 제목·길이를 돌려준다
- AC: AC-2
- 테스트: unit — tests/test_size_check.py::test_probe_youtube_returns_title_duration_and_size_verdict
  (기존 `check_youtube_size` 테스트들은 `probe_youtube` 기준으로 옮긴다 — 위 "기존 테스트 변경")
- 수정 파일: src/setlister/ingest/size_check.py
- 커밋: feat(ingest): probe YouTube title, duration, and size in one call
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T3 YouTube 제출이 영상 메타데이터를 Source에 저장한다
- AC: AC-3
- 테스트: integration — tests/test_jobs_youtube.py::test_submit_youtube_job_stores_video_metadata
- 수정 파일: src/setlister/api/routers/jobs.py, src/setlister/ingest/size_check.py (`check_youtube_size` 삭제)
- 커밋: feat(api): store YouTube metadata when a job is submitted
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T4 정보를 읽을 수 없는 YouTube 링크는 422로 거절한다
- AC: AC-4
- 테스트: integration — tests/test_jobs_youtube.py::test_submit_youtube_job_rejects_unreadable_link_with_422
- 수정 파일: src/setlister/api/routers/jobs.py
- 커밋: fix(api): reject unreadable YouTube links with 422 instead of 500
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T5 업로드 라우트가 저장 위치를 호출 시점의 `pipeline.DATA_ROOT`에서 정한다
- AC: — (선행 리팩터링: T6·T7 테스트가 실제 `data/`에 쓰지 않도록 라우트를 테스트에서 격리 가능하게)
- 테스트: integration — tests/test_jobs_video.py::test_submit_video_job_saves_under_the_pipeline_data_root
  (`test_jobs_video.py`에 autouse `isolated_data_root` fixture 추가)
- 수정 파일: src/setlister/api/routers/jobs.py
- 커밋: fix(api): resolve the upload directory from pipeline.DATA_ROOT at request time
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T6 업로드 제출이 파일명을 제목으로, 플랫폼을 `upload`로 저장한다
- AC: AC-5
- 테스트: integration — tests/test_jobs_video.py::test_submit_video_job_stores_filename_as_title
- 수정 파일: src/setlister/api/routers/jobs.py
- 커밋: feat(api): store the upload filename as the job title
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T7 업로드 파일명의 경로 요소를 버려 업로드 디렉터리 밖에 쓰지 않는다
- AC: AC-6
- 테스트: integration — tests/test_jobs_video.py::test_submit_video_job_ignores_path_components_in_filename,
  tests/test_jobs_video.py::test_submit_video_job_falls_back_to_upload_for_dot_only_filename
- 수정 파일: src/setlister/api/routers/jobs.py
- 커밋: fix(api): prevent path traversal through upload filenames
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T8 청크 분할 후 비어 있는 길이를 마지막 청크 끝 시각으로 채운다
- AC: AC-7
- 테스트: unit — tests/test_upload_pipeline.py::test_process_upload_job_fills_duration_from_last_chunk,
  tests/test_upload_pipeline.py::test_process_upload_job_keeps_an_existing_duration
- 수정 파일: src/setlister/ingest/pipeline.py
- 커밋: feat(ingest): derive missing duration from the last chunk
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T9 타임라인이 제목·플랫폼·URL·길이를 준다
- AC: AC-8
- 테스트: integration — tests/test_timeline.py::test_get_timeline_includes_video_metadata
- 수정 파일: src/setlister/api/routers/timeline.py, src/setlister/api/schemas.py
- 커밋: feat(api): include video metadata in the timeline
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT
