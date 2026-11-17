---
id: "019"
title: 레퍼런스 카탈로그 (K-pop 400곡 + iTunes 프리뷰 임베딩 인덱스)
status: Done
milestone: M4
domains: [REC]
prd: [FR-15, NFR-04]
depends_on: ["017"]
---

# 019 레퍼런스 카탈로그

## 배경
곡 인식(020)은 "원곡이 카탈로그에 있는가"에 가장 크게 좌우된다(DESIGN.md 3장). 지금 카탈로그는 시드 30곡(`data/catalog_seed.csv`,
메타데이터만)이고, 원곡 오디오도 임베딩 인덱스도 없다. `pipeline/build_reference_db.py`는 사전 추출 특징(Da-TACOS) 전용이다.

사용자 결정(2026-11-14, ML 추천 수락 "추천대로 진행해"):
- 범위: **K-pop 차트 중심 300~500곡**으로 시작한다.
- 원곡 오디오 출처: **iTunes Search API의 30초 프리뷰**(무인증). Spotify는 새 앱에 preview_url을 막았고, YouTube 음원은 DESIGN.md 9장의 ToS 리스크가 있다.
- 보관 원칙: **임베딩과 메타데이터만 저장하고 오디오는 버린다**(DESIGN.md 10장 "원곡 오디오 미보관" 확정).
- 임베딩 모델(CoverHunter)은 020이 끼운다. 019는 교체 가능한 `FeatureExtractor` 자리에 기존 chroma 기준선을 써서 경로를 끝까지 잇는다.

실측(2026-11-16): Apple Music 한국 "인기곡" RSS(`rss.marketingtools.apple.com/api/v2/kr/music/most-played/100/songs.json`)는 100곡(K-Pop 82곡)을
준다. iTunes `search`는 `country=KR`에서 0건이고 `US`에서는 K-pop도 프리뷰와 함께 나온다. `lookup?id=…&country=KR`은 곡 id·아티스트 id 모두
동작하지만 아티스트 곡 목록에는 리믹스·스피드업·코멘터리 트랙이 섞인다. 017 스파이크 영상 A·B와 018 홀드아웃 D의 곡 챕터는 스트리머가
실제로 부른 곡 47개다(중복 제거 후).

## 사용자 스토리
- 스트리머로서 내가 자주 부르는 곡과 요즘 인기곡이 카탈로그에 있어야 곡명이 자동으로 채워질 수 있다. (FR-15)

## 요구사항
- R1. **출처와 순서.** 카탈로그는 아래 순서로 채우고 `TARGET_SIZE = 400`곡에서 멈춘다. 같은 곡은 처음 나온 출처로 한 번만 넣는다.
  (a) `stream` — 스파이크 매니페스트(`data/spike-017/manifest.json`)의 곡 챕터(각 영상 `rules.song_pattern`으로 `durations`·`durationsNotFound`의 키를 파싱한 아티스트·곡명),
  (b) `seed` — `data/catalog_seed.csv` 30곡, (c) `chart` — Apple Music KR 인기곡 100, (d) `artist` — (a)(b)(c)에 나온 아티스트 순서대로 KR 아티스트 곡 목록에서
  필터를 통과한 곡을 아티스트당 최대 `PER_ARTIST = 3`곡.
- R2. **곡 찾기.** (a)(b)는 iTunes `search`(`country=US`, `entity=song`)로 찾고, 결과 중 곡명 토큰이 겹치고(017 `plausible`과 같은 규칙) 다른 버전이 아닌 첫 곡을 쓴다.
  못 찾으면 메타의 `notFound`에 남긴다. 스트림 곡은 **교정 파일**(`data/catalog_stream_overrides.csv`)이 검색보다 앞선다 — [032](../032-catalog-corrections/spec.md). (c)(d)는 `lookup`(`country=KR`, 한 번에 id 최대 200개)으로 곡 정보를 받는다.
- R3. **다른 버전 거르기.** 곡명·앨범명에 다른 버전 표시(inst, instrumental, karaoke, mr, remix, sped up, slowed, live, acoustic ver., 커멘터리 `語る`·`commentary`, 노래방 반주 `남자키`·`여자키`·`반주`(032))가
  있는데 찾는 곡명에는 없으면 제외한다. 길이 60초 미만·프리뷰 없음도 제외한다.
- R4. **같은 곡 판정.** iTunes 곡 id가 같거나, 정규화 키(아티스트·곡명 casefold, 괄호·`feat.` 제거, 공백·구두점 제거)가 같으면 같은 곡이다.
- R5. **카탈로그 파일.** `data/catalog.csv`(커밋)의 열은 `song_id,title,artist,itunes_track_id,duration_seconds,origin`이다. `song_id`는 시드 곡이면 시드의 id(`s001` …),
  아니면 `it<itunes_track_id>`. 프리뷰 URL은 저장하지 않는다(인덱스를 만들 때 `lookup`으로 다시 받는다). `data/catalog.meta.json`(커밋)에 만든 날짜, 차트 갱신 시각,
  출처별 곡 수, `notFound`를 남긴다. 외부 응답 캐시는 `data/catalog-build/`(gitignore)에 두어 다시 돌릴 때 네트워크를 다시 쓰지 않는다.
- R6. **요청 예절.** 모든 요청의 User-Agent는 `setlister/0.1 (+https://github.com/daven-park/TrackSync)`이다(개인 정보를 넣지 않는다). iTunes API 요청 사이에
  `API_INTERVAL_SECONDS = 3.0`초를 둔다(분당 약 20회 제한). 프리뷰 오디오(CDN) 다운로드는 간격을 두지 않는다.
- R7. **DB 적재.** `python -m setlister.api.seed`는 `data/catalog.csv`를 읽어 `songs`(`song_id,title,artist`)에 merge한다. 스키마는 바뀌지 않는다.
- R8. **모델 이름.** `FeatureExtractor`는 `model: ClassVar[str]`(`이름@버전`)을 가진다. chroma 기준선은 `chroma@0`, 합성은 `synthetic@0`, 사전 추출 로더는 `precomputed@0`.
- R9. **인덱스.** `python -m setlister.pipeline.build_catalog_index`는 카탈로그 곡마다 프리뷰를 임시 디렉터리에 받아 ffmpeg로 22050Hz 모노 wav로 풀고, 추출기로
  임베딩해 `VectorStore`에 `song_id`로 넣은 뒤 **받은 파일과 wav를 즉시 지운다**. 결과는 `data/reference_index.{vectors.npy,ids.json,meta.json}`(gitignore).
  프리뷰 URL은 `lookup`(KR, KR에 없는 곡은 US)으로 받는다. meta에는 `model`, `dim`, `builtAt`, `count`, `missing`(프리뷰를 못 받은 song_id)을 쓴다. 같은 `model`의 인덱스가 이미 있으면 있는 id는 건너뛰고 이어서 만든다;
  `model`이 다르면 처음부터 만든다. 곡 하나의 실패(다운로드·디코드·추출)는 `missing`에 남기고 계속한다.
- R10. **문서.** DESIGN.md 9·10장에 보관 원칙 확정과 남은 법적 리스크(Apple 프리뷰 이용 조건, 서비스화 전 법률 검토)를, recognition.md에 카탈로그 절과 상태를,
  ERD `songs`에 데이터 출처를, PRD FR-15 행과 specs/README.md(019 Done, 다음 차례 020)를 갱신한다.

## 수용 기준

