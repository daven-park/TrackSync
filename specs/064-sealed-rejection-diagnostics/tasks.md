# 064 태스크

기존seal/identity/score/gate를재사용한다. 실자료/합성script I/O는pytest986개와별도다. 각태스크ruff→format→mypy→pytest-q100%,최종고정7단계.

### T1 봉인된 원문과 고정 조건을 동결한다
- AC: AC-1
- 테스트: 합성 I/O·E2E — .agent-reports/064-prepare-control.py / seal/packet·attestation·시간·8개원문/벡터/47점수·재사용/변조거절
- 수정 파일: scripts/prepare_064.py
- 커밋: `feat(experiment): freeze the sealed rejection diagnostic evidence`
- [x] RED — prepare_064 없음 ModuleNotFoundError
- [x] GREEN — 8개seal/packet/원문/attestation·시간검증·source/47점수복사·재사용/변조거절
- [x] VERIFY — ruff/format/mypy76·986 passed/100%
- [x] COMMIT

### T2 고정 점수의 거절 원인을 진단한다
- AC: AC-2
- 테스트: 합성 I/O·E2E — .agent-reports/064-analysis-control.py / 원문/정확ID·known0/수락0·목록밖/비가창·순위/수락불변·gate차단·재사용/변조거절
- 수정 파일: scripts/analyze_064.py
- 커밋: `feat(validation): diagnose the sealed rejection causes`
- [x] RED — analyze_064 없음 ModuleNotFoundError
- [x] GREEN — 가창3outside/토크4/BGM1·known0/수락0null·정확ID연결0·원문/순위/θ불변·gate차단·재사용/변조거절
- [x] VERIFY — ruff/format/mypy76·986 passed/100%
- [x] COMMIT

### T3 원문 정답과 진단 계보를 보존한다
- AC: AC-3
- 테스트: 합성 I/O·E2E — .agent-reports/064-publication-check.py / 새goldDataset8·pending원본빈값·Trace/Issue·부모불변/재게시0/F/SQLite/bundle
- 수정 파일: scripts/log_064.py, specs/064-sealed-rejection-diagnostics/REPORT.md, HANDOFF.md
- 커밋: `feat(tracking): preserve the sealed rejection diagnostic lineage`
- 유형: 확인 테스트 — 기존native연동; 결과/인계문서파일수예외
- [x] RED — N/A — 기존native연동 확인 테스트
- [x] GREEN — 새goldDataset8/원문·pending빈값·Trace8+요약/Issue·부모15/8/11·2468/199SHA불변·재게시0/F206SHA·SQLite38run
- [x] VERIFY — ruff/format/mypy76·986 passed/100%
- [x] COMMIT

| AC | 태스크 |
|---|---|
| AC-1 | T1 |
| AC-2 | T2 |
| AC-3 | T3 |
