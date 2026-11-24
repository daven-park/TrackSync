# 061 태스크

기존identity/rank/frontier/host진단순수함수를재사용하며원본과파생해석을별도보존한다.
스크립트합성/실자료I/O는pytest기존스위트와별도로기록한다.
각태스크ruff→format→mypy→pytest-q100%,최종고정7단계다.

### T1 승인된 ID 규칙으로 파생 identity를 만든다
- AC: AC-1
- 테스트: 합성/실자료 I/O — .agent-reports/061-derive-control.py /동일ID·다른ID거절/모호·버전·가수·모델오답에도동일연결/원문·순위불변/재사용·변조거절
- 수정 파일: scripts/derive_061.py
- 커밋: `feat(experiment): derive approved provider-ID identities`
- [x] RED — derive_061 없음 ModuleNotFoundError
- [x] GREEN — 동일providerID 검증·5outside중1연결·모호/버전/가수/ID불일치 거절·오답예측독립·원문/순위불변·재사용/변조거절
- [x] VERIFY — ruff/format/mypy76·986 passed/100%
- [x] COMMIT

### T2 파생 보정 후보를 다음 검증 조건으로 고정한다
- AC: AC-2
- 테스트: 합성/실자료 I/O — .agent-reports/061-evaluation-control.py /060재현·curated주후보/host누수0·원문과분모구분·검증조건SHA/재사용·변조거절
- 수정 파일: scripts/evaluate_061.py
- 커밋: `feat(validation): freeze the approved derived validation candidate`
- [x] RED — evaluate_061 없음 ModuleNotFoundError
- [x] GREEN — 060원래뷰 재현·ID파생주후보·host누수0·후보/배제목록 잠금·원문/점수불변·재사용/변조거절
- [x] VERIFY — ruff/format/mypy76·986 passed/100%
- [x] COMMIT

### T3 승인 근거와 파생 후보의 계보를 보존한다
- AC: AC-3
- 테스트: E2E native/실자료 I/O — .agent-reports/061-publication-check.py /Trace·Issue/sourceDataset/부모불변·재게시0/F·SQLite/bundle
- 수정 파일: scripts/log_061.py, specs/061-provider-id-derived-calibration/REPORT.md, HANDOFF.md
- 파일수 예외: publisher와결과/인계문서두개
- 유형: 확인 테스트 — 기존native연동
- 커밋: `feat(tracking): preserve approved identity calibration lineage`
- [x] RED — N/A — 기존 native 연동 확인 테스트
- [x] GREEN — Trace24+요약/Issue·sourceDataset2·부모12/7/8·2126/199SHA불변·재게시0/F75SHA·SQLite35run
- [x] VERIFY — ruff/format/mypy76·986 passed/100%
- [x] COMMIT

| AC | 태스크 |
|---|---|
| AC-1 | T1 |
| AC-2 | T2 |
| AC-3 | T3 |
