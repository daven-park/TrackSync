# 058 태스크

기존순수threshold/precision gate는재사용한다. 새오케스트레이션은임시I/O검증→실제봉인→GPU→native순서다.
각태스크ruff→format→mypy→pytest-q 100%,최종고정7단계. 원본판정/참조/모델은읽기만한다.

### T1 봉인과 원래 고정 조건을 새 입력에 연결한다
- AC: AC-1
- 테스트: 임시/실자료 I/O — .agent-reports/058-prepare-control.py / 원본봉인·기록일치·미봉인/변조거절·재사용
- 수정 파일: scripts/prepare_058.py
- 커밋: `feat(experiment): freeze sealed fresh pilot inputs`
- [x] RED — prepare_058 모듈없음
- [x] GREEN — 봉인/append·원문/고정조건 검증·입력복사/재사용·변조/미봉인거절·원본137파일불변
- [x] VERIFY — ruff/format/mypy76·986 passed/100%
- [x] COMMIT

### T2 고정 정책의 파일럿 지표와 적격성을 집계한다
- AC: AC-2
- 테스트: 합성I/O — .agent-reports/058-evaluation-control.py / outside원문·오답·무수락·미확정·그룹/게이트·재사용/변조
- 수정 파일: scripts/evaluate_058.py
- 커밋: `feat(validation): evaluate the preregistered pilot policy`
- [x] RED — evaluate_058 없음
- [x] GREEN — 합성고정정책·오답/목록밖/미확정수락·빈분모/그룹·051차단·outside재매핑0
- [x] VERIFY — ruff/format/mypy76·986 passed/100%
- [x] COMMIT

### T3 봉인된 query만 고정 모델로 추론한다
- AC: AC-3
- 테스트: 실제GPU I/O — .agent-reports/058-extraction-check.py / 12parts·길이/SHA·cleanup·재개0·고정평가
- 수정 파일: scripts/run_058.py
- 유형: 확인 테스트 — 기존embed_045/raw adapter에새test잠금연결
- 커밋: `feat(experiment): run bounded sealed pilot queries`
- [x] RED — N/A 기존 query 추출 경로 확인 테스트
- [x] GREEN — GTX1080 query12/405·810 고정·19.993초/cleanup·재개 추론0·평가 재사용/변조 거절·원본 불변
- [x] VERIFY — ruff/format/mypy76·986 passed/100%
- [x] COMMIT

### T4 봉인 평가의 추적과 복원 근거를 보존한다
- AC: AC-4
- 테스트: native/실자료 I/O — .agent-reports/058-publication-check.py / 새Dataset/run·부모불변·재게시0/F SHA·SQLite/bundle
- 수정 파일: scripts/log_058.py, specs/058-sealed-locked-pilot/REPORT.md, HANDOFF.md
- 파일수 예외: native publisher와평가/재개경계문서두개
- 유형: 확인 테스트 — 기존native API연동
- 커밋: `feat(tracking): preserve sealed locked pilot evaluation`
- [x] RED — N/A 기존 native 연동 확인 테스트
- [x] GREEN — 새 정답Dataset12·Trace12+요약/Issue·부모9/6/5·원본870/보호199 불변·재게시0·F424SHA/SQLiteok32runs
- [x] VERIFY — ruff/format/mypy76·986 passed/100%
- [x] COMMIT

| AC | 태스크 |
|---|---|
| AC-1 | T1 |
| AC-2 | T2 |
| AC-3 | T3 |
| AC-4 | T4 |
