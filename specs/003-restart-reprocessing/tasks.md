# 003 태스크

공통: 재처리를 거치는 테스트는 `pipeline.CHUNK_EXECUTOR_FACTORY`를 `ThreadPoolExecutor`로 monkeypatch한다 (002와 같은
이유 — 단위 테스트에서 실제 프로세스 금지). `tests/test_resume.py`에 autouse fixture로 둔다 (T1).
AC-4는 같은 설정에 "제출된 작업이 이벤트를 기다리는" 실행기 팩토리를 넣어 재처리가 끝나지 않는 상황을 만든다 —
우리 함수를 mock하지 않고 설정 경계만 바꾼다.

기존 테스트 변경:
- T4: `recover_on_startup`이 스레드를 돌려주게 되므로 `test_resume.py::test_recover_on_startup_wires_its_own_session`은
  반환된 스레드를 `join()`한 뒤 확인한다.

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
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T2 재처리가 끝나면 작업의 끝 상태를 정한다
- AC: AC-2
- 테스트: unit — tests/test_resume.py::test_reprocess_sources_finalizes_source_status
- 수정 파일: src/setlister/ingest/resume.py
- 커밋: feat(ingest): finalize jobs after restart reprocessing
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T3 청크가 생기기 전에 멈춘 작업은 시작 시 `failed`로 끝낸다
- AC: AC-3
- 테스트: unit — tests/test_resume.py::test_recover_incomplete_sources_fails_jobs_stuck_before_chunking
- 수정 파일: src/setlister/ingest/resume.py
- 커밋: feat(ingest): fail jobs that stopped before chunking
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T4 앱 시작은 재처리를 기다리지 않는다
- AC: AC-4
- 테스트: integration — tests/test_startup_recovery.py::test_startup_does_not_wait_for_reprocessing
- 수정 파일: src/setlister/ingest/resume.py, src/setlister/api/main.py
- 커밋: feat(ingest): run startup reprocessing in a background thread
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT
