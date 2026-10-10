# 004 태스크

공통: 정리 코드가 들어가면 `finalize_source`를 거치는 **모든** 테스트가 `DATA_ROOT/<id>`를 지우려 한다. in-memory DB의
작업 id(1, 2, …)는 실제 `data/sources/<id>`와 겹치므로, `pipeline.DATA_ROOT`를 `tmp_path / "sources"`로 바꾸는
autouse fixture `isolated_data_root`를 T1에서 다음 파일에 넣는다 — `tests/test_upload_pipeline.py`,
`tests/test_youtube_pipeline.py`, `tests/test_resume.py`, `tests/test_startup_recovery.py`(재처리가 끝 상태까지 감).
기존 테스트에서는 그 디렉터리가 존재하지 않으므로, T1의 GREEN이 이미 "디렉터리 없음"을 견뎌야 한다 → T5는 확인 테스트.

## 수용 기준 → 태스크

| AC | 태스크 |
|---|---|
| AC-1 | T1 |
| AC-2 | T2 |
| AC-3 | T3 |
| AC-4 | T4 |
| AC-5 | T5 |
| AC-6 | T4 |

## 태스크

### T1 작업이 `done`/`partial`로 끝나면 작업 디렉터리를 지운다
- AC: AC-1
- 테스트: unit — tests/test_upload_pipeline.py::test_process_upload_job_removes_source_dir_when_finished
- 수정 파일: src/setlister/ingest/pipeline.py
- 커밋: feat(ingest): delete job audio after processing finishes
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T2 손상된 업로드로 실패해도 작업 디렉터리를 지우고 예외를 전파한다
- AC: AC-2
- 테스트: unit — tests/test_upload_pipeline.py::test_process_upload_job_removes_source_dir_after_failure
- 수정 파일: src/setlister/ingest/pipeline.py
- 커밋: feat(ingest): delete job audio after a failed upload job
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T3 YouTube 다운로드가 실패해도 작업 디렉터리를 지운다
- AC: AC-3
- 테스트: unit — tests/test_youtube_pipeline.py::test_process_youtube_job_removes_source_dir_after_failure
- 수정 파일: src/setlister/ingest/pipeline.py
- 커밋: feat(ingest): delete job audio after a failed YouTube job
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T4 시작 시 복구가 실패 처리한 작업의 디렉터리만 지운다
- AC: AC-4, AC-6 (같은 테스트에서 `downloading` 작업 디렉터리는 없고 `segmenting` 작업 디렉터리는 남음)
- 테스트: unit — tests/test_resume.py::test_recover_incomplete_sources_removes_dirs_of_failed_jobs
- 수정 파일: src/setlister/ingest/resume.py
- 커밋: feat(ingest): delete audio of jobs failed during recovery
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T5 작업 디렉터리가 없어도 끝 상태 처리가 오류 없이 끝난다
- AC: AC-5
- 유형: 확인 테스트 — T1 이후 통과 (공통 사항 참고)
- 테스트: unit — tests/test_upload_pipeline.py::test_finalize_source_tolerates_missing_source_dir
- 수정 파일: 없음
- 커밋: test(ingest): cover cleanup when the job directory is already gone
- [x] RED N/A (T1에서 구현)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT
