# 035 태스크

순수 평가만 src에 두고 MLflow는 scripts에서만 import한다. 기존 테스트·정답·카탈로그·결과는 바꾸지 않는다.
태스크 VERIFY는 ruff→format→mypy→pytest -q(100%); 최종은 백엔드 고정7단계다. 앱 프론트 변경 없음.
MLflow 실행은 GPU 환경,52개 development 쿼리만 사용한다. draft62개는 등록만 하고 평가하지 않는다.
MLflow 실행 태스크는 실제 로컬 서버/캐시 I/O 확인이므로 RED는 N/A, 새로운 순수 함수는 TDD다.

| AC | 태스크 |
|---|---|
| AC-1, AC-2 | T1 |
| AC-3 | T2 |
| AC-4 | T3 |
| AC-5 | T4, T5 |
| AC-6 | T7 |
| AC-7 | T6 |

### T1 검색 결과를 라벨 유무와 분모에 맞게 평가한다
- AC: AC-1, AC-2
- 테스트: unit `tests/test_recognition_observability.py::test_expected_query_requires_explicit_label`, `::test_assess_retrieval_distinguishes_rank_and_acceptance` (parametrize)
- 수정 파일: `src/setlister/pipeline/recognition_observability.py`
- 커밋: feat(pipeline): assess retrieval decisions with explicit expectations
- [x] RED - [x] GREEN - [x] VERIFY - [x] COMMIT

### T2 개발셋과 미검수 후보를 native Dataset으로 등록한다
- AC: AC-3
- 테스트: 실행 — datasets stage 후 native API readback에서52/62개와 기대값 분리·digest를 대조
- 수정 파일: `scripts/observe_035.py`
- 커밋: feat(experiments): register development and draft MLflow datasets
- [x] RED N/A (실행 태스크) - [x] GREEN - [x] VERIFY - [x] COMMIT

### T3 실제 캐시 검색의 Trace를 남긴다
- AC: AC-4
- 테스트: 실행 — smoke ID 즉시 저장, 별도 timeout60초 verify-smoke에서 experiment/시각/실제 span과 입출력 확인
- 수정 파일: `scripts/observe_035.py`
- 커밋: feat(experiments): trace live cached-vector retrieval
- [x] RED N/A (실행 태스크) - [x] GREEN - [x] VERIFY - [x] COMMIT

### T4 고정 개발셋 검색을 코드 scorer로 평가한다
- AC: AC-5
- 테스트: 실행 — 모델별52query, 총208 평가 Trace 및 assessment 영속 조회·과거순위 및 service_metrics 대조
- 수정 파일: `scripts/observe_035.py`
- 커밋: feat(experiments): evaluate cached retrieval with offline scorers
- [x] RED N/A (실행 태스크) - [x] GREEN - [x] VERIFY - [x] COMMIT

### T5 코드 평가 규칙을 수동용 Judge로 등록한다
- AC: AC-5
- 테스트: 실행 — loopback 서버 custom scorer opt-in, registry readback의 이름·버전·함수 코드와 UI 표시 대조, monitor 미실행
- 수정 파일: `scripts/observe_035.py`
- 커밋: feat(experiments): register the deterministic retrieval judge
- [x] RED N/A (실행 태스크) - [x] GREEN - [x] VERIFY - [x] COMMIT

### T6 실제 오답 수락을 pending Issue로 연결한다
- AC: AC-7
- 테스트: 실행 — CLEWS 평가의 false_accepted Trace만 선택, Issue/IssueReference readback과 실제 예측·정답 대조
- 수정 파일: `scripts/observe_035.py`
- 커밋: feat(experiments): link observed false acceptance to an MLflow issue
- [x] RED N/A (실행 태스크) - [x] GREEN - [x] VERIFY - [x] COMMIT

### T7 UI에서 연결 기록과 백업을 확인한다
- AC: AC-6
- 테스트: 실행/문서 — Orca 브라우저 Dataset/Traces/Evaluation runs/Dashboard 표시 확인, SQLite backup integrity·artifact SHA 대조
- 수정 파일: `docs/experiments.md`, `specs/035-mlflow-observability/REPORT.md`
- 커밋: docs(experiments): document connected MLflow evaluation and recovery
- [ ] RED N/A (문서/실행 태스크) - [ ] GREEN - [ ] VERIFY - [ ] COMMIT
