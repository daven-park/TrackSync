# 043 태스크

src는 unit TDD/100% line·branch, I/O는 동결 실자료·재실행·변조 거절로 확인한다.
태스크 VERIFY는 ruff→format→mypy→pytest-q. 최종은 고정7단계. 기존 테스트 변경 없음.

|AC|태스크|
|---|---|
|AC-1|T1|
|AC-2|T2|
|AC-3|T3|
|AC-4|T4|

### T1 동일 창의 수락 근거를 판정한다
- AC: AC-1
- 테스트: unit tests/test_window_acceptance.py::test_local_acceptance,::test_invalid_vote_or_policy
- 수정 파일: src/setlister/pipeline/window_acceptance.py
- 커밋: feat(pipeline): gate same-window retrieval evidence
- [x] RED - [x] GREEN - [x] VERIFY - [x] COMMIT

### T2 연속 지지 창만 구간으로 묶는다
- AC: AC-2
- 테스트: unit tests/test_window_acceptance.py::test_supported_spans,::test_unsorted_windows_are_rejected
- 수정 파일: src/setlister/pipeline/window_acceptance.py
- 커밋: feat(pipeline): bound suggestions to consecutive supported windows
- [x] RED - [x] GREEN - [x] VERIFY - [x] COMMIT

T1 커밋의 일괄 문자열 치환이 T2 체크에도 적용되어 즉시 바로잡았다. T2 실제 RED/GREEN/검증은 별도 실행한다.

### T3 동결 캐시에서 창별 보정 가설을 비교한다
- AC: AC-3
- 테스트: 실자료 83×2 조건/6 preview/6 reference-excluded proxy·입력 SHA·재실행 동일 결과·변조 거절
- 수정 파일: scripts/replay_043.py
- 커밋: feat(experiments): replay local acceptance and withheld-song proxies
- [x] RED N/A I/O - [x] GREEN - [x] VERIFY - [x] COMMIT

### T4 개발 결과와 독립 검증 조건을 보존한다
- AC: AC-4
- 테스트: MLflow 신규 run/재게시 동일 run·83 recorded traces·원본보존·실측 보고 대조
- 수정 파일: scripts/log_043.py, specs/043-local-window-acceptance/REPORT.md
- 부수 문서: README.md 구성, docs/experiments.md, specs/README.md (색인)
- 커밋: feat(experiments): preserve local acceptance diagnostics
- [x] RED N/A I/O·문서 - [x] GREEN - [x] VERIFY - [x] COMMIT

