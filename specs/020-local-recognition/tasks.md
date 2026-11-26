# 020 태스크

격리 SQLite와 임시 오디오, 주입한 인식기로 DB 저장을 검증한다. 기존 업로드·YouTube·복구 경로는 공통 종료 처리를 사용한다. 실제 GPU와 루프백 HTTP 실행을 별도로 검증한다.

### T1 고정 인식 결과를 작업 종료 트랜잭션에 저장한다
AC: AC-1
테스트: unit — tests/test_local_recognition_pipeline.py::test_finalize_records_only_accepted_recognition
수정 파일: src/setlister/ingest/pipeline.py, src/setlister/tracklist/service.py
커밋: `feat(ingest): fill local song candidates before audio cleanup`
- [x] RED — missing local recognizer entry point
- [x] GREEN — matching, abstention, failure handling, preserved tracks, cleanup
- [x] VERIFY — ruff, format, mypy, 989 passed, 100%
- [x] COMMIT

### T2 고정 인식을 별도 로컬 서버에서 활성화한다
AC: AC-2, AC-3
테스트: unit — tests/test_local_recognition_launcher.py::test_frozen_recognizer, test_experiment_directory; 실측 GPU·HTTP — 로컬 실행 스모크
수정 파일: scripts/local_recognition.py
커밋: `feat(recognition): launch isolated CLEWS autofill locally`
- [x] RED — missing the local launcher module
- [x] GREEN — 2 unit tests, repeated 069 score decisions, real loopback CUDA and PANNs smoke
- [x] VERIFY — ruff, format, mypy, 991 passed, 100%
- [x] COMMIT

| AC | 태스크 |
|---|---|
| AC-1 | T1 |
| AC-2 | T2 |
| AC-3 | T2 |

