# 062 태스크

기존 모델/원시 adapter/BlindStore/alias search를 재사용한다. scripts 합성·실자료 I/O 제어 확인은 pytest coverage와 별도다.
각 태스크 ruff→format→mypy→pytest-q100%, 최종 고정7단계/e2e 및 화면검증이다.

### T1 공개 metadata에서 점수 없는 새 프레임을 고정한다
- AC: AC-1
- 테스트: 합성 I/O·E2E — .agent-reports/062-frame-control.py — 제외/중복·timestamp 전체·catalog독립·선정/변조/재사용
- 수정 파일: scripts/discover_062.py, scripts/prepare_062.py
- 커밋: `feat(experiment): freeze the fresh score-blind source frame`
- [x] RED — prepare_062 없음 ModuleNotFoundError
- [x] GREEN — 합성32창·catalog독립/제외/중복·재사용/변조거절·실제프레임47창4채널
- [x] VERIFY — ruff/format/mypy76·986 passed/100%
- [x] COMMIT

### T2 고정 프레임의 새 query를 추론한다
- AC: AC-2
- 테스트: 합성 I/O·E2E — .agent-reports/062-inference-control.py — 고정score/threshold·실패/재개/변조·단위/정리; 실제GTX1080
- 수정 파일: scripts/embed_062.py
- 커밋: `feat(experiment): score the locked fresh query frame`
- [x] RED — embed_062 없음 ModuleNotFoundError
- [x] GREEN — 고정cosine/경계θ·terminal실패·재개/변조거절·실제GTX1080 첫query성공, 전체실행은최종검증에기록
- [x] VERIFY — ruff/format/mypy76·986 passed/100%
- [x] COMMIT

### T3 수락 프레임의 무작위 표본을 블라인드 검수로 제공한다
- AC: AC-3
- 테스트: 합성 I/O·E2E — .agent-reports/062-sample-control.py — 경계N/정확확률·SRS/불완료거절/재사용/변조·실제UI
- 수정 파일: scripts/sample_062.py
- 커밋: `feat(review): prepare a fixed random accepted sample`
- [x] RED — sample_062 없음 ModuleNotFoundError
- [x] GREEN — N1..500 exact최소n·SRS/순서독립/중복거절·예측없는8개packet·미검수봉인거절; 실자료packet/UI는전체추론후최종검증
- [x] VERIFY — ruff/format/mypy76·986 passed/100%
- [x] COMMIT

### T4 fix: 수락 표본의 추론 사실을 봉인 기록에 보존한다
- AC: AC-3
- 테스트: 합성 I/O·E2E — .agent-reports/062-seal-control.py / 빈검수봉인거절·합성8개저장/봉인/재로드·모델추론사실/예측비노출·protocolSHA
- 수정 파일: scripts/sample_062.py, scripts/review_062_server.py
- 커밋: `fix(review): bind accepted batches to their truthful review protocol`
- [x] RED — review_062_server 없음 ModuleNotFoundError
- [x] GREEN — 합성8개저장/봉인/재로드/재봉인·미검수거절·prior inference=true/예측비노출·protocolSHA
- [x] VERIFY — ruff/format/mypy76·986 passed/100%
- [x] COMMIT

### T5 fix: 원래 점수를 보존한 수치 재현 검증을 수행한다
- AC: AC-2, AC-3
- 테스트: 합성 I/O·실자료 — .agent-reports/062-replay-control.py / 미세차이·변조·순위/수락변경거절·실제47개원본SHA/재현
- 수정 파일: scripts/sample_062.py
- 커밋: `fix(validation): verify score replay without rewriting recorded predictions`
- [x] RED — verify_replay 없음 ImportError·첫실자료 exactfloat재현실패 보존
- [x] GREEN — 큰차이/순위/정책변경·경계거절·실자료47개SHA/순위/1위/수락불변·최대2.98e-8·원본점수보존
- [x] VERIFY — ruff/format/mypy76·986 passed/100%
- [x] COMMIT

### T6 검수 전 표본과 추론 계보를 보존한다
- AC: AC-4
- 테스트: 합성 I/O·E2E — .agent-reports/062-publication-check.py — nativeTrace/Issue/Dataset·부모불변/재게시0/F/SQLite/bundle
- 수정 파일: scripts/log_062.py, specs/062-fresh-accepted-sample-review/REPORT.md, HANDOFF.md
- 커밋: `feat(tracking): preserve the fresh accepted-sample provenance`
- 유형: 확인 테스트 — 기존 native 연동, 결과/인계문서 포함 파일수 예외
- [x] RED — N/A — 기존 native 연동 확인 테스트, 최초array-read오류는게시전수정·로그보존
- [x] GREEN — Trace47+요약/Issue·수락0/Dataset0·부모13/7/9·2157/199SHA불변·재게시0/F580SHA·SQLite36run·합성UI
- [x] VERIFY — ruff/format/mypy76·986 passed/100%
- [x] COMMIT

| AC | 태스크 |
|---|---|
| AC-1 | T1 |
| AC-2 | T2, T5 |
| AC-3 | T3, T4, T5 |
| AC-4 | T6 |
