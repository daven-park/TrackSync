# 01 — M1 수집 (Ingestion)

목표: URL/파일을 제출하면 오디오를 청크로 나눠 처리하고, 처리 상태가 끝(`done`/`partial`/`failed`)까지
가며, 재시작·일시적 실패에도 복구되고, 끝나면 임시 파일이 남지 않는다. 설계는 [DESIGN.md 7장](../DESIGN.md#7-수집ingestion-파이프라인-상세-설계).

**API 계약** (프론트가 이 모양을 전제로 짜여 있다):

| Method | URI | 용도 |
|---|---|---|
| `POST` | `/jobs/video` | 파일 업로드로 작업 생성 (`multipart/form-data`, 필드명 `file`) |
| `POST` | `/jobs/youtube` | YouTube URL로 작업 생성 (`{"url": "..."}`) |
| `GET` | `/jobs/{jobId}` | 작업 상태 폴링 (`status`, `progressText`, `steps`, `updatedAt`) |
| `GET` | `/timeline/{videoId}` | 영상의 세그먼트 목록 (`segments[]`, 시간순) |

지금은 `jobId`와 `videoId`가 둘 다 `Source.id`다. 상태값은 소문자 — `Source.status`:
`queued → downloading → extracting_audio → segmenting → done | partial | failed` (CONTRIBUTING.md 4.1).

---

## 완료 (ING-1 ~ ING-9, 옛 Task 1~9)

### ING-1 Source/Chunk DB 모델

| ID | 동작 | 테스트 |
|---|---|---|
| ING-1.1 | Source를 저장하고 다시 읽으면 상태가 보존된다 | test_ingestion_models.py::test_source_record_persists_status |
| ING-1.2 | Chunk는 (source_id, chunk_index) 조합이 유일하다 | test_ingestion_models.py::test_chunk_record_rejects_duplicate_source_and_index |
| ING-1.3 | 한 Source의 청크를 chunk_index 순으로 조회한다 | test_ingestion_models.py::test_chunks_for_a_source_can_be_queried_in_index_order |

### ING-2 ffmpeg 오디오 추출 + 청크 분할

| ID | 동작 | 테스트 |
|---|---|---|
| ING-2.1 | ffprobe 출력에서 길이(초)를 파싱한다 | test_ffmpeg.py::test_probe_duration_parses_ffprobe_output |
| ING-2.2 | ffprobe가 실패하면 명확한 예외를 던진다 | test_ffmpeg.py::test_probe_duration_raises_on_ffprobe_failure |
| ING-2.3 | 청크마다 ffmpeg를 한 번씩 올바른 인자(`-ss/-t`, 모노, 22050Hz)로 호출한다 | test_ffmpeg.py::test_extract_and_chunk_calls_ffmpeg_once_per_chunk_with_expected_args |
| ING-2.4 | ffmpeg가 실패하면 몇 번째 청크인지 담아 예외를 던진다 | test_ffmpeg.py::test_extract_and_chunk_raises_clearly_on_ffmpeg_failure |
| ING-2.5 | 실제 ffmpeg로 합성 오디오를 예상 개수의 청크 파일로 나눈다 (e2e) | test_e2e_ffmpeg.py::test_extract_and_chunk_produces_real_chunk_files |

**구현 메모**: 원래 설계는 "segment muxer로 1-pass에 겹침까지"였지만 segment muxer는 겹치는
세그먼트를 못 만든다. 청크마다 `ffmpeg -ss <시작> -t <길이>`를 따로 호출한다 — `-ss`가 `-i` 앞이라
디코딩 없이 seek하므로 N번 호출해도 비싸지 않다. DESIGN.md 7장에 반영됨.

### ING-3 사전 용량 체크

| ID | 동작 | 테스트 |
|---|---|---|
| ING-3.1 | YouTube 예상 용량이 한도 이하면 통과한다 | test_size_check.py::test_check_youtube_size_passes_when_under_cap |
| ING-3.2 | YouTube 예상 용량이 한도를 넘으면 거부한다 | test_size_check.py::test_check_youtube_size_rejects_when_over_cap |
| ING-3.3 | `filesize`가 없으면 `filesize_approx`를 쓴다 | test_size_check.py::test_check_youtube_size_falls_back_to_filesize_approx |
| ING-3.4 | 크기 정보가 없으면 길이 × 128kbps로 추정한다 | test_size_check.py::test_check_youtube_size_estimates_from_duration_when_filesize_missing |
| ING-3.5 | yt-dlp가 실패하면 예외를 던진다 | test_size_check.py::test_check_youtube_size_raises_when_ytdlp_fails |
| ING-3.6 | 크기도 길이도 없으면 예외를 던진다 | test_size_check.py::test_check_youtube_size_raises_when_no_size_or_duration_available |
| ING-3.7 | 업로드 Content-Length가 한도 이하면 통과한다 | test_size_check.py::test_check_upload_size_passes_when_under_cap |
| ING-3.8 | 업로드 Content-Length가 한도를 넘으면 거부한다 | test_size_check.py::test_check_upload_size_rejects_when_over_cap |
| ING-3.9 | Content-Length가 없으면 여기선 통과시킨다 (실제 방어는 ING-5.2) | test_size_check.py::test_check_upload_size_allows_through_when_header_missing |

### ING-4 `POST /jobs/youtube`

| ID | 동작 | 테스트 |
|---|---|---|
| ING-4.1 | yt-dlp로 받은 오디오 파일 경로를 반환한다 | test_youtube_download.py::test_download_youtube_audio_returns_the_downloaded_file_path |
| ING-4.2 | yt-dlp가 실패하면 명확한 예외를 던진다 | test_youtube_download.py::test_download_youtube_audio_raises_clearly_on_yt_dlp_failure |
| ING-4.3 | yt-dlp가 성공했는데 출력 파일이 없으면 예외를 던진다 | test_youtube_download.py::test_download_youtube_audio_raises_when_no_output_file_found |
| ING-4.4 | 유튜브 작업이 청크를 기록하고 `segmenting`으로 넘어간다 | test_youtube_pipeline.py::test_process_youtube_job_records_chunks_and_marks_segmenting |
| ING-4.5 | 처리 중 오류면 `failed`로 표시하고 예외를 다시 던진다 | test_youtube_pipeline.py::test_process_youtube_job_marks_failed_and_reraises_on_error |
| ING-4.6 | 없는 Source id면 예외를 던진다 | test_youtube_pipeline.py::test_process_youtube_job_raises_for_unknown_source_id |
| ING-4.7 | 백그라운드 진입점이 자기 DB 세션을 연다 | test_youtube_pipeline.py::test_run_youtube_job_wires_its_own_session |
| ING-4.8 | 인증된 제출은 `queued` Source를 만들고 202 + `jobId`를 반환한다 | test_jobs_youtube.py::test_submit_youtube_job_creates_a_queued_source |
| ING-4.9 | 용량 초과 URL은 413으로 거부한다 | test_jobs_youtube.py::test_submit_youtube_job_rejects_oversized_video |
| ING-4.10 | 비인증 제출은 401이다 | test_jobs_youtube.py::test_submit_youtube_job_without_auth_returns_401 |
| ING-4.11 | 제출 시 백그라운드 처리를 예약한다 | test_jobs_youtube.py::test_submit_youtube_job_schedules_background_processing |

**구현 메모**: 응답 스키마 `JobCreatedOut`은 pydantic alias로 camelCase(`jobId`)를 유지한다 —
생성할 때 필드명이 아니라 **alias로** 넘겨야 mypy가 통과한다(`JobCreatedOut(jobId=...)`, CONTRIBUTING.md 4.1).

### ING-5 `POST /jobs/video`

| ID | 동작 | 테스트 |
|---|---|---|
| ING-5.1 | 업로드 제출은 `queued` Source를 만들고 202 + `jobId`를 반환한다 | test_jobs_video.py::test_submit_video_job_creates_a_queued_source |
| ING-5.2 | 한도를 넘는 업로드는 스트리밍 중간에 413으로 거부하고 부분 파일·Source를 지운다 | test_jobs_video.py::test_submit_video_job_rejects_oversized_upload_mid_stream |
| ING-5.3 | 비인증 업로드는 401이다 | test_jobs_video.py::test_submit_video_job_without_auth_returns_401 |
| ING-5.4 | 업로드 작업이 청크를 기록하고 `segmenting`으로 넘어간다 | test_upload_pipeline.py::test_process_upload_job_records_chunks_and_marks_segmenting |
| ING-5.5 | 손상된 파일은 `failed`로 남는다 | test_upload_pipeline.py::test_process_upload_job_marks_failed_on_corrupt_file |
| ING-5.6 | 없는 Source id면 예외를 던진다 | test_upload_pipeline.py::test_process_upload_job_raises_for_unknown_source_id |
| ING-5.7 | 백그라운드 진입점이 자기 DB 세션을 연다 | test_upload_pipeline.py::test_run_upload_job_wires_its_own_session |

**구현 메모**:
- 유튜브/업로드 공통 꼬리(청크 분할 → 기록 → 상태 전환)는 `pipeline.py`의 `_extract_chunks_and_finish`로
  공유한다. 리팩터링 전 ING-4 테스트가 그린인지 먼저 확인했다.
- 손상된 업로드는 별도 검증 없이 처리된다 — `extract_and_chunk`가 맨 먼저 ffprobe를 부르고, 실패
  예외가 `process_upload_job`의 `except`로 전파돼 `failed`가 된다.
- 500MB는 테스트로 못 올리므로 라우터 네임스페이스의 `FREE_TIER_MAX_BYTES`를 10바이트로 patch했다.
- `python-multipart` 의존성 추가, `File(...)` 기본 인자는 ruff bugbear 오탐이라
  `pyproject.toml` `extend-immutable-calls`에 추가.

### ING-6 청크 상태 추적 + 재개

| ID | 동작 | 테스트 |
|---|---|---|
| ING-6.1 | `done`이 아닌 청크만 조회한다 | test_resume.py::test_pending_chunks_excludes_done_chunks |
| ING-6.2 | 미완료 Source의 `processing` 청크를 `pending`으로 되돌린다 | test_resume.py::test_recover_incomplete_sources_resets_processing_chunks_to_pending |
| ING-6.3 | 끝난 Source(`done/partial/failed`)의 청크는 건드리지 않는다 | test_resume.py::test_recover_incomplete_sources_ignores_terminal_sources |
| ING-6.4 | startup 복구 진입점이 자기 DB 세션을 연다 | test_resume.py::test_recover_on_startup_wires_its_own_session |
| ING-6.5 | 앱 시작(lifespan) 시 복구를 호출한다 | test_startup_recovery.py::test_startup_triggers_incomplete_source_recovery |

**구현 메모**:
- 원래 계획은 `test_resume.py`를 integration으로 적었지만, FastAPI 없이 in-memory SQLite 세션만
  쓰므로 unit이다. lifespan을 실제로 띄우는 `test_startup_recovery.py`만 integration. 이 어긋남이
  F-4(티어 강제 훅)와 CONTRIBUTING.md 5.2 분류 규칙의 계기가 됐다.
- 복구는 청크를 `pending`으로 되돌리기만 하고 **재처리는 안 한다** — 그건 ING-11에서 한다.

### ING-7 청크 병렬 처리

| ID | 동작 | 테스트 |
|---|---|---|
| ING-7.1 | 처리기가 성공한 청크를 `done`으로 표시한다 | test_orchestrator.py::test_process_chunks_marks_each_chunk_done_on_success |
| ING-7.2 | 한 청크가 실패해도 그 청크만 `failed`, 나머지는 계속한다 | test_orchestrator.py::test_process_chunks_isolates_a_failing_chunk |
| ING-7.3 | 처리기를 안 넘기면 스텁 처리기를 쓴다 | test_orchestrator.py::test_process_chunks_uses_a_stub_processor_by_default |
| ING-7.4 | 실행기를 안 넘기면 실제 ProcessPoolExecutor를 쓴다 | test_orchestrator.py::test_process_chunks_defaults_to_a_real_process_pool |

**구현 메모**: `executor_factory`를 주입 가능하게 했다. 프로덕션은 `ProcessPoolExecutor`, 테스트는
`ThreadPoolExecutor` — `Mock`은 피클링이 안 돼 프로세스 경계를 못 넘기 때문이다. **이 시점까지
`process_chunks`는 작업 파이프라인 어디서도 호출되지 않는다** — 연결은 ING-10.

### ING-8 재시도 정책

| ID | 동작 | 테스트 |
|---|---|---|
| ING-8.1 | 일시적 실패 뒤 성공하면 결과를 반환한다 | test_retry.py::test_retry_with_backoff_succeeds_after_transient_failures |
| ING-8.2 | 최대 횟수를 넘기면 마지막 예외를 던진다 | test_retry.py::test_retry_with_backoff_raises_after_exhausting_attempts |
| ING-8.3 | 재시도 대상이 아닌 예외는 즉시 던진다 | test_retry.py::test_retry_with_backoff_does_not_retry_non_retryable_exceptions |
| ING-8.4 | 재시도 사이에 지정한 시간만큼 쉰다 | test_retry.py::test_retry_with_backoff_sleeps_between_retries |
| ING-8.5 | yt-dlp stderr에 네트워크 키워드가 있으면 `TransientError`로 분류한다 | test_youtube_download.py::test_download_youtube_audio_raises_transient_error_on_network_failure |
| ING-8.6 | 유튜브 작업이 일시적 다운로드 실패를 재시도한다 | test_youtube_pipeline.py::test_process_youtube_job_retries_transient_download_failures |

**구현 메모**: stderr 키워드 분류("timeout"/"connection"/"network" …)는 정확한 분류기가 아니라
휴리스틱이다 — 실제 실패 사례가 쌓이면 다듬는다. `retry_with_backoff` 끝의 도달 불가능한
`raise AssertionError`는 `# pragma: no cover`.

### ING-9 상태 폴링 + 타임라인 API

| ID | 동작 | 테스트 |
|---|---|---|
| ING-9.1 | 청크마다 원본 기준 시작/끝 시각을 반환한다 | test_ffmpeg.py::test_extract_and_chunk_reports_start_and_end_seconds_per_chunk |
| ING-9.2 | Chunk가 시작/끝 시각을 저장한다 | test_ingestion_models.py::test_chunk_record_persists_start_and_end_time |
| ING-9.3 | 시각을 안 넣은 Chunk는 None이다 | test_ingestion_models.py::test_chunk_record_start_and_end_time_default_to_none |
| ING-9.4 | 테이블이 없는 새 DB에서도 앱이 스키마를 만든 뒤 복구한다 | test_startup_recovery.py::test_startup_creates_schema_on_a_fresh_database_before_recovering |
| ING-9.5 | 진행 문구에 완료 청크 수가 반영된다 (`처리 중 (2/3)`) | test_job_status.py::test_get_job_status_reports_progress_from_completed_chunk_count |
| ING-9.6 | `queued`면 첫 단계만 완료로 표시한다 | test_job_status.py::test_get_job_status_marks_no_steps_done_for_a_still_queued_source |
| ING-9.7 | `done`이면 모든 단계를 완료로 표시한다 | test_job_status.py::test_get_job_status_marks_every_step_done_for_a_finished_source |
| ING-9.8 | `failed`면 어떤 단계도 완료로 표시하지 않는다 | test_job_status.py::test_get_job_status_marks_no_step_done_for_a_failed_source |
| ING-9.9 | 없는 job id는 404다 | test_job_status.py::test_get_job_status_returns_404_for_unknown_job_id |
| ING-9.10 | 남의 job은 404다 | test_job_status.py::test_get_job_status_returns_404_for_another_users_job |
| ING-9.11 | 비인증 상태 조회는 401이다 | test_job_status.py::test_get_job_status_without_auth_returns_401 |
| ING-9.12 | 타임라인은 모든 청크를 시간순으로 반환한다 | test_timeline.py::test_get_timeline_returns_all_chunks_in_time_order |
| ING-9.13 | 청크 분할 전이면 세그먼트가 빈 목록이다 | test_timeline.py::test_get_timeline_returns_empty_segments_before_chunking_completes |
| ING-9.14 | 없는 video id는 404다 | test_timeline.py::test_get_timeline_returns_404_for_unknown_video_id |
| ING-9.15 | 남의 영상은 404다 | test_timeline.py::test_get_timeline_returns_404_for_another_users_video |
| ING-9.16 | 비인증 타임라인 조회는 401이다 | test_timeline.py::test_get_timeline_without_auth_returns_401 |

**구현 메모**:
- **ING-9.1~9.3은 원래 계획에 없던 선행 작업이었다** — 청크 시각이 DB에 없어서 타임라인을 만들 수
  없었다. 이렇게 한 태스크가 리팩터링·버그수정·엔드포인트 2개로 불어난 것이 "동작 1개 = 태스크 1개"
  재구성의 직접적인 계기다(README 태스크 크기 규칙).
- **ING-9.4는 e2e가 잡은 실제 버그**: 스키마 생성이 `api/seed.py`(수동 스크립트)에만 있어서, 빈 DB로
  서버를 띄우면 ING-6.5의 startup 복구가 `sources` 테이블 조회에서 죽었다. 기존 테스트는
  `recover_on_startup`을 통째로 mock해서 이 경로를 본 적이 없었다. lifespan에서 복구 전에
  `Base.metadata.create_all(engine)`을 부른다(멱등이라 매 부팅마다 안전).
- `progressText`는 "상태 문구 + 청크가 있으면 `(완료/전체)`". 청크는 `segmenting`부터 생기므로 지금은
  그 단계에서만 개수가 붙는다.
- `steps`는 `queued/downloading/extracting_audio/segmenting` 4단계 고정. `done`/`partial`은 전부 완료,
  `failed`는 전부 미완료 — 실패 시점 단계가 `Source.status`에 남지 않기 때문.
- 타임라인은 완료 전 청크도 전부 포함하고 `status`로 구분한다.
- 남의 리소스는 403이 아니라 404 — 존재 여부를 흘리지 않는다.

---

## 남은 작업

### ING-10 청크 처리를 작업 파이프라인에 연결

지금은 작업이 `segmenting`에서 멈춘다. 청크 처리를 실제로 돌리고 최종 상태를 정한다.
테스트에서는 ING-7처럼 실행기를 `ThreadPoolExecutor`로 주입한다.

### ING-10.1 청크 기록 후 청크 처리를 실행해 청크가 `done`이 된다
- 테스트: unit — tests/test_upload_pipeline.py::test_process_upload_job_processes_recorded_chunks
- 수정 파일: src/setlister/ingest/pipeline.py
- 커밋: feat(ingest): run chunk processing after chunks are recorded
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT

### ING-10.2 모든 청크가 `done`이면 Source를 `done`으로 마무리한다
- 테스트: unit — tests/test_upload_pipeline.py::test_process_upload_job_marks_done_when_all_chunks_succeed
- 수정 파일: src/setlister/ingest/pipeline.py
- 커밋: feat(ingest): mark Source done when every chunk succeeds
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT

### ING-10.3 일부 청크만 실패하면 Source를 `partial`로 마무리한다
- 테스트: unit — tests/test_upload_pipeline.py::test_process_upload_job_marks_partial_when_some_chunks_fail
- 수정 파일: src/setlister/ingest/pipeline.py
- 커밋: feat(ingest): mark Source partial when some chunks fail
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT

### ING-10.4 모든 청크가 실패하면 Source를 `failed`로 마무리한다
- 테스트: unit — tests/test_upload_pipeline.py::test_process_upload_job_marks_failed_when_every_chunk_fails
- 수정 파일: src/setlister/ingest/pipeline.py
- 커밋: feat(ingest): mark Source failed when every chunk fails
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT

### ING-11 재시작 시 실제 재처리

### ING-11.1 startup 시 미완료 Source의 pending 청크를 실제로 처리한다
- 테스트: unit — tests/test_resume.py::test_recover_incomplete_sources_processes_pending_chunks
- 수정 파일: src/setlister/ingest/resume.py
- 커밋: feat(ingest): reprocess pending chunks on startup recovery
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT

### ING-11.2 재처리가 끝나면 Source 최종 상태를 정한다 (ING-10.2~10.4 로직 재사용)
- 테스트: unit — tests/test_resume.py::test_recover_incomplete_sources_finalizes_source_status
- 수정 파일: src/setlister/ingest/resume.py
- 커밋: feat(ingest): finalize Source status after startup reprocessing
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT

### ING-12 임시 파일 정리 (옛 Task 10)

원본/청크 오디오는 처리가 끝나면 남기지 않는다(DESIGN.md 9장 — 오디오 미보관). 처리 도중 서버가
죽은 경우는 재처리(ING-11)에 파일이 필요하므로 지우지 않는다.

### ING-12.1 Source가 `done`/`partial`로 끝나면 `data/sources/<id>` 디렉터리를 지운다
- 테스트: unit — tests/test_upload_pipeline.py::test_process_upload_job_removes_source_dir_after_finishing
- 수정 파일: src/setlister/ingest/pipeline.py
- 커밋: feat(ingest): delete source audio after processing finishes
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT

### ING-12.2 Source가 `failed`로 끝나도 디렉터리를 지운다
- 테스트: unit — tests/test_upload_pipeline.py::test_process_upload_job_removes_source_dir_after_failure
- 수정 파일: src/setlister/ingest/pipeline.py
- 커밋: feat(ingest): delete source audio after a failed job
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT

### ING-13 영상 메타데이터 (결과 화면 헤더·작업 목록용)

### ING-13.1 Source가 제목·플랫폼·길이를 저장한다 (nullable)
- 테스트: unit — tests/test_ingestion_models.py::test_source_record_persists_title_platform_and_duration
- 수정 파일: src/setlister/api/models.py
- 커밋: feat(api): store title, platform, and duration on Source
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT

### ING-13.2 yt-dlp 정보 조회가 용량 판정과 함께 제목·길이를 돌려준다
- 테스트: unit — tests/test_size_check.py::test_probe_youtube_returns_title_and_duration
- 수정 파일: src/setlister/ingest/size_check.py
- 커밋: feat(ingest): return YouTube title and duration from the size probe
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT

### ING-13.3 `POST /jobs/youtube`가 제목·길이와 `platform=youtube`를 Source에 저장한다
- 테스트: integration — tests/test_jobs_youtube.py::test_submit_youtube_job_stores_video_metadata
- 수정 파일: src/setlister/api/routers/jobs.py
- 커밋: feat(api): store YouTube metadata when a job is submitted
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT

### ING-13.4 `POST /jobs/video`가 파일명을 제목으로, `platform=upload`를 Source에 저장한다
- 테스트: integration — tests/test_jobs_video.py::test_submit_video_job_stores_filename_as_title
- 수정 파일: src/setlister/api/routers/jobs.py
- 커밋: feat(api): store upload filename as the job title
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT

### ING-13.5 업로드 작업이 ffprobe 길이를 Source에 저장한다
- 테스트: unit — tests/test_upload_pipeline.py::test_process_upload_job_stores_probed_duration
- 수정 파일: src/setlister/ingest/pipeline.py
- 커밋: feat(ingest): store probed duration for uploaded files
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT

### ING-13.6 `GET /timeline`이 `sourceTitle`·`durationSeconds`를 채운다
- 테스트: integration — tests/test_timeline.py::test_get_timeline_includes_source_title_and_duration
- 수정 파일: src/setlister/api/routers/timeline.py
- 커밋: feat(api): include source title and duration in the timeline
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT
