# 019 태스크

규칙: 태스크 하나 = 한 문장 동작 하나 = 테스트 함수 1~2개 = 소스 파일 1~2개 = 커밋 하나
(CONTRIBUTING.md 5.1). 모든 수용 기준은 아래 표에서 태스크 하나 이상에 연결돼야 한다.

공통
- 백엔드만 바뀐다(프론트엔드 무변경, 그래도 spec-verify는 전체 파이프라인). VERIFY: `uv run ruff check . && uv run ruff format --check . && uv run mypy && uv run pytest -q`.
- 테스트는 네트워크·ffmpeg·실제 `data/`를 쓰지 않는다. HTTP는 `httpx.MockTransport`, sleep은 주입한 리스트 append, ffmpeg는 `subprocess.run` monkeypatch,
  프리뷰·디코드·추출은 가짜 함수. iTunes 응답 픽스처는 테스트 파일 안의 작은 dict로 만든다(실제 응답을 저장해 커밋하지 않는다).
- `catalog/`는 numpy·librosa·`setlister.api`를 import하지 않는다(T13 가드). httpx는 이미 의존성이다.
- 외부 요청 User-Agent에 이메일 등 개인 정보를 넣지 않는다(contract의 `USER_AGENT`).
- 실제 실행(T12)은 네트워크를 쓴다: 카탈로그 약 10분(API 간격 3초), 인덱스 약 10분(프리뷰 400개 + chroma). 둘 다 캐시·이어가기가 되므로 10분 제한에 걸리면 같은 명령을
  다시 돌린다. 실행 전 `df -h /` 500MB 이상.

## 기존 테스트 변경

- T11: `tests/test_api_seed.py`는 `DEFAULT_CATALOG`가 `data/catalog.csv`(6열)로 바뀌므로 tmp CSV를 6열로 쓴다. `tests/test_seed_catalog.py`(`load_seed_catalog`, 3열)는 그대로 둔다 — 시드 CSV는 카탈로그 빌드 입력으로 남는다.
- T8: 추출기 테스트가 클래스 속성을 검사하지 않으면 변경 없음.

## 수용 기준 → 태스크

| AC | 태스크 |
|---|---|
| AC-1 | T1 |
| AC-2 | T2 |
| AC-3 | T2 |
| AC-4 | T3 |
| AC-5 | T4 |
| AC-6 | T5 |
| AC-7 | T6 |
| AC-8 | T7 |
| AC-9 | T8 |
| AC-10 | T9 |
| AC-11 | T10 |
| AC-12 | T9 |
| AC-13 | T11 |
| AC-14 | T13 |
| AC-15 | T12 |
| AC-16 | T14 |

## 태스크

### T1 카탈로그 항목을 6열 CSV로 쓰고 다시 읽는다
- AC: AC-1
- 테스트: unit — tests/test_catalog_file.py::test_catalog_round_trips_through_csv, ::test_load_catalog_rejects_wrong_columns_with_the_row_number
- 수정 파일: src/setlister/catalog/models.py (`CatalogOrigin`, `CatalogEntry`, `ItunesTrack`), src/setlister/catalog/seed_catalog.py (`CATALOG_COLUMNS`, `load_catalog`, `write_catalog`)
- 커밋: feat(catalog): read and write the reference catalog file
- [x] RED (import 실패)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T2 다른 버전 트랙을 가려내고 같은 곡을 같은 키로 묶는다
- AC: AC-2, AC-3
- 테스트: unit — tests/test_catalog_itunes.py::test_is_other_version_flags_versions_the_wanted_title_lacks (parametrize), ::test_song_key_ignores_case_brackets_and_features (parametrize)
- 수정 파일: src/setlister/catalog/itunes.py (새 파일: 상수, `is_other_version`, `song_key`, `usable`)
- 커밋: feat(catalog): recognize other versions and duplicate songs
- [x] RED (import 실패)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T3 iTunes 클라이언트가 차트 id를 읽고 곡 정보를 200개씩 조회한다
- AC: AC-4
- 테스트: unit — tests/test_catalog_itunes.py::test_chart_track_ids_reads_the_kr_feed_in_order, ::test_lookup_tracks_batches_ids_and_waits_between_requests (UA 헤더·`country=KR`·sleep 3.0 단언)
- 수정 파일: src/setlister/catalog/itunes.py (`ItunesError`, `ItunesClient.__init__`·`_get`·`chart_track_ids`·`lookup_tracks`·`artist_tracks`, `default_client`)
- 커밋: feat(catalog): read the Apple Music KR chart and look up tracks
- 메모: HTTP 4xx/5xx·JSON 아님 → `ItunesError` 분기를 같은 테스트 파일에서 한 케이스로 덮는다(커버리지 100%).
- [x] RED (import 실패)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T4 아티스트·곡명으로 미국 스토어를 검색해 쓸 수 있는 원곡을 고른다
- AC: AC-5
- 테스트: unit — tests/test_catalog_itunes.py::test_find_track_picks_the_first_usable_match_from_the_us_store, ::test_find_track_retries_without_brackets_and_returns_none
- 수정 파일: src/setlister/catalog/itunes.py (`find_track`)
- 커밋: feat(catalog): find an original recording by artist and title
- [x] RED (find_track 없음)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T5 스파이크 매니페스트에서 스트리머가 부른 곡을 뽑는다
- AC: AC-6
- 테스트: unit — tests/test_catalog_build.py::test_stream_songs_parses_song_chapters_in_order_once
- 수정 파일: src/setlister/catalog/build.py (새 파일: `stream_songs`)
- 커밋: feat(catalog): list the songs streamers sang in the spike videos
- [x] RED (import 실패)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T6 찾은 곡들을 순서·중복·상한 규칙으로 카탈로그 항목으로 만든다
- AC: AC-7
- 테스트: unit — tests/test_catalog_build.py::test_assemble_catalog_dedupes_keeps_seed_ids_and_caps (parametrize 불필요; 한 시나리오에 R1·R4·R5 전부), ::test_assemble_catalog_stops_at_the_target_size
- 수정 파일: src/setlister/catalog/build.py (`TARGET_SIZE`, `PER_ARTIST`, `Found`, `assemble_catalog`)
- 커밋: feat(catalog): assemble the catalog from its sources
- [x] RED (import 실패)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T7 카탈로그 CLI가 출처를 모아 파일과 메타를 쓰고 다시 돌면 캐시를 쓴다
- AC: AC-8
- 테스트: unit — tests/test_catalog_build.py::test_main_writes_catalog_and_meta_then_reuses_the_cache (가짜 `ItunesClient` 하위 클래스가 호출 수를 센다)
- 수정 파일: src/setlister/catalog/build.py (`main`, 캐시 읽기·쓰기)
- 커밋: feat(catalog): build data/catalog.csv from the chart, streams and seeds
- 메모: `if __name__ == "__main__": main()`은 커버리지 제외 줄이다(pyproject). 조회 실패(`ItunesError`)는 캐시에 쓰지 않고 예외를 그대로 올린다 — 이 분기도 한 단언으로 덮는다.
- [x] RED (main import 실패)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T8 모든 특징 추출기가 이름@버전 모델 이름을 가진다
- AC: AC-9
- 테스트: unit — tests/test_feature_models.py::test_every_feature_extractor_names_its_model
- 수정 파일: src/setlister/features/base.py (`model: ClassVar[str]`), src/setlister/features/chroma.py, synthetic.py, datacos_loader.py (세 줄 — 파일 수 원칙을 넘지만 같은 한 줄 속성이라 한 태스크)
- 커밋: feat(features): name every feature extractor's model
- [x] RED (AttributeError: model 없음)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T9 인덱스 빌더가 프리뷰를 받아 임베딩하고 오디오를 바로 지운다
- AC: AC-10, AC-12
- 테스트: unit — tests/test_build_catalog_index.py::test_build_catalog_index_embeds_each_preview_and_leaves_no_audio, ::test_decode_to_wav_calls_ffmpeg_and_reports_failures
- 수정 파일: src/setlister/pipeline/build_catalog_index.py (새 파일: `decode_to_wav`, `download`, `IndexMeta`, `build_catalog_index` 첫 실행 경로)
- 커밋: feat(pipeline): build the reference index from catalog previews
- 메모: "오디오가 남지 않음"은 `work_dir=tmp_path/"work"`를 넘기고 끝난 뒤 `list(work_dir.rglob("*")) == []`로 단언한다. 가짜 fetch는 파일을 실제로 쓴다.
- [x] RED (import 실패)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T10 같은 모델의 인덱스는 이어서 만들고 다른 모델이면 새로 만든다
- AC: AC-11
- 테스트: unit — tests/test_build_catalog_index.py::test_build_catalog_index_resumes_for_the_same_model_and_restarts_for_another
- 수정 파일: src/setlister/pipeline/build_catalog_index.py (이어가기, 25곡마다 저장, `main`)
- 커밋: feat(pipeline): resume the reference index build
- 메모: `main`은 가짜 client·http를 주입해 같은 파일에서 한 테스트로 덮는다(필요하면 테스트 함수 하나 더).
- [x] RED (main import 실패)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T10a 인덱스 빌더는 KR 스토어에 없는 곡의 프리뷰를 US 스토어에서 찾는다 (T12 실행에서 발견한 API 차이)
- AC: AC-11
- 테스트: unit — tests/test_catalog_itunes.py::test_lookup_tracks_uses_the_given_country, tests/test_build_catalog_index.py::test_main_looks_up_previews_downloads_them_and_builds_the_index (US 폴백 단언 추가)
- 수정 파일: src/setlister/catalog/itunes.py (`lookup_tracks(country=)`), src/setlister/pipeline/build_catalog_index.py
- 커밋: fix(pipeline): look up previews of US-store songs in the US store
- 메모: 실측으로 stream·seed 곡 중 11곡이 KR lookup에 없었다. 계약·스펙을 먼저 고쳤다(docs 커밋).
- [x] RED (country 인자·US 폴백 없음)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T11 시드 CLI가 카탈로그 파일을 songs에 적재한다
- AC: AC-13
- 테스트: unit — tests/test_api_seed.py::test_seed_loads_catalog_into_database (변경: 6열 CSV, 두 번 실행해도 행 수 같음)
- 수정 파일: src/setlister/api/seed.py
- 커밋: feat(api): seed songs from the reference catalog
- [x] RED (ValidationError: 6열 CSV를 옛 로더가 거절)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T12 실제 카탈로그와 로컬 인덱스를 만든다
- AC: AC-15
- 테스트: 없음 (데이터 태스크)
- 수정 파일: data/catalog.csv, data/catalog.meta.json, .gitignore (`data/catalog-build/`, `data/reference_index.*`)
- 커밋: feat(catalog): build the 400-song K-pop reference catalog
- 메모: `uv run python -m setlister.catalog.build` → 곡 수·출처별 수 확인(300 미만이면 원인을 보고서에 적고 `PER_ARTIST`를 올리지 말고 멈춘다) →
  `uv run python -m setlister.pipeline.build_catalog_index` → meta의 `count + len(missing)` = 카탈로그 곡 수, `find data -name "*.m4a" -o -name "*.wav"`에 프리뷰가 없음 확인.
  인덱스 파일은 커밋하지 않는다.
