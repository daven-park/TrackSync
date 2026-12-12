# 066 태스크

기존raw adapter/2창extractor의버전분리본과고정정책을쓴다. script합성·실자료I/O는pytestcoverage와별도다. 각태스크ruff→format→mypy→pytest-q100%,최종고정7단계.

### T1 고정 참조 실험 입력을 동결한다
- AC: AC-1
- 테스트: 합성 I/O·E2E — .agent-reports/066-prepare-control.py / 3source/6창·810/8query/gold/θ·재사용/변조거절
- 수정 파일: scripts/prepare_066.py
- 커밋: `feat(experiment): freeze the fixed coverage comparison inputs`
- [x] RED — prepare_066 없음 ModuleNotFoundError
- [x] GREEN — 065固定3source/6창·old810/8query/gold/θ동결·재사용/변조거절
- [x] VERIFY — ruff/format/mypy76·986 passed/100%
- [x] COMMIT

### T2 새 공식 Music 참조만 추론한다
- AC: AC-2
- 테스트: 합성 I/O·E2E — .agent-reports/066-extraction-control.py / terminal실패·재개/불완전거절·실제GTX1080/2x1024·audio정리
- 수정 파일: scripts/embed_066.py
- 커밋: `feat(experiment): extract the three fixed Music references`
- [x] RED — embed_066 없음 ModuleNotFoundError
- [x] GREEN — terminal실패/보류재시도거절·고정Music URL/1source명령·실제GTX1080접근실패기록·임시audio정리; 전체실행최종보고
- [x] VERIFY — ruff/format/mypy76·986 passed/100%
- [x] COMMIT

### T3 확장 카탈로그의 고정 정책을 비교한다
- AC: AC-3
- 테스트: 합성 I/O·E2E — .agent-reports/066-comparison-control.py / 전체성공결합/부분실패차단·810행불변·원문/파생coverage/고정θ·gate차단/재사용/변조거절
- 수정 파일: scripts/compare_066.py
- 커밋: `feat(validation): compare fixed-policy catalog coverage`
- [x] RED — compare_066 없음 ModuleNotFoundError
- [x] GREEN — 배열결합/원래행보존·실패pending분리/norm거절·실제2성공1실패/4벡터·비교미실행/408인덱스생성금지·재사용/변조거절
- [x] VERIFY — ruff/format/mypy76·986 passed/100%
- [x] COMMIT

### T4 참조 추론과 개발 비교의 계보를 보존한다
- AC: AC-4
- 테스트: 합성 I/O·E2E — .agent-reports/066-publication-check.py / source성공/실패Trace·query/요약/Issue·부모/원본불변·재게시0/F/SQLite/bundle
- 수정 파일: scripts/log_066.py, specs/066-coverage-reference-comparison/REPORT.md, HANDOFF.md
- 커밋: `feat(tracking): preserve the coverage reference experiment`
- 유형: 확인 테스트 — 기존native연동; 결과/인계문서파일수예외
- [x] RED — N/A — 기존native연동 확인 테스트
- [x] GREEN — 참조Trace3+요약/Issue·실제4벡터/1접근실패·비교차단·Dataset0·부모17/9/13·2740/199SHA·재게시0/F114SHA/SQLite40run
- [x] VERIFY — ruff/format/mypy76·986 passed/100%
- [x] COMMIT

| AC | 태스크 |
|---|---|
| AC-1 | T1 |
| AC-2 | T2 |
| AC-3 | T3 |
| AC-4 | T4 |
