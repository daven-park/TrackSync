# 049 태스크

새 모델/도메인 계산을 만들지 않는 기존 HANDOFF 후속 실험이다. 기존 rank_metrics만 재사용하고
스크립트의 파일 I/O/변조/재실행은 합성 임시 디렉터리의 control 함수로 검증한다(047과 같은 실험 검증 방식).
src/앱/UI는 변경하지 않는다. 스크립트 태스크의 ruff→format→mypy→pytest-q 및 최종 고정7단계를 수행한다.

### T1 확인 정체의 사후 진단을 별도 파일로 기록한다
- AC: AC-1, AC-2, AC-3
- 테스트: 합성 I/O — .agent-reports/049-control.py::test_diagnostic_guards_and_reuses_frozen_inputs, ::test_diagnostic_counts_keep_original_and_confirmed_identities_separate; 실제보호199SHA
- 수정 파일: scripts/audit_049.py
- 커밋: `feat(audit): record confirmed post-test identity diagnostic`
- [x] RED — audit_049 모듈 없음
- [x] GREEN — control2함수/11거절·점수수치독립·재사용무변경, 실제5행진단/확인2개
- [x] VERIFY — ruff/format/mypy,807 passed,line+branch100%,원본199SHA불변
- [x] COMMIT

### T2 사후 진단을 별도 MLflow 기록으로 연결한다
- AC: AC-4
- 테스트: 실제로컬 MLflow I/O — .agent-reports/049-mlflow-check.py::test_post_test_publication_preserves_parent_datasets; 재실행run/Dataset중복없음
- 수정 파일: scripts/log_049.py
- 유형: 실제I/O 확인 테스트 — 기존047 publisher 패턴을 별도run/후속진단계약으로 적용. RED N/A, 실행전 native API signature 확인.
- 커밋: `feat(tracking): publish post-test identity audit separately`
- [x] RED — N/A (기존 native API 패턴의 실제 I/O 확인)
- [x] GREEN — 별도Dataset5/Trace5+readiness/Issue,부모run·Issue·Dataset불변,재실행새run0
- [x] VERIFY — ruff/format/mypy,807 passed,line+branch100%,첫게시시도는보존/중복표시
- [x] COMMIT

### T3 사후 해석의 한계와 백업을 보존한다
- AC: AC-5
- 테스트: 확인 테스트 — .agent-reports/049-backup.py/결과SHA/SQLite integrity_check/부모아티팩트불변
- 수정 파일: specs/049-confirmed-identity-diagnostic/REPORT.md, HANDOFF.md
- 유형: 확인 테스트 — T1/T2 실자료 산출물
- 커밋: `docs(audit): preserve confirmed identity findings`
- [x] RED — N/A (T1/T2 실자료 확인)
- [x] GREEN — 원문확인·진단·기존결과와한계 보고, F전체artifact/SQLite online backup
- [x] VERIFY — 2278파일SHA,SQLite integrity ok/25runs,보호199파일불변
- [x] COMMIT

| AC | 태스크 |
|---|---|
| AC-1 | T1 |
| AC-2 | T1 |
| AC-3 | T1 |
| AC-4 | T2 |
| AC-5 | T3 |
