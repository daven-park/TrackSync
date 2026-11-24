# 056 태스크

unit합성 규칙→metadata-only→사전잠금→실제GPU→비교→native기록/복원.
태스크마다 ruff→format→mypy→pytest-q(100%),최종 고정7단계. 기존파일/정답은 읽기만 한다.

### T1 점수와 무관한 두 참조 창을 계산한다
- AC: AC-1
- 테스트: unit — tests/test_reference_windows.py::test_reference_windows_use_fixed_duration_fractions
- 수정 파일: src/setlister/pipeline/reference_windows.py
- 커밋: `feat(recognition): fix reference windows at duration thirds`
- [x] RED — 모듈없음 import 실패
- [x] GREEN — 2 unit 통과·비유한/짧은길이 거절
- [x] VERIFY — ruff/format/mypy74·957 passed/100%
- [x] COMMIT

### T2 같은 예산의 참조 행만 복사 교체한다
- AC: AC-2
- 테스트: unit — tests/test_reference_windows.py::test_reference_replacement_preserves_other_rows, ::test_reference_replacement_rejects_invalid_budget
- 수정 파일: src/setlister/pipeline/reference_windows.py
- 커밋: `feat(recognition): replace reference rows within fixed budget`
- [x] RED — replace_reference_rows import 없음
- [x] GREEN — 추가13 unit·교체외 bytes/원본불변·예산/유한값 거절
- [x] VERIFY — ruff/format/mypy74·970 passed/100%
- [x] COMMIT

### T3 공식 Music 출처와 실험 입력을 먼저 잠근다
- AC: AC-3
- 테스트: 합성/실자료 I/O — .agent-reports/056-prepare-control.py / metadata원문·source별근거·기존SHA·재사용/변조거절
- 수정 파일: scripts/prepare_056.py, scripts/discover_056.py
- 커밋: `feat(experiment): freeze official Music reference sources`
- [x] RED — prepare_056 import 없음
- [x] GREEN — 공식ATV6/동일track locale·앨범·길이/7오염거절·입력변조거절·사전잠금
- [x] VERIFY — ruff/format/mypy74·970 passed/100%; 새추론0
- [x] COMMIT

### T4 같은 보정 query에서 두 참조 조건을 비교한다
- AC: AC-5
- 테스트: 합성/실자료 I/O — .agent-reports/056-evaluation-control.py / baseline054재현·타곡bytes·조건별지표·실패·재사용/변조
- 수정 파일: scripts/evaluate_056.py
- 커밋: `feat(experiment): compare fixed reference conditions on reused queries`
- [x] RED — evaluate_056 import 없음
- [x] GREEN — 합성 회귀/오답 드러냄·실제baseline 전체405순위/점수차0 재현
- [x] VERIFY — ruff/format/mypy74·970 passed/100%; 실제새조건 비교는T5 추출후
- [x] COMMIT

### T5 고정 참조 구간을 재개 가능한 별도 벡터로 만든다
- AC: AC-4
- 테스트: 실제GPU I/O — .agent-reports/056-extraction-check.py / 6곡고정2창·part SHA·cleanup·재개불변
- 수정 파일: scripts/embed_056.py
- 유형: 확인 테스트 — 기존 raw_045_adapter를 새잠금조건으로 실행
- 커밋: `feat(experiment): extract bounded Music reference windows`
- [x] RED — N/A 기존 raw adapter 연동 확인
- [x] GREEN — GTX1080 6곡12벡터/실패0·cleanup0·재개모델로드0·원본171/보호199불변·399곡798행byte동일
- [x] VERIFY — ruff/format/mypy74·970 passed/100%; strict7/metadata8·변조3종거절·baseline차0
- [x] COMMIT

### T6 새 참조 조건의 추적과 복원 근거를 보존한다
- AC: AC-6
- 테스트: native/실자료 I/O — .agent-reports/056-publication-check.py / 부모·Dataset불변·재게시0/F SHA·SQLite/bundle
- 수정 파일: scripts/log_056.py, specs/056-music-reference-window-pilot/REPORT.md, HANDOFF.md
- 파일수 예외: native publisher 한개와 사람이 읽는 결과/재개경계 문서 두개
- 유형: 확인 테스트 — 기존 native API 연동
- 커밋: `feat(tracking): preserve exploratory reference pilot evidence`
- [x] RED — N/A 기존native API 연동 확인
- [x] GREEN — 새run/참조Trace6+요약1/Issue·이전7run/5Dataset/4Issue·4DB테이블불변/재게시0
- [x] VERIFY — ruff/format/mypy74·970 passed/100%; F1132SHA·SQLiteok30run/원본171·보호199불변
- [x] COMMIT

| AC | 태스크 |
|---|---|
| AC-1 | T1 |
| AC-2 | T2 |
| AC-3 | T3 |
| AC-4 | T5 |
| AC-5 | T4 |
| AC-6 | T6 |
