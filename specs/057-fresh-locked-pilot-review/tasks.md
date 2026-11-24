# 057 태스크

기존사용자지시의새방송선정·직접검수·자동진행범위에서준비만한다. 점수/자동정답/새학습없음.
태스크마다ruff→format→mypy→pytest-q(100%),최종고정7단계. 브라우저검증은Orca CLI로한다.

### T1 이전 performer와 겹치지 않는 source를 고른다
- AC: AC-1
- 테스트: unit — tests/test_validation_sampling.py::test_fresh_sources_exclude_consumed_performers_and_channels, ::test_fresh_sources_reject_insufficient_or_duplicate_candidates
- 수정 파일: src/setlister/pipeline/validation_sampling.py
- 커밋: `feat(validation): select fresh performer sources without scores`
- [x] RED — validation_sampling 모듈없음
- [x] GREEN — 7unit·기존영상/performer/채널중복제외·부족/중복ID거절
- [x] VERIFY — ruff/format/mypy75·977 passed/100%; 구현 e6ce303
- [x] COMMIT

### T1b 공개 타임라인에서 완전제목 단서를 찾는다
- AC: AC-1b
- 테스트: unit — tests/test_public_timeline.py::test_public_timeline_requires_unique_complete_title, ::test_public_timeline_rejects_invalid_timestamps
- 수정 파일: src/setlister/pipeline/public_timeline.py
- 커밋: `feat(validation): parse explicit public timeline hints`
- [x] RED — public_timeline 모듈없음
- [x] GREEN — 9unit·명시시각/완전제목·유일ID/버전·부분문자·범위·중복·순서거절
- [x] VERIFY — ruff/format/mypy76·986 passed/100%
- [x] COMMIT

### T2 새 방송과 고정 정책의 미검수 packet을 잠근다
- AC: AC-2
- 테스트: 합성/실자료 I/O — .agent-reports/057-prepare-control.py / 실제metadata·단서/대조·제외·405참조/정책SHA·재사용/변조
- 수정 파일: scripts/discover_057.py, scripts/prepare_057.py
- 커밋: `feat(experiment): freeze fresh locked listening pilot`
- [x] RED — prepare_057 없음
- [x] GREEN — 합성/실제2source·12창·6단서/6대조·405IDs/810행·고정정책·봉인/판정0·변조/재사용
- [x] VERIFY — ruff/format/mypy76·986 passed/100%; 신규추론0
- [x] COMMIT

### T3 새 packet을 기존 블라인드 화면에 연결한다
- AC: AC-3
- 테스트: 실제HTTP/Orca — .agent-reports/057-ui-check.json / 375px양테마·iframe·검색/console·실제0/12·합성저장
- 수정 파일: specs/057-fresh-locked-pilot-review/USER_ACTIONS.md
- 유형: 확인 테스트 — 기존blind_044_server/053 aliases 연동,제품UI변경없음
- 커밋: `docs(review): connect fresh pilot to verified listening screen`
- [x] RED — N/A 기존 UI/alias 연결
- [x] GREEN — Orca 두영상준비·무음2초/375px양테마·overflow/console0·합성HTTP저장1·실제0/12·alias55·DOM4
- [x] VERIFY — ruff/format/mypy76·986 passed/100%; 실제원본130파일불변
- [x] COMMIT

### T4 미검수 준비 기록과 복원 근거를 보존한다
- AC: AC-4
- 테스트: native/실자료 I/O — .agent-reports/057-publication-check.py / 빈expectations12·부모불변/재게시0/F SHA·SQLite/bundle
- 수정 파일: scripts/log_057.py, specs/057-fresh-locked-pilot-review/REPORT.md, HANDOFF.md
- 파일수 예외: native publisher한개와결과/재개경계문서두개
- 유형: 확인 테스트 — 기존native API연동
- 커밋: `feat(tracking): preserve unreviewed locked pilot preparation`
- [x] RED — N/A 기존 native 미검수 준비 연동
- [x] GREEN — Dataset12/빈expectations0·Trace12·부모8run/5Dataset/5Issue·원본733/보호199불변·재게시0
- [x] VERIFY — ruff/format/mypy76·986 passed/100%; F279SHA·SQLiteok31run
- [x] COMMIT

| AC | 태스크 |
|---|---|
| AC-1 | T1 |
| AC-1b | T1b |
| AC-2 | T2 |
| AC-3 | T3 |
| AC-4 | T4 |
