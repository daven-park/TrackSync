# 034 태스크

기능은 실험용 백엔드 모듈·스크립트와 문서다. 앱/프론트/DB 스키마·pyproject·uv.lock은 변경하지 않는다.
단위 테스트는 tmp_path와 손으로 만든 metadata/outcome만 사용한다. 실제 MLflow는 T4의 별도 실행 확인에서만 사용한다.
새 순수 모듈은 mypy·라인/브랜치100% 대상이며 MLflow import는 scripts 안에만 둔다.
각 코드 태스크 VERIFY: ruff check → format check → mypy → pytest -q(100%). 최종은 변경한 백엔드의 고정7단계(e2e 포함)를 실행한다.
034는 프론트 변경이 없어 프론트 파이프라인은 재실행하지 않고033의 직전 검증과 구분해서 보고한다.
커밋은 로컬만 하며 사용자 별도 지시 없이034를 push하지 않는다. 기존033의 push 허용은 완료된 인계 목표에 한정한다.

## 수용 기준 → 태스크

| AC | 태스크 |
|---|---|
| AC-1, AC-2 | T1, T7(AC-2) |
| AC-3 | T2 |
| AC-4 | T3 |
| AC-5, AC-7 | T4 |
| AC-6 | T5 |
| AC-7, AC-8 | T6 |

## 기존 테스트 변경

없음. `tests/test_experiment_tracking.py`에 unit 테스트를 추가한다.

### T1 입력 metadata를 SHA-256 경로에 보존한다
- AC: AC-1, AC-2
- 테스트: unit — `tests/test_experiment_tracking.py::test_snapshot_input_preserves_bytes_and_versions`, `::test_snapshot_input_rejects_forbidden_or_corrupt_inputs`(parametrize)
- 수정 파일: `src/setlister/pipeline/experiment_tracking.py` (`InputSnapshot`, `snapshot_input`)
- 커밋: feat(pipeline): preserve experiment input snapshots by content hash
- [x] RED - [x] GREEN - [x] VERIFY - [x] COMMIT

### T2 평가 split과 라벨 검수 상태를 검사한다
- AC: AC-3
- 테스트: unit — `tests/test_experiment_tracking.py::test_protocol_digest_is_stable_for_valid_splits`, `::test_protocol_rejects_leakage_and_unreviewed_tests`(parametrize)
- 수정 파일: `src/setlister/pipeline/experiment_tracking.py` (protocol DTO·enum·validate)
- 커밋: feat(pipeline): guard evaluation splits and reviewed test labels
- [x] RED - [x] GREEN - [x] VERIFY - [x] COMMIT

### T3 실제 쿼리의 수락·오답·거절을 분모별로 집계한다
- AC: AC-4
- 테스트: unit — `tests/test_experiment_tracking.py::test_service_metrics_count_all_accepted_queries`, `::test_service_metrics_keep_empty_denominators_null`(parametrize)
- 수정 파일: `src/setlister/pipeline/experiment_tracking.py` (`QueryOutcome`, `ServiceMetrics`, `service_metrics`)
- 커밋: feat(pipeline): report accepted-query precision and song recall
- [x] RED - [x] GREEN - [x] VERIFY - [x] COMMIT

### T4 기존033 결과를 누락근거와 함께 MLflow에 기록한다
- AC: AC-5, AC-7
- 테스트: 스크립트 실행 확인 — MLflow3.18.0 고정 설치 뒤 `scripts/track_034.py --import-033 --storage E:/TrackSync/experiments` 실행,
  client로run·params·metrics·tags 조회 및 입력artifact 다운로드 SHA 대조. base/GPU 기존 패키지 버전 불변·pip check·sm_61 확인.
- 수정 파일: `scripts/track_034.py` (mypy·coverage 밖, ruff 적용)
- 커밋: feat(experiments): archive the 033 comparison in MLflow
- [x] RED N/A (실험용 스크립트·실행 태스크) - [x] GREEN - [x] VERIFY - [x] COMMIT

### T5 감사에서 확인한 기존 기록을 정정한다
- AC: AC-6
- 테스트: 문서 —119곡 실제 Git diff와 일치, 개발셋 우선후보·공식거리차이·조건부fill을 확인하고 기존results 수치는 불변 확인
- 수정 파일: `DESIGN.md`, `specs/033-embedding-bakeoff/spec.md`, `docs/contracts/domains/recognition.md`
  (같은 감사 결론을 세 기준문서에 일치시켜야 하므로 문서3파일)
- 커밋: docs(evaluation): qualify the 033 findings after independent audit
- [x] RED N/A (문서 태스크) - [x] GREEN - [x] VERIFY - [x] COMMIT

### T6 실험 복구와 독립 서비스 평가 절차를 문서화한다
- AC: AC-7, AC-8
- 테스트: 문서/실행 —실제MLflow run id와E:경로·버전·재현/백업 명령·비밀/음원 미수집·프로토콜 split·검수·PANNs/공식CLEWS 조건 확인
- 수정 파일: `docs/experiments.md`, `README.md` (모듈·문서 색인), `docs/experiments/candidates/` (3개 공용 메타데이터 사본·취득 manifest).
  후보를 점수 조회 전에 고른 근거·출처를 보존해야 하므로 작은 metadata 사본도 같은 문서 태스크에 포함한다. 음원·모델 결과는 생성하지 않는다.
- 커밋: docs(experiments): document reproducible runs and service validation
- [x] RED N/A (문서 태스크) - [x] GREEN - [x] VERIFY - [x] COMMIT

### T7 fix: 환경 파일 이름을 대소문자와 무관하게 거절한다
- AC: AC-2
- 테스트: unit — `tests/test_experiment_tracking.py::test_snapshot_input_rejects_forbidden_or_corrupt_inputs[env_upper]`
  (Windows 파일명 대소문자 비구분과 명시적 .env 미수집 계약 대조에서 발견)
- 수정 파일: `src/setlister/pipeline/experiment_tracking.py`
- 커밋: fix(pipeline): reject environment metadata names regardless of case
- [x] RED - [x] GREEN - [x] VERIFY - [x] COMMIT
