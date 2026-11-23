# 045 태스크

src는unit TDD·strict mypy·line/branch100%. 실험I/O는합성·실제GPU/실자료로검증하며RED N/A.
backend VERIFY ruff→format→mypy→pytest-q, 최종고정7단계. UI/앱DB변경없음.

|AC|태스크|
|---|---|
|AC-1|T1,T4|
|AC-2|T2,T5|
|AC-3|T3|
|AC-4|T4|
|AC-5|T5,T6|
|AC-6|T6|
|AC-7|T7|

### T1 선언된 곡명을 동결 카탈로그에 대조한다
- AC: AC-1
- 테스트: unit tests/test_blind_pilot.py::test_resolve_identity,::test_declared_known_id_must_exist
- 수정 파일: src/setlister/pipeline/blind_pilot.py
- 커밋: feat(evaluation): resolve declared identities without rewriting reviews
- [x] RED - [x] GREEN - [x] VERIFY - [x] COMMIT

### T2 정규화 전 벡터의 공식 거리를 계산한다
- AC: AC-2
- 테스트: unit tests/test_raw_distance.py::test_raw_geometry,::test_invalid_raw_inputs
- 수정 파일: src/setlister/pipeline/raw_distance.py
- 커밋: feat(evaluation): rank songs by raw squared distance
- [x] RED - [x] GREEN - [x] VERIFY - [x] COMMIT

### T3 보정용 자료에서만 pilot 거절 규칙을 고정한다
- AC: AC-3
- 테스트: unit tests/test_blind_pilot.py::test_calibration_rule,::test_invalid_calibration_values
- 수정 파일: src/setlister/pipeline/blind_pilot.py
- 커밋: feat(evaluation): fit a conservative calibration-only pilot rule
- [x] RED - [x] GREEN - [x] VERIFY - [x] COMMIT

### T4 봉인된 입력과 reference 계획을 동결한다
- AC: AC-1,AC-4
- 테스트: 실제calibration파생매핑·405ID lookup/응답SHA·test미파싱·재실행동일/변조거절·봉인F백업
- 수정 파일: scripts/prepare_045.py
- 커밋: feat(experiments): freeze sealed pilot inputs and reference plan
- [x] RED N/A I/O - [x] GREEN - [x] VERIFY - [x] COMMIT

### T5 새 raw reference와 query를 추출한다
- AC: AC-2,AC-5
- 테스트: 실제GTX1080·raw/norm·공식torch거리수식대조·405ID완전성·calibration6창·각SHA/오디오삭제·test잠금거절·재개
- 실제test6창추출은T6의calibration lock뒤확인한다.
- 수정 파일: scripts/raw_045_adapter.py, scripts/embed_045.py
- 커밋: feat(experiments): preserve raw Sony embeddings and audio provenance
- [x] RED N/A GPU I/O - [x] GREEN - [x] VERIFY - [x] COMMIT

### T6 잠긴 조건으로 test를 한 번 평가한다
- AC: AC-5,AC-6
- 테스트: 합성lock변경/미완전입력거절·실제calibration lock→test평가·전체순위·정답분모·재실행동일결과재사용
- 수정 파일: scripts/evaluate_045.py
- 커밋: feat(experiments): evaluate a locked blind distance pilot
- [ ] RED N/A I/O - [ ] GREEN - [ ] VERIFY - [ ] COMMIT

### T7 사람 선언과 파일럿 결과를 보존한다
- AC: AC-7
- 테스트: 새MLflow run/Dataset·recorded_output·원본/준비Dataset불변·백업/해석한계/필요최소추가작업
- 수정 파일: scripts/log_045.py, specs/045-raw-blind-pilot/REPORT.md
- 부수 문서: README.md 구성, docs/experiments.md, specs/README.md, HANDOFF.md
- 커밋: feat(experiments): preserve sealed pilot evidence and limitations
- [ ] RED N/A I/O·문서 - [ ] GREEN - [ ] VERIFY - [ ] COMMIT
