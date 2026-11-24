# 048 태스크

순수 검색 unit은 합성 카탈로그만 사용한다. HTTP e2e는 tmp_path의 synthetic packet에서만 저장/봉인한다.
화면 테스트는 기존 frontend/node_modules의 jsdom으로 독립 HTML을 실행한다(Next 앱 변경 없음).
백엔드 태스크마다 ruff→format→mypy→pytest-q, HTTP 태스크는 해당 e2e도 실행한다.
화면 태스크는 node DOM 검증과 같은 백엔드 게이트, 최종에는 고정7단계와 Orca 실화면을 확인한다.
기존047/046 frozen 파일을 baseline에 SHA 보존한 후 시작한다.

### T1 표기 차이가 있는 메타데이터 검색 후보를 반환한다
- AC: AC-1, AC-2
- 테스트: unit — tests/test_review_search.py::test_search_handles_spelling_without_changing_identity (파라미터), ::test_search_preserves_limits_order_and_validation
- 수정 파일: src/setlister/pipeline/review_search.py
- 커밋: `feat(review): add metadata spelling search`
- [x] RED — 새 모듈 import 실패
- [x] GREEN — 합성 검색22사례 통과
- [x] VERIFY — ruff/format/mypy, 807 passed, line+branch100%
- [x] COMMIT

### T2 로컬 HTTP에서 동결 카탈로그를 읽기 전용으로 검색한다
- AC: AC-3
- 테스트: e2e — tests/test_e2e_blind_review.py::test_catalog_search_is_metadata_only_and_does_not_rewrite_seals
- 수정 파일: scripts/blind_044_server.py
- 기존 테스트 변경: synthetic packet 생성 부분을 파일내 helper로 추출해 두 실제 HTTP 테스트가 공유한다. 기존 저장/재시작 AC는 유지한다.
- 커밋: `feat(review): expose read-only catalog search`
- [x] RED — 실제 HTTP 검색404
- [x] GREEN — 실제 HTTP2 passed, 검색 전후 판정/봉인 bytes 동일
- [x] VERIFY — ruff/format/mypy, 807 passed, line+branch100%
- [x] COMMIT

### T3 직접 선택하는 검색 화면을 연결한다
- AC: AC-4, AC-5
- 테스트: node — tests/review_search_ui.test.cjs의 목록 상태/응답 경합, 직접 입력/명시적 선택 테스트 2개
- 수정 파일: scripts/blind_044.html
- 커밋: `feat(review): require explicit metadata candidate selection`
- [x] RED — 기존 UI는 검색 HTTP/직접 입력 후보 동작 없음
- [x] GREEN — 합성 DOM2 passed, 상태/경합/안전한 표시/명시적 선택 검증
- [x] VERIFY — node2 passed, ruff/format/mypy,807 passed,line+branch100%
- [x] COMMIT

### T4 기존 실험을 보존하며 검색 개선 증거를 기록한다
- AC: AC-6
- 테스트: 확인 테스트 — T1~3 이후 합성 UI/실제 packet 읽기 전용 검색, baseline/final SHA, F 백업 비교 및 브라우저 screenshot
- 수정 파일: specs/048-review-metadata-search/REPORT.md, HANDOFF.md
- 유형: 확인 테스트 — RED N/A (T1~3 구현 이후 실자료/브라우저 검증)
- 커밋: `docs(review): preserve 048 search verification`
- [ ] RED — N/A
- [ ] GREEN
- [ ] VERIFY
- [ ] COMMIT

| AC | 태스크 |
|---|---|
| AC-1 | T1 |
| AC-2 | T1 |
| AC-3 | T2 |
| AC-4 | T3 |
| AC-5 | T3 |
| AC-6 | T4 |
