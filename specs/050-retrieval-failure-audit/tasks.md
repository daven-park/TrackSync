# 050 태스크

순수기하 unit은 합성벡터만사용한다. 실제자료/변조/재사용은별도root의I/O control로검증한다.
frozen047/049/shared scoring코드는수정하지않는다. 각backend태스크는ruff→format→mypy→pytest-q 게이트를거친다.
최종은고정7단계, UI/새모델추론은대상아니다.

### T1 저장벡터의 검색순위와 거리항을 설명한다
- AC: AC-1, AC-2
- 테스트: unit — tests/test_retrieval_diagnostics.py::test_geometry_reconstructs_scores_without_mutating_vectors, ::test_geometry_rejects_invalid_inputs (parameter)
- 수정 파일: src/setlister/pipeline/retrieval_diagnostics.py
- 커밋: `feat(audit): explain stored retrieval geometry`
- [x] RED — 새기하진단모듈없음
- [x] GREEN — 13 unit사례 통과,거리항/직접거리·순위·오류입력·입력불변
- [x] VERIFY — ruff/format/mypy68,820 passed,2935Stmts/580Branch/100%
- [x] COMMIT

### T2 기존5창의 검색실패 진단을 별도로 저장한다
- AC: AC-3, AC-4, AC-5
- 테스트: 실제/합성 I/O — .agent-reports/050-control.py::test_frozen_inputs_and_reuse_reject_changes, 실제전체순위/오차/targetpart검증
- 수정 파일: scripts/diagnose_050.py
- 커밋: `feat(audit): preserve frozen retrieval failure evidence`
- [x] RED — diagnose_050 모듈없음
- [x] GREEN — 실제5창405곡순위동일·targetpart동일·입력/출력변조거절·재사용무변경
- [x] VERIFY — ruff/format/mypy68,820 passed,line+branch100%,raw오차0/cosine8.94e-8
- [x] COMMIT

### T3 운영평가의 조건과 미확인 원인을 구분한다
- AC: AC-4
- 테스트: 확인 테스트 — T2 실제산출물/상위오답·각참조창/증거표·서비스준비조건누락대조
- 수정 파일: specs/050-retrieval-failure-audit/REPORT.md, SERVICE_EVALUATION.md
- 커밋: `docs(audit): define evidence and service evaluation requirements`
- [x] RED — N/A (T2 산출물 확인)
- [x] GREEN — 오류배제/미확인원인/距離항/preview18.14%·운영평가설계 문서화
- [x] VERIFY — 실제diagnostic대조,사용자95%목표원문기록,통계방법NIST근거대조
- [x] COMMIT — b77c6f2 (체크상태는 후속상태기록과 함께 보존)

### T4 개발진단과 원본보존 계보를 연결한다
- AC: AC-5
- 테스트: 실제로컬MLflow/F I/O — .agent-reports/050-publication-check.py/backup-result.json,원본·부모run/Dataset불변·재사용새run0
- 수정 파일: scripts/log_050.py
- 유형: 확인 테스트 — 기존049 native API와 새050 diagnostic계약을 연동
- 커밋: `feat(tracking): publish development retrieval audit`
- [x] RED — N/A (native API 확인 테스트)
- [x] GREEN — 별도run/Trace5+summary·원래3run/3Dataset/2Issue불변·재실행새run0
- [x] VERIFY — ruff/format/mypy68,820 passed/100%,F25SHA/SQLiteok·26runs·보호199불변
- [x] COMMIT

| AC | 태스크 |
|---|---|
| AC-1 | T1 |
| AC-2 | T1 |
| AC-3 | T2 |
| AC-4 | T2,T3 |
| AC-5 | T2,T4 |
