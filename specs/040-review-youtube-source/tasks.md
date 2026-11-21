# 040 태스크

src는 TDD·strict mypy·line/branch100%, scripts I/O/UI는 합성HTTP/실제조회/브라우저 실행(RED N/A)을 따른다.
backend VERIFY는 ruff→format→mypy→pytest-q, 최종 고정7단계다. 시험은 별도합성root에만 쓰고 실제원본/action prefix를 보존한다.

|AC|태스크|
|---|---|
|AC-1|T3,T5,T6|
|AC-2|T1,T3,T4,T5|
|AC-3|T1,T2,T3,T4|
|AC-4|T2,T3,T4,T5,T6|
|AC-5|T5,T6|

### T1 YouTube 출처 단서를 검증한다
- AC: AC-2,AC-3
- 테스트: unit tests/test_review_youtube.py::test_youtube_source_evidence,::test_youtube_invalid_metadata
- 수정 파일: src/setlister/pipeline/review_youtube.py
- 커밋: feat(pipeline): validate youtube review sources
- [x] RED - [x] GREEN - [x] VERIFY - [x] COMMIT

### T2 YouTube 추가 목록의 버전을 보존한다
- AC: AC-3,AC-4
- 테스트: unit tests/test_review_youtube.py::test_youtube_catalog_versions,::test_youtube_catalog_rejects_foreign_base
- 수정 파일: src/setlister/pipeline/review_youtube.py
- 커밋: feat(pipeline): version youtube review additions
- [x] RED - [x] GREEN - [x] VERIFY - [x] COMMIT

### T3 대체 국가와 YouTube metadata를 조회하고 저장한다
- AC: AC-1,AC-2,AC-3,AC-4
- 테스트: 합성 provider/process·KRempty→US·US오류·cache·timeout·출처거절·동시중복·fsync/재시작·receiptSHA / 실제관객이될게조회
- 수정 파일: scripts/review_youtube_040.py,scripts/review_catalog_039.py
- 커밋: feat(experiments): persist youtube sources and country fallback
- [x] RED N/A (I/O 실행) - [x] GREEN - [x] VERIFY - [x] COMMIT

### T4 YouTube ID를 검수와 MLflow에 연결한다
- AC: AC-2,AC-3,AC-4
- 테스트: 합성 HTTP search/add/correct/export·400/403/502·confirm제한·MLflow metadata/CODE feedback
- 수정 파일: scripts/assist_037_server.py,scripts/assist_037.py
- 커밋: feat(experiments): connect youtube review identities
- [x] RED N/A (I/O 실행) - [x] GREEN - [x] VERIFY - [x] COMMIT

### T5 검수 화면에서 음원 출처를 선택한다
- AC: AC-1,AC-2,AC-4,AC-5
- 테스트: 합성 브라우저 실제KR검색/미국결과저장·YouTube검색/음원추가·링크/출처·없음/오류/지연취소/부분실패·sameiframe·375light/dark
- 수정 파일: scripts/assist_037.html
- 커밋: feat(experiments): expose youtube music review search
- [x] RED N/A (UI 실행) - [x] GREEN - [x] VERIFY - [x] COMMIT

### T6 실제 검색 원인과 출처 보존을 기록한다
- AC: AC-1,AC-4,AC-5
- 테스트: 원본SHA/actionprefix·E증거/F백업·기존039version보존·실서버읽기조회
- 수정 파일: docs/experiments.md,README.md,specs/README.md,specs/040-review-youtube-source/REPORT.md (문서색인/보고 묶음)
- 커밋: docs(evaluation): document youtube review evidence
- [ ] RED N/A (문서/실행) - [ ] GREEN - [ ] VERIFY - [ ] COMMIT