| ID | 수용 기준 (Given / When / Then) | 요구사항 | 티어 |
|---|---|---|---|
| AC-1 | Given 카탈로그 항목 목록, When `write_catalog` 뒤 `load_catalog`, Then 같은 값이 돌아오고 열 순서가 R5와 같으며, 열이 빠지거나 더 있으면 행 번호와 함께 `ValidationError`다 | R5 | unit |
| AC-2 | Given 곡명·앨범명 쌍, When `is_other_version(name, collection, wanted)`, Then inst·remix·sped up·live·`語る` 등은 찾는 곡명에 그 표시가 없을 때만 참이다 | R3 | unit |
| AC-3 | Given 표기가 다른 같은 곡(`Good Day`/`good day (feat. X)`, `BLACKPINK`/`blackpink`), When `song_key`, Then 같은 키이고 다른 곡은 다른 키다 | R4 | unit |
| AC-4 | Given 가짜 HTTP 전송(httpx `MockTransport`)이 RSS·lookup 응답을 줌, When `chart_track_ids`와 `lookup_tracks`(id 450개), Then 100개 id를 순서대로 돌려주고 lookup은 200·200·50개로 나눠 `country=KR`로 부르며 요청 사이에 주입한 sleep이 3.0초씩 불리고 UA가 R6과 같다 | R2, R6 | unit |
| AC-5 | Given 가짜 전송이 search 결과(다른 버전·짧은 곡·토큰 안 겹침·정상)를 줌, When `find_track(artist, title)`, Then `country=US`로 부르고 정상 곡을 고르며, 맞는 곡이 없으면 `None`이다 | R2, R3 | unit |
| AC-6 | Given 017 매니페스트 모양의 JSON(영상 2개, 곡 챕터·토크 챕터·불확실), When `stream_songs`, Then 곡 챕터만 (아티스트, 곡명)으로 영상·챕터 순서대로 돌려주고 같은 곡 반복은 한 번이다 | R1 | unit |
| AC-7 | Given 출처별로 찾은 곡(겹치는 곡·시드 곡·같은 아티스트 5곡 포함), When `assemble_catalog(..., target_size, per_artist)`, Then 순서·중복 제거·`song_id` 규칙·`origin`·아티스트당 상한·총 상한이 R1·R4·R5대로다 | R1, R4, R5 | unit |
| AC-8 | Given 가짜 iTunes 클라이언트와 tmp 경로, When 카탈로그 CLI `main`을 두 번 실행, Then `catalog.csv`·`catalog.meta.json`이 쓰이고(출처별 수·`notFound`), 두 번째 실행은 캐시만 써서 클라이언트를 부르지 않는다 | R1, R5 | unit |
| AC-9 | Given `FeatureExtractor` 구현 셋, Then `model`이 각각 `chroma@0`·`synthetic@0`·`precomputed@0`이고 형식이 `이름@버전`이다 | R8 | unit |
| AC-10 | Given 가짜 프리뷰 내려받기·디코드·추출기, When `build_catalog_index`, Then 곡마다 임베딩이 `song_id`로 들어가고, 실패한 곡은 `missing`에 있으며, 끝난 뒤 임시 디렉터리에 파일이 하나도 없다 | R9, NFR-04 | unit |
| AC-11 | Given 같은 모델로 만든 인덱스가 있음, When 다시 `build_catalog_index`, Then 있는 id는 내려받지 않고 새 id만 더하며; Given 다른 모델의 인덱스, Then 처음부터 다시 만든다. meta의 `model`·`dim`·`count`가 맞다 | R9 | unit |
| AC-12 | Given ffmpeg 호출을 바꾼 `subprocess.run`, When `decode_to_wav`, Then 22050Hz 모노 인자로 부르고 실패하면 stderr를 담은 `RuntimeError`다 | R9 | unit |
| AC-13 | Given tmp `catalog.csv`와 in-memory가 아닌 임시 DB, When `seed(path)`, Then `songs`에 그 곡들이 merge되고 두 번 실행해도 행 수가 같다 | R7 | unit |
| AC-14 | Given `catalog` 패키지, Then `setlister.api`·numpy·librosa를 import하지 않고, `api`·`ingest`·`db`는 `setlister.pipeline.build_catalog_index`를 import하지 않는다 (`test_architecture.py`) | R9 | unit |
| AC-15 | Given 실제 실행 뒤, Then `data/catalog.csv`가 300곡 이상 400곡 이하이고 출처별 수가 meta와 같으며, 로컬 인덱스 meta의 `count + len(missing)`이 카탈로그 곡 수와 같고 `data/`에 프리뷰 오디오 파일이 없다 | R1, R5, R9 | 문서 (spec-verify에서 확인) |
| AC-16 | Given 갱신된 문서, Then DESIGN.md 9·10장·recognition.md·ERD·PRD·specs/README.md·README(실행 명령)가 코드·데이터와 같다 | R10 | 문서 (spec-verify에서 확인) |

## 계약
[contract.md](contract.md). 도메인 계약: [recognition.md](../../docs/contracts/domains/recognition.md).

## 데이터 변경
DB 스키마 변경 없음. `songs`에 행이 늘어난다(`seed` 실행 시). 저장소에 `data/catalog.csv`, `data/catalog.meta.json`이 추가된다.
`data/catalog-build/`, `data/reference_index.*`는 gitignore.

## 범위 밖
- 임베딩 모델 교체(CoverHunter), `Recognizer`, 트랙 곡명 채우기, 신뢰도 표시 → 020.
- 인식 정확도 평가·라이브 클립 평가셋 → 021. 이 스펙은 chroma 기준선의 정확도를 재지 않는다.
- 차트 주기 갱신·자동 스케줄, 장르 확장(J-pop·발라드 별도 차트), FAISS/pgvector(400곡이면 numpy로 충분).
- 화면 변경 없음.

## 미결 사항
없음.

