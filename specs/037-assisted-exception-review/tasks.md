# 037 태스크

src 순수 로직은 TDD·mypy·100% coverage, scripts I/O/ML/UI는 실제 실행으로 검증한다.
태스크 VERIFY:ruff→format→mypy→pytest -q. 최종 백엔드 고정7단계. 앱 프론트/DB/lock 변경 없음.
실제 원본/metadata/036 draft는 보존하고 합성 UI 검증은 별도 저장소/포트8766에서 한다.

| AC | 태스크 |
|---|---|
| AC-1 | T1 |
| AC-2 | T2 |
| AC-3 | T3,T5 |
| AC-4 | T4,T6 |
| AC-5 | T7 |
| AC-6 | T5,T7,T8 |

### T1 수락 위험 후보만 확인 목록으로 분류한다
- AC: AC-1
- 테스트: unit tests/test_assisted_review.py::test_triage_defers_weak_matches_and_explains_risky_acceptance, ::test_triage_rejects_invalid_candidates
- 수정 파일: src/setlister/pipeline/assisted_review.py
- 커밋: feat(pipeline): prioritize risky automatic song suggestions
- [ ] RED - [ ] GREEN - [ ] VERIFY - [ ] COMMIT

### T2 점수와 무관한 시간층별 표본을 고정한다
- AC: AC-2
- 테스트: unit tests/test_assisted_review.py::test_audit_windows_are_reproducible_and_stratified, ::test_audit_windows_reject_invalid_budgets
- 수정 파일: src/setlister/pipeline/assisted_review.py
- 커밋: feat(pipeline): select deterministic blind spot-check windows
- [ ] RED - [ ] GREEN - [ ] VERIFY - [ ] COMMIT

### T3 원클릭 검수 판정을 검증한다
- AC: AC-3
- 테스트: unit tests/test_assisted_review.py::test_review_actions_preserve_explicit_human_decisions, ::test_review_actions_reject_invalid_items_and_targets
- 수정 파일: src/setlister/pipeline/assisted_review.py
- 커밋: feat(pipeline): validate assisted review decisions
- [ ] RED - [ ] GREEN - [ ] VERIFY - [ ] COMMIT

### T4 실제 분석 입력과 청크별 모델 실행을 보존한다
- AC: AC-4
- 테스트: init audit/config/inputSHA, GPU환경 기존버전 유지, official checkpoint MD5/SHA, 실제 audio download→chunk segmentation→후보 recognition/resume/error 상태 확인
- 수정 파일: scripts/assist_037.py
- 커밋: feat(experiments): generate resumable automatic review drafts
- [ ] RED N/A (ML/I/O 실행) - [ ] GREEN - [ ] VERIFY - [ ] COMMIT

### T5 로컬 검수 action을 자동 저장한다
- AC: AC-3,AC-6
- 테스트: 합성 서버 GET/state·POST/review 정상/400/404/403·append/readback·audit 제안 미노출·legacy보존
- 수정 파일: scripts/assist_037_server.py
- 커밋: feat(experiments): persist assisted review actions locally
- [ ] RED N/A (I/O 실행) - [ ] GREEN - [ ] VERIFY - [ ] COMMIT

### T6 새 방송의 자동 분석을 실행한다
- AC: AC-4
- 테스트: 영상별/600초 청크별 실제실행·성공과실패원문·자료hash·후보분모·음원삭제/재개·MLflow 계보 확인
- 수정 파일: 실행기 범위의 수정은 scripts/assist_037.py만. 결과는 E:로 보존하고 원본 data는 수정하지 않음.
- 커밋: docs(experiments): record automatic assisted-review analysis
- [ ] RED N/A (실제 실행) - [ ] GREEN - [ ] VERIFY - [ ] COMMIT

### T7 예외 중심의 간편 검수 화면을 연결한다
- AC: AC-5,AC-6
- 테스트: 합성 브라우저 원클릭확인/교정/비가창/미확정·자동저장/재개/오류·light/dark/375px, 실제화면의분모/계보/진행상태
- 수정 파일: scripts/assist_037.html, scripts/assist_037_server.py
- 커밋: feat(experiments): simplify review to exceptions and one-click decisions
- [ ] RED N/A (UI 실행) - [ ] GREEN - [ ] VERIFY - [ ] COMMIT

### T8 변경된 검수 방식과 평가 한계를 문서화한다
- AC: AC-6
- 테스트: 원본/legacy보존·자동/사람/보류/실패분리·assisted role·독립test불가·표본규모·backup무결성
- 수정 파일: docs/experiments.md, specs/037-assisted-exception-review/REPORT.md, specs/README.md
  (workflow 바뀜을 README 다음차례에도 함께 정정)
- 커밋: docs(evaluation): document exception review and assisted-data provenance
- [ ] RED N/A (문서/실행) - [ ] GREEN - [ ] VERIFY - [ ] COMMIT
