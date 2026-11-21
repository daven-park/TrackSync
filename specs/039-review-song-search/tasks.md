# 039 태스크

src는 TDD·unit·mypy·line/branch100%, scripts는 합성 HTTP/브라우저·실제 metadata 조회로 검증한다.
backend VERIFY는 ruff→format→mypy→pytest-q, 최종 고정7단계. 시험은 실제 검수 자료에 쓰지 않는다.

|AC|태스크|
|---|---|
|AC-1|T1,T3,T4,T5,T6|
|AC-2|T1,T2,T4,T5|
|AC-3|T5,T6|
|AC-4|T1,T2,T5,T6,T7|
|AC-5|T2,T4,T5,T7|
|AC-6|T1,T3,T4,T5,T6|

### T1 검색/선택/추가 metadata를 검증한다
- AC: AC-1,AC-2,AC-4,AC-6
- 테스트: unit tests/test_review_catalog.py::test_review_catalog_metadata, ::test_review_catalog_metadata_rejects_invalid_input
- 수정 파일: src/setlister/pipeline/review_catalog.py
- 커밋: feat(pipeline): validate review catalog metadata
- [x] RED - [x] GREEN - [x] VERIFY - [x] COMMIT

### T2 기존 별칭 ID와 catalog version을 보존한다
- AC: AC-2,AC-4,AC-5
- 테스트: unit tests/test_review_catalog.py::test_review_catalog_deduplicates_and_versions, ::test_review_catalog_versions_are_stable_and_bound_to_inputs
- 수정 파일: src/setlister/pipeline/review_catalog.py
- 커밋: feat(pipeline): preserve review song identities and versions
- [ ] RED - [ ] GREEN - [ ] VERIFY - [ ] COMMIT

### T3 iTunes 곡 목록을 검색한다
- AC: AC-1,AC-6
- 테스트: unit tests/test_catalog_itunes.py::test_search_tracks_returns_song_choices, ::test_search_tracks_preserves_upstream_errors
- 수정 파일: src/setlister/catalog/itunes.py
- 커밋: feat(catalog): search song metadata for manual review
- [ ] RED - [ ] GREEN - [ ] VERIFY - [ ] COMMIT

### T4 추가 곡과 provider 응답을 내구성 있게 보존한다
- AC: AC-1,AC-2,AC-5,AC-6
- 테스트: 합성 provider/실제조회·lookup·동시중복·fsync/재시작·응답SHA·오류/empty/cache분리
- 수정 파일: scripts/review_catalog_039.py
- 커밋: feat(experiments): persist searched review songs separately
- [ ] RED N/A (I/O 실행) - [ ] GREEN - [ ] VERIFY - [ ] COMMIT

### T5 추가 곡을 검수 저장과 export에 연결한다
- AC: AC-1,AC-2,AC-3,AC-4,AC-5,AC-6
- 테스트: 합성 HTTP search/add/review/export·400/403/404/502·추가ID 교정·원본보존·MLflow metadata/추가만동기화
- 수정 파일: scripts/assist_037_server.py, scripts/assist_037.py
- 커밋: feat(experiments): connect review song additions and provenance
- [ ] RED N/A (I/O 실행) - [ ] GREEN - [ ] VERIFY - [ ] COMMIT

### T6 온라인 곡을 골라 추가하고 현재 항목에 저장한다
- AC: AC-1,AC-3,AC-4,AC-6
- 테스트: 합성 브라우저 실제검색/추가/판정/재선택·기존ID·오류/없음/지연취소/부분실패·player·light/dark375
- 수정 파일: scripts/assist_037.html
- 커밋: feat(experiments): add online song search to review
- [ ] RED N/A (UI 실행) - [ ] GREEN - [ ] VERIFY - [ ] COMMIT

### T7 metadata 추가의 평가 범위와 현재 절차를 기록한다
- AC: AC-4,AC-5
- 테스트: 원본hash·기존action prefix·export·등록대기·음원미취득·백업
- 수정 파일: docs/experiments.md, specs/039-review-song-search/REPORT.md, specs/README.md, README.md
- 커밋: docs(evaluation): document review catalog additions
- [ ] RED N/A (문서/실행) - [ ] GREEN - [ ] VERIFY - [ ] COMMIT