- [x] RED N/A (데이터 태스크)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T13 카탈로그 패키지와 인덱스 빌더가 계층 규칙을 지킨다
- AC: AC-14
- 테스트: unit — tests/test_architecture.py::test_catalog_stays_free_of_ml_libraries_and_the_api, ::test_api_ingest_and_db_do_not_import_the_classifier_or_eval_modules (기존; `setlister.pipeline` 접두가 이미 덮는지 확인만)
  - 유형: 확인 테스트 — T1~T10이 규칙을 지켰다면 처음부터 통과. 가드가 실제로 잡는지 임시로 `catalog/build.py`에 `import numpy`를 넣어 실패를 확인하고 되돌린다.
- 수정 파일: 없음 (테스트만)
- 커밋: test(architecture): keep the catalog package free of ML libraries and the API
- [x] RED N/A (확인 테스트; catalog/build.py에 임시 import numpy·catalog/itunes.py에 import setlister.api를 넣어 가드가 잡는 것을 확인하고 되돌림)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T14 설계·계약·ERD·README에 카탈로그와 보관 원칙을 적는다
- AC: AC-16
- 테스트: 없음 (문서)
- 수정 파일: DESIGN.md (9·10장), docs/contracts/domains/recognition.md (상태, "레퍼런스 카탈로그" 절: 출처·크기·파일·명령·보관 원칙, ML 보류 표 019 완료), docs/erd.md (`songs` 데이터 출처), docs/prd.md (FR-15 행), README.md (실행·파일 목록), specs/README.md (019 Done, 다음 차례 020)
- 커밋: docs(design): record the reference catalog and the no-audio rule
- [x] RED N/A (문서 태스크)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT
