# 055 태스크

합성unit→임시synthetic I/O→실제저장결과읽기/native연동으로검증한다.
backend 태스크마다 ruff→format→mypy→pytest-q(100%),최종고정7단계. 새GPU/음원/사람판정없음.

### T1 방송 단위로 분리한 보정 안정성을 집계한다
- AC: AC-1
- 테스트: unit — tests/test_calibration_audit.py::test_source_holdout_keeps_complete_sources_out, ::test_source_holdout_handles_empty_or_invalid_evidence
- 수정 파일: src/setlister/pipeline/calibration_audit.py
- 커밋: `feat(recognition): audit calibration with held-out sources`
- [x] RED — calibration_audit 모듈 없음
- [x] GREEN — 두방향/전체source분리·ID무교집합/빈학습·분모/오답·검증9 passed
- [x] VERIFY — ruff/format/mypy73,940 passed,3209Stmts/630Branch/100%
- [x] COMMIT

### T2 단조 신뢰도 규칙의 분리 한계를 찾는다
- AC: AC-2
- 테스트: unit — tests/test_calibration_audit.py::test_confidence_dominators_require_all_features, ::test_confidence_dominators_reject_duplicate_cases
- 수정 파일: src/setlister/pipeline/calibration_audit.py
- 커밋: `feat(recognition): expose confidence dominance witnesses`
- [x] RED — ConfidenceObservation import 없음
- [x] GREEN — 전체24 unit(추가15),3특징동시/동점·미확정/외부ID·중복·유한값 검증
- [x] VERIFY — ruff/format/mypy73,955 passed,3230Stmts/636Branch/100%
- [x] COMMIT

### T3 저장 점수와 참조 길이로 진단 근거를 동결한다
- AC: AC-3
- 테스트: 합성/실자료 I/O — .agent-reports/055-audit-control.py / 실제12 source분리·지배근거·부분참조교차검증/재사용·변조
- 수정 파일: scripts/audit_055.py
- 커밋: `feat(experiment): freeze stored calibration stability audit`
- [x] RED — audit_055 모듈 없음
- [x] GREEN — 합성source분리/part벡터join·offset미확인/변조·재사용/최소2후보거절; 실제두거리OOF3/8·지배2·조건부상한4/8
- [x] VERIFY — ruff/format/mypy73,955 passed,3230Stmts/636Branch/100%; 실제추론0/라벨0/참조변경0·재사용불변
- [x] COMMIT

### T4 기존 Dataset을 참조하는 진단 기록을 연결한다
- AC: AC-4
- 테스트: 실제native I/O — .agent-reports/055-publication-check.py / 새Dataset0·추론0·부모불변·재게시0
- 수정 파일: scripts/log_055.py
- 유형: 확인 테스트 — 기존 native API와새진단결과연동
- 커밋: `feat(tracking): record calibration stability diagnosis`
- [x] RED — N/A (native API 확인 테스트)
- [x] GREEN — Dataset054읽기참조/새Dataset·추론0, foldTrace6+요약1·Issue, 부모6run/5Dataset/3Issue불변·재게시0
- [x] VERIFY — ruff/format/mypy73,955 passed/100%; dataset4테이블원문동일(20datasets/343records),보호199/054source80/052source63불변
- [x] COMMIT

### T5 새 조건 결정에 필요한 근거와 복원 자료를 보존한다
- AC: AC-4
- 테스트: 문서/실자료 — 원본·부모불변/E·F SHA/DB계보/bundle/새조건과현재한계대조
- 수정 파일: specs/055-calibration-stability-audit/REPORT.md, HANDOFF.md, NEXT_CONDITION.md
- 파일수 예외: 결과·재개경계·검토가능한후속조건의문서3개,실행코드추가없음
- 유형: 확인 테스트
- 커밋: `docs(experiment): preserve stability evidence and next condition proposal`
- [x] RED — N/A (문서·근거 대조)
- [x] GREEN — OOF3/8·조건부단조상한4/8·길이/offset미확인·6곡예산고정제안과사용자선택/결정SHA 보존
- [x] VERIFY — native부모/DB dataset4테이블원문불변·보호199/054source80/052source63/F63SHA·SQLiteok29run/복원계보 대조
- [x] COMMIT

| AC | 태스크 |
|---|---|
| AC-1 | T1 |
| AC-2 | T2 |
| AC-3 | T3 |
| AC-4 | T4,T5 |
