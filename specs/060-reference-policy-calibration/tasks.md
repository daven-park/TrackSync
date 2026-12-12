# 060 태스크

외부서비스/모델추론이없는개발보정이다. 기존rank/frontier/host holdout/지배진단을재사용한다.
스크립트합성I/O와실자료/native E2E CLI 확인은pytest기존986개와별도로기록한다.
각태스크ruff→format→mypy→pytest-q100%,마지막고정7단계다.

### T1 소비된 두 코호트와 같은 참조를 동결한다
- AC: AC-1
- 테스트: 합성/실자료 I/O — .agent-reports/060-prepare-control.py /24개·SHA/shape·중복/코호트·같은catalog·3host/재사용·변조거절
- 수정 파일: scripts/prepare_060.py
- 커밋: `feat(experiment): freeze the consumed calibration cohorts`
- [x] RED — prepare_060 없음 ModuleNotFoundError
- [x] GREEN — 24개중복거절·동일405/810·원문/metadata·3host·SHA/shape·재사용·변조거절·추론0
- [x] VERIFY — ruff/format/mypy76·986 passed/100%
- [x] COMMIT

### T2 원문 우선 후보와 라벨 해석 민감도를 계산한다
- AC: AC-2
- 테스트: 합성/실자료 I/O — .agent-reports/060-analysis-control.py /빈수락·원문/metadata분리·주후보고정·host교차없음·라벨검수제안/060-replay.py
- 수정 파일: scripts/evaluate_060.py
- 커밋: `feat(validation): analyze strict calibration and host stability`
- [x] RED — evaluate_060 없음 ModuleNotFoundError
- [x] GREEN — 24개재순위·fresh059오차0·strict주후보유지/metadata분리·host누수0·원문불변·검수제안1/예측0·재사용/변조거절
- [x] VERIFY — ruff/format/mypy76·986 passed/100%
- [x] COMMIT

### T3 개발 보정과 검수 근거를 추적한다
- AC: AC-3
- 테스트: E2E native/실자료 I/O — .agent-reports/060-publication-check.py /부모불변·새Dataset0·Trace/Issue·재게시0/F·SQLite/bundle
- 수정 파일: scripts/log_060.py, specs/060-reference-policy-calibration/REPORT.md, HANDOFF.md
- 파일수 예외: native publisher와최종결과/인계문서2개
- 유형: 확인 테스트 — 기존native연동
- 커밋: `feat(tracking): preserve calibration sensitivity evidence`
- [x] RED — N/A 기존 native 연동 확인
- [x] GREEN — 개발run·Trace24+요약/Issue·sourceDataset2/신규0·부모11/7/7·2039/199불변·재게시0·F186SHA/SQLiteok34runs
- [x] VERIFY — ruff/format/mypy76·986 passed/100%
- [x] COMMIT

| AC | 태스크 |
|---|---|
| AC-1 | T1 |
| AC-2 | T2 |
| AC-3 | T3 |
