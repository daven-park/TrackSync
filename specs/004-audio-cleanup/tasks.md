# 004 태스크

테스트는 `DATA_ROOT`를 tmp_path로 monkeypatch한다.

## 수용 기준 → 태스크

| AC | 태스크 |
|---|---|
| AC-1 | T1 |
| AC-2 | T2 |
| AC-3 | T3 |
| AC-4 | T4 |
| AC-5 | T5 |

## 태스크

### T1 작업이 `done`/`partial`로 끝나면 작업 디렉터리를 지운다
- AC: AC-1
- 테스트: unit — tests/test_upload_pipeline.py::test_process_upload_job_removes_source_dir_when_finished
- 수정 파일: src/setlister/ingest/pipeline.py
- 커밋: feat(ingest): delete job audio after processing finishes
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT

### T2 손상된 업로드로 실패해도 작업 디렉터리를 지우고 예외를 전파한다
- AC: AC-2
- 테스트: unit — tests/test_upload_pipeline.py::test_process_upload_job_removes_source_dir_after_failure
- 수정 파일: src/setlister/ingest/pipeline.py
- 커밋: feat(ingest): delete job audio after a failed upload job
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT

### T3 YouTube 다운로드가 실패해도 작업 디렉터리를 지운다
- AC: AC-3
- 테스트: unit — tests/test_youtube_pipeline.py::test_process_youtube_job_removes_source_dir_after_failure
- 수정 파일: src/setlister/ingest/pipeline.py
- 커밋: feat(ingest): delete job audio after a failed YouTube job
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT

### T4 시작 시 복구가 실패 처리한 작업의 디렉터리를 지운다
- AC: AC-4
- 테스트: unit — tests/test_resume.py::test_recover_incomplete_sources_removes_dirs_of_failed_jobs
- 수정 파일: src/setlister/ingest/resume.py
- 커밋: feat(ingest): delete audio of jobs failed during recovery
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT

### T5 작업 디렉터리가 없어도 끝 상태 처리가 오류 없이 끝난다
- AC: AC-5
- 테스트: unit — tests/test_upload_pipeline.py::test_finalize_source_tolerates_missing_source_dir
- 수정 파일: src/setlister/ingest/pipeline.py
- 커밋: fix(ingest): ignore an already-missing job directory on cleanup
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT
