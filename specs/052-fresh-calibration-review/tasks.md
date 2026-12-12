# 052 태스크

모델/라벨/점수에접근하지않는metadata-only 준비다. 단서파싱은합성unit,패킷I/O는임시synthetic root에서검증한다.
실제052판정에는쓰지않고UI저장은별도synthetic root만쓴다. backend태스크는ruff→format→mypy→pytest-q,
HTML은Node DOM/실제HTTP/Orca,최종고정7단계와375px/테마/콘솔·F보존을확인한다.

### T1 공개곡목의 유일한 제목 단서만 고른다
- AC: AC-1
- 테스트: unit — tests/test_calibration_sampling.py::test_title_hints_require_explicit_unique_full_titles (parameter), ::test_title_hints_preserve_metadata_and_exclude_ambiguity
- 수정 파일: src/setlister/pipeline/calibration_sampling.py
- 커밋: `feat(review): select explicit catalog title hints`
- [x] RED — calibration_sampling 모듈없음
- [x] GREEN — 제목/괄호대체/부분문자열·버전/동명·기간·입력불변18사례
- [x] VERIFY — ruff/format/mypy70,886 passed,3083Stmts/612Branch/100%
- [x] COMMIT

### T2 새보정용12개창을 점수 없이 동결한다
- AC: AC-2, AC-5
- 테스트: 합성/실자료I/O — .agent-reports/052-control.py/실제12개·기존영상배제·미검수·role/SHA·재사용/변조
- 수정 파일: scripts/prepare_052.py
- 커밋: `feat(review): freeze fresh calibration listening packet`
- [x] RED — prepare_052 모듈없음
- [x] GREEN — 새3방송/12개·각20초/단서6+대조6/rolecalibration·미검수·비중복/입력·출력변조거절
- [x] VERIFY — ruff/format/mypy70,886 passed/100%,실제packet SHA deea05e8
- [x] COMMIT

### T3 보정전용 검수 목적을 화면에 표시한다
- AC: AC-3
- 테스트: Node — tests/review_search_ui.test.cjs::all-calibration purpose is distinct from independent evaluation
- 수정 파일: scripts/blind_044.html
- 커밋: `feat(review): identify calibration-only listening sessions`
- [x] RED — 기준 HTML에서 목적 요소 누락으로 3 passed / 1 failed 확인 (편집과 겹친 첫 실행은 RED 증거에서 제외)
- [x] GREEN — 수정 후 Node DOM 4 passed
- [x] VERIFY — ruff/format/mypy70,886 passed,3083Stmts/612Branch/100%; 실제 화면 보정 안내/0 of 12 확인
- [x] COMMIT

### T4 검수준비 상태를 원본과 구분해 연결한다
- AC: AC-4, AC-5
- 테스트: 실제MLflow/HTTP/Orca I/O — .agent-reports/052-publication-check.py,합성저장/원본0·영상3·viewport/console/부모불변/F검증
- 수정 파일: scripts/log_052.py
- 유형: 확인 테스트 — 기존검수/추적native API와새packet의실제연동
- 커밋: `feat(tracking): record pending calibration review preparation`
- [x] RED — N/A (기존 native API와 새 패킷 연동 확인)
- [x] GREEN — Dataset 12개 정답 비어 있음, 준비 Trace12, 실제0/합성1 저장, iframe3 준비 완료
- [x] VERIFY — ruff/format/mypy70,886 passed/100%; 375px 양 테마/console0/Host403/private404; 부모4run/3dataset/2issue 불변; F121files/SQLiteok27runs
- [x] COMMIT

### T5 사용자 최소작업과 자료 한계를 보존한다
- AC: AC-5
- 테스트: 확인 테스트 — 실제packet/서버·원본0·F/목표95증거·사용자작업/STOP경계대조
- 수정 파일: specs/052-fresh-calibration-review/REPORT.md, USER_ACTIONS.md, HANDOFF.md
- 파일수 예외: 산출물보고/사용자행동/에이전트멈춤경계의문서3개를함께보존하며실행코드추가없음
- 커밋: `docs(review): preserve pending calibration handoff`
- [x] RED — N/A (문서·증거 대조)
- [x] GREEN — 최대12개/240초, 기존 재검수 없음, pending/보정 한계/봉인 후 경계/검색 별칭 후속 명시
- [x] VERIFY — 실제0/12, 목표95 선택·Dataset 빈정답/부모불변·F백업121개와 대조
- [x] COMMIT

| AC | 태스크 |
|---|---|
| AC-1 | T1 |
| AC-2 | T2 |
| AC-3 | T3 |
| AC-4 | T4 |
| AC-5 | T2,T4,T5 |
