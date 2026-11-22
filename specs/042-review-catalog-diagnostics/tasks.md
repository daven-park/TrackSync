# 042 태스크

src는unit TDD/mypy/line·branch100%,실험I/O는합성입력과실제재현으로검증한다.
모델학습/실제자료수정/임계값튜닝없음. backend VERIFY ruff/format/mypy/pytest-q,최종고정7단계.

|AC|태스크|
|---|---|
|AC-1|T1,T3|
|AC-2|T2,T3,T4|
|AC-3|T3,T4,T6|
|AC-4|T4,T5|
|AC-5|T6|

### T1 기존 카탈로그의 동일성 단서를 분류한다
- AC: AC-1
- 테스트: unit tests/test_review_diagnostics.py::test_catalog_evidence,::test_catalog_ambiguity
- 수정 파일: src/setlister/pipeline/review_diagnostics.py
- 커밋: feat(pipeline): audit reviewed catalog identities
- [x] RED - [x] GREEN - [x] VERIFY - [x] COMMIT

### T2 검수된 분모와 수락 가드를 구분한다
- AC: AC-2
- 테스트: unit tests/test_review_diagnostics.py::test_reviewed_summary,::test_reviewed_summary_exclusions
- 수정 파일: src/setlister/pipeline/review_diagnostics.py
- 커밋: feat(pipeline): summarize reviewed acceptance diagnostics
- [x] RED - [x] GREEN - [x] VERIFY - [x] COMMIT

### T3 판정과 레퍼런스 후보를 동결한다
- AC: AC-1,AC-2,AC-3
- 테스트: 합성metadata직접ID/유일후보/오류·실제5곡대조·입력SHA·재개時snapshot변경거절
- 수정 파일: scripts/diagnose_042.py
- 커밋: feat(experiments): freeze reviewed diagnostic inputs
- [x] RED N/A I/O - [x] GREEN - [x] VERIFY - [x] COMMIT

### T4 확장 인덱스의 개발 결과를 재계산한다
- AC: AC-2,AC-3,AC-4
- 테스트: 실제GPU두모델·83개원래top5재현·baseprefix/원본SHA·preview/full분리·임시음원삭제·실패보존
- 수정 파일: scripts/compare_042.py,scripts/diagnose_042.py
- 커밋: feat(experiments): compare expanded review references
- [x] RED N/A GPU I/O - [x] GREEN - [x] VERIFY - [x] COMMIT

### T5 진단 결과를 MLflow에 보존한다
- AC: AC-4
- 테스트: 실제diagnostic新run parent/split·원본/새결과/실패artifact·미확정제외·재실행idempotency
- 수정 파일: scripts/log_042.py
- 커밋: feat(experiments): log reviewed development diagnostics
- [x] RED N/A I/O - [x] GREEN - [x] VERIFY - [x] COMMIT

### T6 다음 단계와 사용자 작업을 정리한다
- AC: AC-3,AC-5
- 테스트: 실측수치/독립평가범위대조·사용자필수/선택·F백업·원본SHA/actionprefix
- 수정 파일: docs/experiments.md,README.md,specs/README.md,specs/042-review-catalog-diagnostics/{REPORT.md,USER_ACTIONS.md} (보고/색인문서 묶음)
- 커밋: docs(evaluation): document diagnostics and reviewer next steps
- [x] RED N/A 문서 - [x] GREEN - [x] VERIFY - [x] COMMIT
