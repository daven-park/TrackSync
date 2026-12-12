# 063 태스크

기존packet/alias검색·versionedBlindStore를재사용한다. scripts합성/실자료I/O는pytestcoverage와별도다.
각태스크ruff→format→mypy→pytest-q100%,최종고정7단계와화면검증.

### T1 거절 사례 8개의 블라인드 진단 packet을 고정한다
- AC: AC-1, AC-2
- 테스트: 합성 I/O·E2E — .agent-reports/063-control.py / source별최고점/무작위·중복/수락거절·블라인드packet·SHA/재사용/변조; 기존062-seal-control; 실제HTTP/UI
- 수정 파일: scripts/prepare_063.py
- 커밋: `feat(review): freeze eight blind rejected-query diagnostics`
- [x] RED — prepare_063 없음 ModuleNotFoundError
- [x] GREEN — source각최고거절1+무작위1·8개/중복0·예측없음·SHA/재사용/변조거절·실제0/8/미검수봉인거절·iframe/light/dark375/1440/console0
- [x] VERIFY — ruff/format/mypy76·986 passed/100%
- [x] COMMIT

### T2 검수 전 진단 자료의 계보를 보존한다
- AC: AC-3
- 테스트: E2E native — .agent-reports/063-publication-check.py / Dataset8빈정답·Trace/Issue·부모불변·재게시0/F/SQLite/bundle
- 수정 파일: scripts/log_063.py, specs/063-rejected-frame-diagnostic-review/REPORT.md, HANDOFF.md
- 파일수 예외: publisher와결과/인계문서
- 유형: 확인 테스트 — 기존native연동
- 커밋: `feat(tracking): preserve the unreviewed rejection diagnostics`
- [x] RED — N/A — 기존native연동 확인 테스트·중복키린트수정/최초게시본보존
- [x] GREEN — Dataset8빈정답·Trace8+요약/Issue·부모14/7/10·2437/199SHA불변·재게시0·최초producer보존·F73SHA/SQLite37run
- [x] VERIFY — ruff/format/mypy76·986 passed/100%
- [x] COMMIT

| AC | 태스크 |
|---|---|
| AC-1 | T1 |
| AC-2 | T1 |
| AC-3 | T2 |
