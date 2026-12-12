# 054 태스크

순수 정책은 합성 unit, scripts의 봉인/벡터 I/O는 임시 synthetic root로 검사한다. 실제 오디오/GPU는 실험 단계다.
backend 태스크는 ruff→format→mypy→pytest-q(100%). 최종 고정7단계, 원본·MLflow부모·F 복원 확인.
기존 scientific 코드와 준비 Dataset/라벨/카탈로그는 변경하지 않는다. 실제 source에는 읽기만 한다.

### T1 점수 방향별 보정 후보를 정직하게 집계한다
- AC: AC-1
- 테스트: unit — tests/test_calibration_policy.py::test_frontier_preserves_errors_and_ties, ::test_frontier_handles_missing_evidence_and_validation
- 수정 파일: src/setlister/pipeline/calibration_policy.py
- 커밋: `feat(recognition): compare calibration threshold frontiers`
- [x] RED — calibration_policy 모듈 없음
- [x] GREEN — 두 방향/동점·오답·음성종류/미확정·빈분모·검증20 passed
- [x] VERIFY — ruff/format/mypy71,920 passed,3151Stmts/622Branch/100%
- [x] COMMIT

### T2 봉인과 고정 참조를 새 보정 입력으로 동결한다
- AC: AC-2
- 테스트: 합성/실자료 I/O — .agent-reports/054-prepare-control.py, 실제 seal/12기록/모델·참조SHA/재사용·변조
- 수정 파일: scripts/prepare_054.py
- 커밋: `feat(experiment): freeze sealed calibration inputs`
- [x] RED — prepare_054 모듈 없음
- [x] GREEN — 합성6검사/실제12봉인·모델/참조405·810불변/재사용·변조거절
- [x] VERIFY — ruff/format/mypy71,920 passed/100%, 실제입력잠금·source봉인불변
- [x] COMMIT

### T3 추론 전에 정확한 제공자 정체 연결을 별도로 동결한다
- AC: AC-2a
- 테스트: unit — tests/test_calibration_identity.py::test_exact_provider_mapping_preserves_declarations, ::test_provider_mapping_rejects_foreign_ids; 합성/실자료 I/O — .agent-reports/054-identity-control.py
- 수정 파일: src/setlister/pipeline/calibration_identity.py, scripts/identity_054.py
- 선행추가 근거: T2 입력확인 중 모델점수 전 provider 제목·가수·trackId 완전일치를 발견, 원본 변경없이 별도 근거 보존
- 커밋: `feat(experiment): freeze exact provider identity before inference`
- [x] RED — calibration_identity 모듈 없음
- [x] GREEN — exact/원본유지/동명모호·타가수·버전/외부ID11 passed; 합성4·실제추론전1연결/재사용
- [x] VERIFY — ruff/format/mypy72,931 passed,3171Stmts/628Branch/100%; 원래봉인불변·query아직0
- [x] COMMIT

### T4 새 보정창만 재개 가능한 GPU 추론으로 추출한다
- AC: AC-3
- 테스트: 합성 run-lock/입력변조와 실제 GTX1080 첫창·기존공식adapter/기간·cleanup·재개/실패 기록; 전체12창 완료·불변 검사는 T5의 평가 전제에서 확인
- 실행 분리 근거: bounded wrapper의 첫 실제추출을검증한뒤 동일코드로남은데이터를추출하는동안 T5를합성자료로검증하고, 실제평가는12개완료시만허용한다.
- 수정 파일: scripts/run_054.py
- 유형: 확인 테스트 — 기존045 추출 재사용 및 새 보정 입력 gate 연동
- 커밋: `feat(experiment): extract only locked calibration windows`
- [x] RED — N/A (기존045 추출 재사용 + 새run-lock 확인)
- [x] GREEN — 합성bounds/fixture실추론거절/잠금변조·재사용; GTX1080 첫20초 1/12·실패0·norm유한·임시오디오삭제
- [x] VERIFY — ruff/format/mypy72,931 passed/100%; 모델/810참조불변·참조추론0; 나머지12완료전제는T5
- [x] COMMIT

### T5 새 보정 결과와 후보의 한계를 동결한다
- AC: AC-3, AC-4
- 테스트: 합성/실자료 I/O — .agent-reports/054-evaluate-control.py / 실제12 전체순위·frontier·영상별·051차단/재사용·변조
- 수정 파일: scripts/evaluate_054.py
- 커밋: `feat(experiment): preserve calibration comparison and blocked precision gate`
- [x] RED — evaluate_054 모듈 없음
- [x] GREEN — 합성결과/불완전추출·변조거절/재사용·051차단; 실제12완료·strict7/metadata8·두방향top1 6/8·단일threshold채움4/8
- [x] VERIFY — ruff/format/mypy72,931 passed/100%; 실제추출실패0/12 decoded19.993초·decodedSHA12종류·임시오디오0; 재사용24part파일불변/추가model-load0·scoring재실행false
- [x] COMMIT

### T6 새 보정 결과를 기존 준비 기록과 분리해 연결한다
- AC: AC-5
- 테스트: 실제native I/O — .agent-reports/054-publication-check.py (Dataset12/빈정답부모불변/Trace/Issue/재게시0)
- 수정 파일: scripts/log_054.py
- 유형: 확인 테스트 — 기존MLflow native API와 새 보정 결과 연동
- 커밋: `feat(tracking): record sealed calibration comparison`
- [x] RED — N/A (native API 실제 연동 확인)
- [x] GREEN — 새Dataset12/Trace12+readiness1/Issue, 원본외부선언2·추론전연결1, 부모5run/4Dataset/2Issue·준비빈정답12불변/재게시0추가
- [x] VERIFY — ruff/format/mypy72,931 passed/100%; artifact84SHA·부모snapshot보충·보호199/source63/parts24불변; F230SHA/SQLiteok28전체run
- [x] COMMIT

### T7 결과와 다음 검증 경계를 보존한다
- AC: AC-5
- 테스트: 문서/실자료 — source/모델·참조·부모불변, E/F SHA/온라인SQLite/Gitbundle/검증수치 대조
- 수정 파일: specs/054-sealed-calibration-comparison/REPORT.md, HANDOFF.md, NEXT_VALIDATION.md
- 파일수 예외: 결과/재개경계/후속독립설계의 세 문서이며 실행코드 추가 없음
- 유형: 확인 테스트
- 커밋: `docs(experiment): preserve calibration evidence and validation boundary`
- [x] RED — N/A (문서·실자료 대조)
- [x] GREEN — strict7/metadata8·채움4/8·보정4/4한계/다음source안정성진단·원본보존/추가사람작업없음 명시
- [x] VERIFY — 결과/lock/MLflow/부모불변/F230SHA·SQLiteok28run 대조; 최종source/bundle은검증완료후추가보존
- [x] COMMIT

| AC | 태스크 |
|---|---|
| AC-1 | T1 |
| AC-2 | T2 |
| AC-2a | T3 |
| AC-3 | T4,T5 |
| AC-4 | T5 |
| AC-5 | T6,T7 |