## 검증 기록
- 날짜: 2026-11-16. 커밋 범위: `92bd31a..3913877` (구현·수정·문서 17커밋 + 이 검증 커밋).
- 백엔드: ruff·format·mypy(53 파일) 통과. `pytest -m unit` 305 passed, `-m integration` 164 passed, 전체 `469 passed, 5 deselected`,
  `TOTAL 1852 0 288 0 100%` (`Required test coverage of 100% reached. Total coverage: 100.00%`). e2e(`-m e2e`) `5 passed`.
- 프론트엔드(무변경): lint 통과, typecheck 통과(새 체크아웃은 빌드 뒤에 통과 — 018 보고 참고), vitest `31 files, 210 passed`, 구문 566/566·분기 530/530·함수 161/161·라인 490/490, build 통과, Playwright `25 passed`.
- 수용 기준:

| AC | 테스트 | 결과 |
|---|---|---|
| AC-1 | test_catalog_file.py::test_catalog_round_trips_through_csv, ::test_load_catalog_rejects_wrong_columns_with_the_row_number[3], ::test_load_catalog_rejects_bad_values | 통과 |
| AC-2 | test_catalog_itunes.py::test_is_other_version_flags_versions_the_wanted_title_lacks[19] | 통과 |
| AC-3 | test_catalog_itunes.py::test_song_key_ignores_case_brackets_and_features[8] | 통과 |
| AC-4 | test_catalog_itunes.py::test_chart_track_ids_reads_the_kr_feed_in_order, ::test_lookup_tracks_batches_ids_and_waits_between_requests (+ country·오류 케이스) | 통과 |
| AC-5 | test_catalog_itunes.py::test_find_track_picks_the_first_usable_match_from_the_us_store, ::test_find_track_retries_without_brackets_and_returns_none | 통과 |
| AC-6 | test_catalog_build.py::test_stream_songs_parses_song_chapters_in_order_once | 통과 |
| AC-7 | test_catalog_build.py::test_assemble_catalog_dedupes_keeps_seed_ids_and_caps, ::test_assemble_catalog_stops_at_the_target_size | 통과 |
| AC-8 | test_catalog_build.py::test_main_writes_catalog_and_meta_then_reuses_the_cache (+ 실패 재개·목표 크기 정지) | 통과 |
| AC-9 | test_feature_models.py::test_every_feature_extractor_names_its_model | 통과 |
| AC-10 | test_build_catalog_index.py::test_build_catalog_index_embeds_each_preview_and_leaves_no_audio | 통과 |
| AC-11 | test_build_catalog_index.py::test_build_catalog_index_resumes_for_the_same_model_and_restarts_for_another (+ 중단 재개) | 통과 |
| AC-12 | test_build_catalog_index.py::test_decode_to_wav_calls_ffmpeg_and_reports_failures | 통과 |
| AC-13 | test_api_seed.py::test_seed_loads_catalog_into_database | 통과 |
| AC-14 | test_architecture.py::test_catalog_stays_free_of_ml_libraries_and_the_api, ::test_api_ingest_and_db_do_not_import_the_classifier_or_eval_modules | 통과 |
| AC-15 | `data/catalog.csv` 400행·`origin` 집계가 meta와 같음(stream 30·seed 30·chart 98·artist 242), 인덱스 meta `count 400 + missing 0 = 400`, `data/` 아래 m4a·wav 등 오디오 없음 | 확인 |
| AC-16 | DESIGN.md 9·10장·recognition.md·erd.md·prd.md·specs/README.md·README를 코드·데이터와 대조 | 확인 |

- 계약 대조: contract.md의 상수·시그니처가 코드와 같다. 실측에서 다른 점 넷은 계약을 먼저 고쳤다(`Found.seed`, 시드 중복 시 시드 id 유지, chart·artist 곡은 `usable(·, "")`로 거름, 프리뷰 lookup의 US 폴백).
  diff에 `Any`·`# type: ignore`·api 방향 import 없음. 코드·데이터·테스트에 이메일 등 개인 정보 없음, User-Agent는 `setlister/0.1 (+https://github.com/daven-park/TrackSync)`.
- 카탈로그(실행 결과): 400곡(`TARGET_SIZE`), 출처별 stream 30 · seed 30 · chart 98 · artist 242, `notFound` 14(모두 stream). 인덱스: `chroma@0`, dim 12, count 400, missing 0.
- 화면 확인: UI 변경 없음.
- 이후 변경(032, 2026-11-17): 스트림 곡 교정 16건과 반주 표기를 반영해 카탈로그를 다시 만들었다 — stream 41 · seed 30 · chart 97 · artist 232(400곡), `notFound` 4. 위 AC-15의 수치는 019 시점 기록이다.
