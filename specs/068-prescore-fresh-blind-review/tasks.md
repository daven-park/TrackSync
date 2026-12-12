# 068 태스크

pytest source coverage와 실험script controls를 구분한다. 격리 I/O/HTTP/native metadata로 검증하며 실제 root를 합성 봉인하지 않는다.
각 task ruff→format check→mypy→pytest -q100%. 마지막 고정7단계/e2e 사전확인. UI는 기존HTML을 재사용한다.

### T1 새 점수 미계산8구간을 동결한다
AC: AC-1
테스트: `.agent-reports/068-frame-control.py` (격리I/O), 실제metadata2host
수정 파일: scripts/prepare_068.py, scripts/discover_068.py (실패 원본 동결), scripts/prepare_068_recovered.py, scripts/discover_068_recovered.py
파일 수 예외: 처음2개는 원래 조건의 실행 계보를 보존하는 frozen producer이며 뒤2개만 복구 조건이다.
커밋: `feat(validation): freeze eight fresh prescore review windows`
- [x] RED — missing prepare068 then recovered module
- [x] GREEN — 2newhosts8windows/8negativecontrols/score0/catalogfilter0/tamper pass; legacyfailure preserved
- [x] VERIFY — ruff/format/mypy/986passed100%
- [x] COMMIT

### T2 점수 미계산 블라인드 검수 화면을 연결한다
AC: AC-2
테스트: `.agent-reports/068-review-control.py` (격리HTTP/seal), Orca화면light/dark/375px
수정 파일: scripts/packet_068.py, scripts/review_068_server.py, scripts/blind_068.html
파일 수 예외: 기존 standalone UI의 서버/HTML을 원본 불변으로 각각 버전 보존하며 packet 연결 코드를 분리한다.
커밋: `feat(review): connect the fresh prescore blind packet`
- [x] RED — missing packet_068 module
- [x] GREEN — isolated HTTP/restart/prescoreseal/negative controls/Music link/Orca light-dark-375px/console0
- [x] VERIFY — ruff/format/mypy/986passed100%
- [x] COMMIT

### T3 미검수 상태의 추적과 복원을 보존한다
AC: AC-3
테스트: `.agent-reports/068-publication-check.py`, backup/close (native E2E)
수정 파일: scripts/log_068.py, REPORT.md/HANDOFF.md (결과문서 예외)
커밋: `feat(tracking): preserve the pending fresh review evidence`
- [x] RED — missing log_068 module in GPU env
- [x] GREEN — pending8/expectations0/Trace8+summary/parents19-9-15/source2882/protected199/republication0/F129SHA
- [x] VERIFY — ruff/format/mypy/986passed100%
- [x] COMMIT

| AC | 태스크 |
|---|---|
| AC-1 | T1 |
| AC-2 | T2 |
| AC-3 | T3 |
