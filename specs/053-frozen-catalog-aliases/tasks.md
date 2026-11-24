# 053 태스크

Backend는각태스크 ruff→format→mypy→pytest-q(100%)를통과한다. scripts I/O는synthetic임시root와실자료읽기대조,
서버는실제HTTP e2e다. 최종고정7단계/Node/Orca 확인. 실제052에판정/checkbox/봉인을저장하지않는다.

### T1 별칭을 같은 canonical ID의 검색에 보충한다
- AC: AC-1
- 테스트: unit — tests/test_review_search.py::test_aliases_preserve_canonical_identity, ::test_aliases_reject_foreign_identity
- 수정 파일: src/setlister/pipeline/review_search.py
- 커밋: `feat(review): search frozen metadata aliases by canonical id`
- [x] RED — ReviewSearchAlias import 없음
- [x] GREEN — 기존22+별칭14=36 passed, canonical결과/중복방지/언어혼합/외부ID거절
- [x] VERIFY — ruff/format/mypy70,900 passed,3094Stmts/616Branch/100%
- [x] COMMIT

### T2 동결 제공자 별칭 sidecar를 준비한다
- AC: AC-2
- 테스트: 합성/실자료 I/O — .agent-reports/053-alias-control.py (join/빠진필드/중복/빈표기/ID·SHA/재사용·변조)
- 수정 파일: scripts/review_aliases_053.py
- 커밋: `feat(review): preserve provider aliases as verified sidecars`
- [x] RED — review_aliases_053 모듈 없음
- [x] GREEN — 합성17검사/실제405곡·별칭55·동일표기350, 재사용/ID·SHA/부분파일거절
- [x] VERIFY — ruff/format/mypy70,900 passed,3094Stmts/616Branch/100%; packet SHA 유지
- [x] COMMIT

### T3 로컬 검수 검색에 검증한 별칭을 전달한다
- AC: AC-3, AC-4
- 테스트: e2e — tests/test_e2e_blind_review.py::test_blind_search_uses_verified_metadata_aliases; Node기존4/실제HTTP·Orca검색/실제0
- 수정 파일: scripts/blind_044_server.py
- 커밋: `feat(review): connect verified aliases to local catalog search`
- [x] RED — 최초기본marker제외는증거제외; e2e명시선택후 별칭검색0!=1 실패
- [x] GREEN — 격리HTTP e2e3 passed; 실제별칭55개/동일ID·중복0·판정0/사이드카404/Host403
- [x] VERIFY — ruff/format/mypy70,900 passed/8 deselected,3094Stmts/616Branch/100%; Node4 passed; Orca 합성375px/선택빈값/console0·실제0
- [x] COMMIT

### T4 검색 조건과 사람 청취 경계를 보존한다
- AC: AC-4
- 테스트: 확인 테스트 — .agent-reports/053-preservation.py, F source/SHA/bundle/052packet·protected199·MLflow부모 불변/사용자작업대조
- 수정 파일: specs/053-frozen-catalog-aliases/REPORT.md, HANDOFF.md
- 유형: 확인 테스트 — T1~T3의실자료·문서증거대조
- 커밋: `docs(review): preserve alias provenance and listening handoff`
- [x] RED — N/A (T1~T3 확인 테스트)
- [x] GREEN — 별칭55/원래052파일56·보호199/부모5run·4Dataset·2Issue 불변; E/F 원문·조건·양테마캡처
- [x] VERIFY — preservation.py/HTTP55·실제0/12·목표95미달성표시·사람청취경계/F6SHA/최종bundle계획 대조
- [x] COMMIT

| AC | 태스크 |
|---|---|
| AC-1 | T1 |
| AC-2 | T2 |
| AC-3 | T3 |
| AC-4 | T3,T4 |
