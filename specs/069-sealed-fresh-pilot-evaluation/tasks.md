# 069 태스크

실험scripts는 격리I/O/GPU/native검증이며 pytest source coverage와 구분한다.
각task ruff→format check→mypy→pytest -q100%. 마지막고정7단계/e2e사전검사. 제품UI변경없음.

### T1 실제 봉인과 고정 조건을 스냅샷한다
AC: AC-1
테스트: `.agent-reports/069-prepare-control.py` (격리I/O·실제봉인)
수정 파일: scripts/prepare_069.py
커밋: `feat(validation): freeze the sealed fresh pilot inputs`
- [x] RED — missing prepare_069 module
- [x] GREEN — verified8 prescoreseal/strict2-outside4-talk2/identityplan/reuse/tamper rejection
- [x] VERIFY — ruff/format/mypy/986passed100%
- [x] COMMIT

### T2 고정8query를 재개 가능하게 추론한다
AC: AC-2
테스트: `.agent-reports/069-inference-control.py` (격리I/O), 실제GPU bounded실행
수정 파일: scripts/embed_069.py
커밋: `feat(experiment): infer the sealed fresh pilot on GTX 1080`
- [x] RED — missing embed_069 module
- [x] GREEN — 8success0fail/replay/fullrank/tamper/terminalfail/no duplicate model load/audio0
- [x] VERIFY — ruff/format/mypy/986passed100%
- [x] COMMIT

### T3 원문과 파생 ID 해석의 고정 성능을 평가한다
AC: AC-3
테스트: `.agent-reports/069-evaluation-control.py` (격리I/O·실제8query재현)
수정 파일: scripts/evaluate_069.py
커밋: `feat(validation): evaluate the locked fresh pilot evidence`
- [x] RED — missing evaluate_069 module
- [x] GREEN — 8query raw gold and ranking replay/failure-inclusive denominator/falseaccept/null/tamper controls
- [x] VERIFY — ruff/format/mypy/986passed100%
- [x] COMMIT

### T4 봉인 gold와 추론 계보를 추적 시스템에 보존한다
AC: AC-4
테스트: `.agent-reports/069-publication-check.py`,backup/close (native E2E)
수정 파일: scripts/log_069.py, REPORT.md/HANDOFF.md (결과문서 예외)
커밋: `feat(tracking): preserve the sealed pilot gold and evaluation`
- [x] RED — missing log_069 module in GPU env
- [x] GREEN — gold8/pending expectations0/Trace8+summary/parents20-10-16/source2916/protected199/republication0/F208SHA
- [x] VERIFY — ruff/format/mypy/986passed100%
- [x] COMMIT

### T5 연구 브랜치의 완료 범위와 적용 판단을 기록한다
AC: AC-5
테스트: `.agent-reports/069-closeout-control.py` (실측/원래보고와 문서 교차검증)
수정 파일: BRANCH-CLOSEOUT.md, DESIGN.md, docs/contracts/domains/recognition.md, specs/README.md
파일수 예외: 결과·설계·도메인계약·다음차례의 현재결론 일관성을 같은 문서 태스크에서 맞춘다.
커밋: `docs(research): close the audited embedding evaluation branch`
- [x] RED — missing BRANCH-CLOSEOUT.md
- [x] GREEN — cross-check actual2-2-2/6 and historical denominators/scope/canonical docs/ML hold
- [x] VERIFY — ruff/format/mypy/986passed100%
- [x] COMMIT

| AC | 태스크 |
|---|---|
| AC-1 | T1 |
| AC-2 | T2 |
| AC-3 | T3 |
| AC-4 | T4 |
| AC-5 | T5 |
