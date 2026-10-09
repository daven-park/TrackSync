# 002 태스크

공통: `tests/test_upload_pipeline.py`·`tests/test_youtube_pipeline.py`에 autouse fixture로
`pipeline.CHUNK_EXECUTOR_FACTORY`를 `ThreadPoolExecutor`로 monkeypatch한다 (contract.md — 단위 테스트는 실제
프로세스를 띄우지 않고, `Mock` 처리기는 프로세스 경계를 못 넘는다). T1에서 추가.

기존 테스트 변경:
- T1: `test_process_youtube_job_records_chunks_and_marks_segmenting`의 "청크가 `pending`" 단언을 `done`으로 바꾼다
  (이제 기록 직후 처리까지 하므로).
- T2: 작업이 이제 `done`까지 가므로 `segmenting`을 확인하던 기존 테스트 4개
  (`test_process_upload_job_records_chunks_and_marks_segmenting`, `test_run_upload_job_wires_its_own_session`,
  `test_process_youtube_job_records_chunks_and_marks_segmenting`, `test_run_youtube_job_wires_its_own_session`)와
  `test_process_youtube_job_retries_transient_download_failures`의 기대 상태를 `done`으로 바꾼다.
  `…_records_chunks_and_marks_segmenting` 두 개는 상태 단언을 빼고 이름을 `…_records_chunks_with_times`로 바꾼다
  (상태는 T2 테스트가 맡음).

## 수용 기준 → 태스크

| AC | 태스크 |
|---|---|
| AC-1 | T1 |
| AC-2 | T2 |
| AC-3 | T3 |
| AC-4 | T4 |
| AC-5 | T5 |
| AC-6 | T6 |

## 태스크

### T1 청크 기록 후 청크 처리를 실행해 모든 청크가 `done`이 된다
- AC: AC-1
- 테스트: unit — tests/test_upload_pipeline.py::test_process_upload_job_processes_recorded_chunks
- 수정 파일: src/setlister/ingest/pipeline.py
- 커밋: feat(ingest): run chunk processing after chunks are recorded
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T2 모든 청크가 `done`이면 Source를 `done`으로 마무리한다
- AC: AC-2
- 테스트: unit — tests/test_upload_pipeline.py::test_process_upload_job_marks_done_when_all_chunks_succeed
- 수정 파일: src/setlister/ingest/pipeline.py
- 커밋: feat(ingest): mark Source done when every chunk succeeds
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T3 일부 청크만 실패하면 Source를 `partial`로 마무리한다
- AC: AC-3
- 테스트: unit — tests/test_upload_pipeline.py::test_process_upload_job_marks_partial_when_some_chunks_fail
- 수정 파일: src/setlister/ingest/pipeline.py
- 커밋: feat(ingest): mark Source partial when some chunks fail
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T4 모든 청크가 실패하면 Source를 `failed`로 마무리한다
- AC: AC-4
- 테스트: unit — tests/test_upload_pipeline.py::test_process_upload_job_marks_failed_when_every_chunk_fails
- 수정 파일: src/setlister/ingest/pipeline.py
- 커밋: feat(ingest): mark Source failed when every chunk fails
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T5 YouTube 작업도 청크를 처리하고 `done`으로 마무리한다
- 유형: 확인 테스트 — T1·T2가 공통 꼬리를 고치므로 처음부터 통과할 수 있다 (spec-implement의 확인 테스트 규칙)
- AC: AC-5
- 테스트: unit — tests/test_youtube_pipeline.py::test_process_youtube_job_processes_chunks_and_finishes
- 수정 파일: src/setlister/ingest/pipeline.py
- 커밋: test(ingest): cover chunk processing on the YouTube path
- [x] RED N/A (T1·T2에서 구현)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T6 실제 ffmpeg 청크와 실제 프로세스 풀로 업로드 작업이 `done`까지 간다
- 유형: 확인 테스트 — T1~T4 이후 처음부터 통과할 수 있다
- AC: AC-6
- 테스트: e2e — tests/test_e2e_job_completion.py::test_upload_job_reaches_done_with_real_ffmpeg_and_process_pool
  (`DATA_ROOT`는 tmp_path로 monkeypatch, wav는 numpy+soundfile로 생성 — test_e2e_ffmpeg.py와 같은 방식)
- 수정 파일: tests/test_e2e_job_completion.py
- 커밋: test(e2e): run an upload job to done with real ffmpeg
- [x] RED N/A (T1~T4에서 구현)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT
