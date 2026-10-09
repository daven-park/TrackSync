# 003 태스크

## 수용 기준 → 태스크

| AC | 태스크 |
|---|---|
| AC-1 | T1 |
| AC-2 | T2 |
| AC-3 | T3 |
| AC-4 | T4 |

## 태스크

### T1 재처리는 `done`이 아닌 청크에만 처리기를 호출한다
- AC: AC-1
- 테스트: unit — tests/test_resume.py::test_reprocess_sources_processes_only_unfinished_chunks
- 수정 파일: src/setlister/ingest/resume.py
- 커밋: feat(ingest): reprocess unfinished chunks after a restart
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT

### T2 재처리가 끝나면 작업의 끝 상태를 정한다
- AC: AC-2
- 테스트: unit — tests/test_resume.py::test_reprocess_sources_finalizes_source_status
- 수정 파일: src/setlister/ingest/resume.py
- 커밋: feat(ingest): finalize jobs after restart reprocessing
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT

### T3 청크가 생기기 전에 멈춘 작업은 시작 시 `failed`로 끝낸다
- AC: AC-3
- 테스트: unit — tests/test_resume.py::test_recover_incomplete_sources_fails_jobs_stuck_before_chunking
- 수정 파일: src/setlister/ingest/resume.py
- 커밋: feat(ingest): fail jobs that stopped before chunking
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT

### T4 앱 시작은 재처리를 기다리지 않는다
- AC: AC-4
- 테스트: integration — tests/test_startup_recovery.py::test_startup_does_not_wait_for_reprocessing
- 수정 파일: src/setlister/ingest/resume.py, src/setlister/api/main.py
- 커밋: feat(ingest): run startup reprocessing in a background thread
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT
