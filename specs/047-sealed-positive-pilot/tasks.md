# 047 태스크

새src/프론트변경없음. 순수계산은045의TDD검증함수를공유한다.
실험I/O는합성보호검사/실제GPU·자료로검증하고RED N/A.
각코드태스크ruff→format→mypy→pytest-q; 최종고정7단계.

| AC | 태스크 |
|---|---|
| AC-1 | T1 |
| AC-2 | T2 |
| AC-3 | T2 |
| AC-4 | T2 |
| AC-5 | T3 |

### T1 새 봉인과 재사용 원본을 동결한다
- AC: AC-1
- 테스트: 실제packet/봉인manifest/모델/reference/calibration SHA·test미파싱·재실행/변조거절·F봉인백업
- 수정 파일: scripts/prepare_047.py
- 커밋: feat(experiments): freeze sealed test and reused calibration contexts
- [x] RED N/A I/O - [x] GREEN - [x] VERIFY - [x] COMMIT

### T2 새 잠금으로 독립test를 평가한다
- AC: AC-2,AC-3,AC-4
- 테스트: 합성prelock/변조/미완전입력/재사용거절·실제cal6동일성/lock→GPU5창→test1회·전체순위/분모/오디오삭제/재채점없음
- 수정 파일: scripts/evaluate_047.py; 기존embed_045.py/adapter는수정없이실행
- 커밋: feat(experiments): evaluate the newly sealed positive pilot once
- [x] RED N/A I/O - [x] GREEN - [x] VERIFY - [x] COMMIT

### T3 독립 평가 근거와 한계를 보존한다
- AC: AC-5
- 테스트: 새MLflow run/Dataset5 사람선언/recorded_output5·기존보정/준비Dataset불변·재게시재사용·E/F SHA/Git bundle
- 수정 파일: scripts/log_047.py, specs/047-sealed-positive-pilot/REPORT.md
- 부수 문서: HANDOFF.md, specs/README.md, docs/experiments.md
- 커밋: feat(experiments): preserve independent pilot evidence and readiness limits
- [x] RED N/A I/O - [x] GREEN - [x] VERIFY - [x] COMMIT
