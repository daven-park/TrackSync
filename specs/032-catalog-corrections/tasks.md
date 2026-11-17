# 032 태스크

규칙: 태스크 하나 = 한 문장 동작 하나 = 테스트 함수 1~2개 = 소스 파일 1~2개 = 커밋 하나
(CONTRIBUTING.md 5.1). 모든 수용 기준은 아래 표에서 태스크 하나 이상에 연결돼야 한다.

공통
- 백엔드만 바뀐다(프론트엔드 무변경, 그래도 spec-verify는 전체 파이프라인). VERIFY: `uv run ruff check . && uv run ruff format --check . && uv run mypy && uv run pytest -q`.
- 테스트는 네트워크·실제 `data/`를 쓰지 않는다. `tests/test_catalog_build.py`의 `FakeClient` 패턴을 쓰고, 교정·정답표 입력은 tmp 경로의 작은 CSV·JSON으로 만든다.
- T7·T8의 실제 실행은 네트워크를 쓴다(교정 id 조회 2회, 새 아티스트 곡 조회, API 간격 3초). 실행 전 `df -h /` 500MB 이상. 캐시(`data/catalog-build/`)는 gitignore.

## 기존 테스트 변경

- T3: `tests/test_catalog_build.py`의 `FakeClient.lookup_tracks`가 `country` 인자를 받아야 하고(US 조회를 구분), `inputs` 픽스처가 빈 교정 CSV(`--overrides`)를 넘긴다.
  기본 경로(`data/catalog_stream_overrides.csv`)는 실제 파일이라 테스트가 쓰지 않는다.

## 수용 기준 → 태스크

| AC | 태스크 |
|---|---|
| AC-1 | T1 |
| AC-2 | T2 |
| AC-3 | T3 |
| AC-4 | T4 |
| AC-5 | T5 |
| AC-6 | T6 |
| AC-7 | T7, T8 |
| AC-8 | T9 |

## 태스크

### T1 교정 CSV를 읽어 `{chapter: id | None}`으로 돌려준다
- AC: AC-1
- 테스트: unit — tests/test_catalog_build.py::test_load_overrides_reads_ids_and_none, ::test_load_overrides_rejects_bad_files_with_the_row_number (parametrize: 열 다름·값 오류·중복)
- 수정 파일: src/setlister/catalog/build.py (`load_overrides`)
- 커밋: feat(catalog): read the human-reviewed stream overrides
- [x] RED (import 실패)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T2 한국 노래방 반주 표기(남자키·여자키·반주)를 다른 버전으로 거른다
- AC: AC-2
- 테스트: unit — tests/test_catalog_itunes.py::test_is_other_version_flags_versions_the_wanted_title_lacks (parametrize에 케이스 추가: 남자키·여자키·반주(앨범)·Karaoke 곡명)
- 수정 파일: src/setlister/catalog/itunes.py (`OTHER_VERSIONS`)
- 커밋: feat(catalog): reject korean karaoke backing tracks as other versions
- [x] RED (3 케이스 실패)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T3 빌드가 교정된 스트림 곡을 검색하지 않고 교정 id로 채운다
- AC: AC-3
- 테스트: unit — tests/test_catalog_build.py::test_main_applies_overrides_instead_of_searching_and_caches_them
- 수정 파일: src/setlister/catalog/build.py (`stream_tracks`, `main --overrides`, 교정 id 캐시 `overrides.json`)
- 커밋: feat(catalog): apply stream overrides in the catalog build
- [x] RED (--overrides 인자 없음)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T4 쓸 수 없는 교정(없는 chapter·없는 id·프리뷰 없음)은 카탈로그를 쓰지 않고 멈춘다
- AC: AC-4
- 테스트: unit — tests/test_catalog_build.py::test_main_stops_on_an_override_it_cannot_use (parametrize: 모르는 chapter·US·KR에 없는 id·프리뷰 없는 곡)
- 수정 파일: src/setlister/catalog/build.py (`stream_tracks`)
- 커밋: feat(catalog): stop the build on an override that cannot be used
- [x] RED (3 케이스 실패)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T5 챕터 목록에서 곡 챕터마다 카탈로그 곡 id·none·skip을 정답으로 돌려준다
- AC: AC-5
- 테스트: unit — tests/test_catalog_answers.py::test_answer_key_maps_song_chapters_to_catalog_ids, ::test_answer_key_refuses_a_resolved_song_that_is_not_in_the_catalog
- 수정 파일: src/setlister/catalog/answers.py (새: `AnswerRow`, `VideoChapters`, `answer_key`, `MASHUPS`), src/setlister/catalog/build.py (곡명 다듬기 헬퍼를 `stream_songs`와 공유)
- 커밋: feat(catalog): derive the 020 answer key from chapters and the catalog
- [x] RED (import 실패)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T6 정답표 CLI가 info.json·교정·캐시·카탈로그로 answers.csv를 쓴다
- AC: AC-6
- 테스트: unit — tests/test_catalog_answers.py::test_main_writes_the_answer_csv_from_cached_answers
- 수정 파일: src/setlister/catalog/answers.py (`main`, CSV 쓰기), src/setlister/catalog/build.py (`Manifest`·`Video`·`SongRules` 공개, `Video.videoId`)
- 커밋: feat(catalog): write the 020 answer key csv
- [x] RED (import 실패)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T7 교정 16건을 커밋하고 카탈로그를 다시 만든다
- AC: AC-7
- 테스트: 문서 — 실행 결과 확인(spec-verify에서 확인). 데이터 태스크라 RED 없음(`RED N/A (데이터)`).
- 수정 파일: data/catalog_stream_overrides.csv (새), data/catalog.csv, data/catalog.meta.json
- 커밋: feat(catalog): correct stream matches and rebuild the catalog
- [x] RED N/A (데이터)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T8 재빌드한 카탈로그로 020 정답표를 만든다
- AC: AC-7
- 테스트: 문서 — 실행 결과 확인(행 수·song_id 집합). RED 없음.
- 수정 파일: data/spike-017/answers.csv (새)
- 커밋: feat(spike): add the 020 answer key for videos A, B and D
- [x] RED N/A (데이터)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T9 문서를 코드·데이터와 맞춘다
- AC: AC-8
- 테스트: 문서 — 대조 확인(spec-verify에서 확인). RED 없음.
- 수정 파일: specs/019-reference-catalog/spec.md·contract.md, docs/contracts/domains/recognition.md, DESIGN.md, specs/README.md, README.md(실행 명령), specs/032-catalog-corrections/spec.md(실행 결과)
- 커밋: docs(catalog): record the stream corrections and the answer key
- [x] RED N/A (문서)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT
