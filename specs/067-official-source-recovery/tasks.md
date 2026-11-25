# 067 태스크

실험 scripts는 source coverage 대상과 분리된 격리 I/O·실제 metadata/GPU/native E2E로 검증한다.
태스크마다 ruff → format check → mypy → pytest -q100%를 순서대로 실행한다. 마지막 고정7단계/e2e 사전검사.

### T1 동일 ID의 대체 공식 source를 동결한다
AC: AC-1
테스트: `.agent-reports/067-prepare-control.py` (합성 I/O)와 metadata 실측
수정 파일: scripts/prepare_067.py
커밋: `feat(experiment): freeze the same-ID Music recovery source`
- [x] RED — missing prepare_067 module
- [x] GREEN — qualification 4 negative controls/source rows2/reuse and tamper pass
- [x] VERIFY — ruff/format/mypy/986 passed100%
- [x] COMMIT

### T2 원래 참조를 재사용해 실패 source만 복구한다
AC: AC-2
테스트: `.agent-reports/067-reuse-control.py` (격리 I/O), embed_066 실제 GTX1080 실행
수정 파일: scripts/reuse_067.py (원본 검증/재사용)
커밋: `feat(experiment): recover references with verified reuse lineage`
- [x] RED — missing reuse_067 module
- [x] GREEN — byte-identical4/lineage tamper rejected/GPU2 success/audio0
- [x] VERIFY — ruff/format/mypy/986 passed100%
- [x] COMMIT

### T3 복구 조건의 고정 정책 개발 비교를 기록한다
AC: AC-3
테스트: `.agent-reports/067-comparison-control.py` (격리 I/O·실제 배열/8query 검증)
수정 파일: scripts/compare_067.py
커밋: `feat(validation): compare the recovered coverage condition`
- [x] RED — missing compare_067 module
- [x] GREEN — 8query/810rows unchanged/reuse2+4/gold/replay/tamper pass
- [x] VERIFY — ruff/format/mypy/986 passed100%
- [x] COMMIT

### T4 복구 실험의 추적과 복원 증거를 보존한다
AC: AC-4
테스트: `.agent-reports/067-publication-check.py`, backup/close (native E2E)
수정 파일: scripts/log_067.py, REPORT.md/HANDOFF.md (실험 결과 문서 포함 예외)
커밋: `feat(tracking): preserve the official source recovery experiment`
- [x] RED — missing log_067 module in GPU env
- [x] GREEN — Trace3+8+summary/Issue/Dataset0/parents18-9-14/protected199/source2788/republication0/F125SHA
- [x] VERIFY — ruff/format/mypy/986 passed100%
- [x] COMMIT

| AC | 태스크 |
|---|---|
| AC-1 | T1 |
| AC-2 | T2 |
| AC-3 | T3 |
| AC-4 | T4 |
