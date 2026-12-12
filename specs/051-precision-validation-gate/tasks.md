# 051 태스크

통계·적격성은합성case로unit검증한다. 합성fixture는실제정답Dataset으로게시하지않는다.
실제049사후자료는read-only 투영/I/O control로차단을검증한다. 모델/기존코드/원본은바꾸지않는다.
backend태스크마다ruff→format→mypy→pytest-q,최종고정7단계를거친다.

### T1 수락표본의 통계조건과 검증 적격성을 판정한다
- AC: AC-1, AC-2, AC-3
- 테스트: unit — tests/test_precision_validation.py::test_exact_binomial_tail_matches_direct_probabilities (parameter), ::test_precision_gate_requires_prospective_independent_evidence (parameter)
- 수정 파일: src/setlister/pipeline/precision_validation.py
- 커밋: `feat(validation): gate precision with uncertainty and provenance`
- [x] RED — precision_validation 모듈없음
- [x] GREEN — 합성48사례/직접조합확률·58/59·99/100·적격성/누수·미확정차단
- [x] VERIFY — ruff/format/mypy69,868 passed,3051Stmts/602Branch/100%
- [x] COMMIT

### T2 기존사후자료를 새성능으로 통과시키지 않는다
- AC: AC-4
- 테스트: 실제/합성 I/O — .agent-reports/051-control.py,실제1/1차단·source해시·미변경재사용/변조거절
- 수정 파일: scripts/validate_051.py
- 커밋: `feat(validation): preserve blocked retrospective precision checks`
- [x] RED — validate_051 모듈없음
- [x] GREEN — 실제1/1과raw수락0차단·원본/재사용불변·입력결합/출력변조거절
- [x] VERIFY — ruff/format/mypy69,868 passed,line+branch100%
- [x] COMMIT

### T3 판정의 경계와 후속 자료 준비를 보존한다
- AC: AC-5
- 테스트: 확인 테스트 — 실제gate.json/decision·원본199SHA/F백업/Gitbundle·수치/제외사유대조
- 수정 파일: specs/051-precision-validation-gate/REPORT.md, HANDOFF.md
- 유형: 확인 테스트 — T1/T2 산출물
- 커밋: `docs(validation): preserve precision gate readiness`
- [x] RED — N/A (T1/T2 산출물 확인)
- [x] GREEN — 실제1/1의7차단사유·합성경계·후속새보정패킷경계 문서화
- [x] VERIFY — F4파일SHA·보호199불변·원래MLflow/모델변경0
- [x] COMMIT

| AC | 태스크 |
|---|---|
| AC-1 | T1 |
| AC-2 | T1 |
| AC-3 | T1 |
| AC-4 | T2 |
| AC-5 | T3 |
