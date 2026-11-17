---
id: "032"
title: 카탈로그 매칭 교정과 020 정답표
status: Done
milestone: M4
domains: [REC]
prd: [FR-15]
depends_on: ["019"]
---

# 032 카탈로그 매칭 교정과 020 정답표

## 배경
020(임베딩 모델 비교)은 "스트리머가 부른 곡이 카탈로그에 제대로 들어 있는가"에 가장 크게 좌우된다. 019의 스트림 곡 찾기
(`catalog/build.py::main` → `ItunesClient.find_track`: 한국어 곡명으로 US 스토어를 검색해 **첫 적격 결과**)를 EDA로 점검한 결과(2026-11-17) 두 가지가 틀렸다.

1. **잘못 맞춘 곡 5곡**: `조유리 - 이제 안녕!` → Jaurim "슬픔이여 이제 안녕"(다른 곡), `Vaundy - 踊り子 (무희)` → TSUBAKIYA QUARTET(다른 녹음),
   `HoneyWorks - 可愛くてごめん` → アーリャ 커버, `버스커 버스커 - 벚꽃엔딩` → 노래방 반주 앨범의 "벚꽃엔딩 (G 남자키)",
   `박재범 - 몸매 (Feat. Crush)` → Jay Park "All I Wanna Do"(다른 곡, iTunes에 원곡 없음).
2. **못 찾은 곡 11곡**: 스토어(US)의 곡명이 영어 번역이라(`Propose`, `Karaoke`, `Night Flower`, `look at me` …) 한국어·일본어 곡명 검색이 0건이다.
   `catalog.meta.json`의 `notFound` 14곡 중 이 11곡은 사실 iTunes에 있다.

또 `itunes.py::OTHER_VERSIONS`가 한국 노래방 반주 앨범 표기(`남자키`·`여자키`·`반주`)를 몰라 1번의 벚꽃엔딩 반주곡이 통과했다.
020의 정답표도 없다: 곡 챕터(`data/spike-017/audio/*.info.json`, gitignore)에서 어느 구간이 카탈로그의 어느 곡인지는 사람 머릿속에만 있다.

사용자 결정(2026-11-17): 아래 교정표를 승인했다. 자동 매칭을 고치려 하지 않고 **사람이 확인한 교정 파일**을 빌드에 적용한다
(스트림 곡은 47개뿐이고, 한 번 확인하면 다시 빌드해도 같은 결과가 나와야 한다).

## 사용자 스토리
- 모델을 비교하는 개발자로서 카탈로그의 스트림 곡 참조가 정확하고, 어느 챕터가 어느 곡이어야 하는지 정답표가 있어 인식 정확도를 잴 수 있어야 한다. (FR-15)

## 요구사항
- R1. **교정 파일.** `data/catalog_stream_overrides.csv`(커밋)의 열은 `chapter,itunes_track_id,note`다. `chapter`는 스트림 곡 키(`f"{artist} - {title}"`,
  `stream_songs`가 만든 것 그대로), `itunes_track_id`는 iTunes 곡 id 또는 `none`(iTunes에 없음), `note`는 사람이 읽는 메모다.
  `load_overrides(path)`는 `{chapter: id | None}`을 돌려준다. 열이 다르거나, 값이 정수·`none`이 아니거나, 같은 `chapter`가 두 번이면 행 번호가 든 `ValueError`다.
- R2. **적용.** `catalog.build.main`은 교정이 있는 스트림 곡에 `find_track` 검색을 하지 **않고** 교정의 id로 곡 정보를 받아 쓴다(`none`이면 못 찾은 곡).
  id 조회는 `lookup`(`country=US` 먼저, 안 나온 id는 `KR`)이고, 결과는 `data/catalog-build/overrides.json`에 캐시한다(다시 돌릴 때 네트워크 없음).
  교정된 곡은 사람이 확인했으므로 `usable` 거름은 적용하지 않는다(프리뷰 유무만 확인). 교정이 있는 곡이 검색 캐시(`stream.json`)에 있어도 교정이 이긴다.
- R3. **교정 오류는 멈춘다.** 교정의 `chapter`가 스트림 곡에 없거나(오타·낡은 키), id가 US·KR 스토어 어디에도 없거나, 프리뷰가 없으면 `ValueError`로 끝낸다.
  카탈로그 파일은 쓰지 않는다. 추측해서 다른 곡을 넣지 않는다.
- R4. **반주 표기.** `OTHER_VERSIONS`에 `남자키`·`여자키`·`반주`를 더한다(한글이라 단어 경계 없이 부분 일치). `MR`·`karaoke`는 이미 있다. `Karaoke`가 곡명인 곡(장범준)은
  찾는 곡명에 같은 표시가 있으면 다른 버전이 아니라는 기존 규칙(`wanted`)을 그대로 따른다 — 이 곡은 R1 교정으로 넣는다.
- R5. **정답표.** `data/spike-017/answers.csv`(커밋)는 영상 A·B·D의 **곡 챕터**(매니페스트 `rules.song_pattern`에 맞는 챕터, `stream_songs`와 같은 기준)마다 한 행이다.
  열은 `video_id,start,end,chapter,song_id`이고 `start`·`end`는 챕터 시작·끝(초, `info.json`의 `chapters`), `chapter`는 챕터 제목 그대로다.
  `song_id`는 그 곡의 카탈로그 `song_id`, 카탈로그에 없으면 `none`, 채점에서 뺄 챕터는 `skip`이다. 같은 곡의 다른 표기·키 변주·오타 챕터는 같은 `song_id`다
  (`song_key`로 묶는다 — `걘?아니야 Pt.2`와 `걘 아니야 Pt.2`는 같은 키다). 곡명에 아티스트가 없는 챕터(`아기 상어` 등)는 곡 챕터가 아니므로 행이 없다.
  `skip`은 두 곡을 섞은 매시업 챕터 하나(`All I Wanna Do × Click Me(Remix ver.)`)다.
- R6. **정답표 생성.** `python -m setlister.catalog.answers`가 매니페스트·`info.json`(챕터 시작·끝의 출처, 매니페스트에는 제목과 곡 길이뿐이다)·스트림 곡 해석 결과(R2)·`data/catalog.csv`로
  정답표를 만든다. 챕터 → 곡 해석은 빌드와 같은 코드(교정 포함)를 쓰고 캐시가 다 있으면 네트워크를 쓰지 않는다.
  해석된 곡이 카탈로그에 없으면 `ValueError`(조용히 `none`으로 두지 않는다).
- R7. **재빌드.** 교정 16건(id 15·`none` 1)을 담아 `data/catalog.csv`·`catalog.meta.json`을 다시 만든다(`TARGET_SIZE = 400` 그대로, 차트·아티스트 캐시는 재사용. 새 스트림 아티스트의 곡 목록 조회만 네트워크를 쓴다).
  교정으로 스트림 곡이 늘어 밀려난 곡과 새로 들어온 곡을 이 스펙에 기록한다. 정답표도 이 카탈로그 기준으로 다시 만든다.
- R8. **문서.** 019 spec·contract(곡 찾기·반주 표기 변화), recognition.md, DESIGN.md 10장 카탈로그 줄, specs/README.md(032 행, 다음 차례 033)를 갱신한다.

### 교정표 (사용자 승인, 2026-11-17)

잘못 맞춘 곡 → 올바른 곡

| 스트림 곡 키 | 정답 iTunes 곡 (US 스토어) | id | 지금까지 |
|---|---|---|---|
| 조유리 - 이제 안녕! | JO YURI "Farewell for now!" | 1825834582 | Jaurim "슬픔이여 이제 안녕" (다른 곡) |
| Vaundy - 踊り子 (무희) | VAUNDY "odoriko" | 1714599984 | TSUBAKIYA QUARTET (다른 녹음) |
| HoneyWorks - 可愛くてごめん(귀여워서 미안해) | HoneyWorks "Kawaikute Gomen (feat. Chuutan (CV: Saori Hayami))" | 1653728090 | アーリャ 커버 |
| 버스커 버스커 - 벚꽃엔딩 | Busker Busker "Cherry Blossom Ending" (앨범 Busker Busker 1st) | 1570572282 | 노래방 반주 앨범의 "벚꽃엔딩 (G 남자키)" |
| 박재범 - 몸매 (Feat. Crush) | 없음(`none`) | — | Jay Park "All I Wanna Do" (다른 곡) |

못 찾던 곡 → 찾은 곡

| 스트림 곡 키 | iTunes 곡 | id |
|---|---|---|
| YENA (최예나) - 캐치 캐치 | "Catch Catch" | 1882581639 |
| 이무진 - 에피소드 | "Episode" | 1786321555 |
| 이무진 - 청혼하지 않을 이유를 못 찾았어 | "Propose" | 1786322516 |
| 장범준 - 노래방에서 | "Karaoke" | 1457171018 |
| 원슈타인 - 적외선 카메라 | "Infrared Camera" | 1604558002 |
| 안예은 - 야화 | "Night Flower" | 1583507498 |
| Leina - うたたね(선잠) | "utatane" (tulip EP, 181초) | 1709280376 |
| 죠지 - 바라봐줘요 | "look at me" | 1560974121 |
| 한로로 - 0+0 | "0+0" | 1828393595 |
| 윤종신, 성시경 - 내일 할 일 | "내일 할 일" | 1754929406 |
| 버스커 버스커 - 여수 밤바다 | "Yeosu Night Sea" | 1570572212 |

계속 못 찾는 곡(`notFound`): 박재범 몸매(`none` 교정), 솔리드 이밤의 끝을 잡고, 빈지노 Aqua Man, 박화요비 이런밤.

## 수용 기준

| ID | 수용 기준 (Given / When / Then) | 요구사항 | 티어 |
|---|---|---|---|
| AC-1 | Given 교정 CSV(정수 id 행·`none` 행·쉼표가 든 `chapter`), When `load_overrides`, Then `{chapter: id \| None}`이다. Given 열이 다름·정수도 `none`도 아닌 값·중복 `chapter`, Then 행 번호가 든 `ValueError`다 | R1 | unit |
| AC-2 | Given 곡명·앨범명 쌍, When `is_other_version`, Then `남자키`·`여자키`·`반주`는 찾는 곡명에 없을 때만 참이고(`벚꽃엔딩 (G 남자키)`, 앨범 `엘프반주곡`), 곡명이 `Karaoke`이고 찾는 곡명도 `Karaoke`면 거짓이다 | R4 | unit |
| AC-3 | Given 가짜 iTunes 클라이언트와 교정 CSV(다른 곡 id로 교체 1건·`none` 1건), When `main`을 두 번 실행, Then 교정된 곡은 `find_track`을 부르지 않고 교정 id 곡이 카탈로그에 들어가며, `none` 곡은 `notFound`에 남고, id는 `country=US`로 먼저 조회하고 US에 없는 id만 `KR`로 조회하며, 두 번째 실행은 클라이언트를 부르지 않는다 | R2 | unit |
| AC-4 | Given 스트림 곡에 없는 `chapter`의 교정, 또는 US·KR 어디에도 없는 id, 또는 프리뷰 없는 곡, When `main`, Then `ValueError`이고 `catalog.csv`가 쓰이지 않는다 | R3 | unit |
| AC-5 | Given 챕터 목록(곡·토크·같은 곡의 키 변주·오타 챕터·곡명만 있는 챕터)과 스트림 곡 해석 결과와 카탈로그, When `answer_key`, Then 곡 챕터만 챕터 순서대로 행이 되고 `song_id`는 카탈로그의 것·미해석은 `none`·매시업은 `skip`이며 같은 곡의 표기·오타 챕터는 같은 `song_id`다. Given 해석된 곡이 카탈로그에 없음, Then `ValueError`다 | R5, R6 | unit |
| AC-6 | Given tmp 매니페스트·`info.json`·캐시·교정·카탈로그와 가짜 클라이언트, When 정답표 CLI `main`, Then `answers.csv`가 R5의 열 순서로 쓰이고 캐시가 다 있으면 클라이언트를 부르지 않는다 | R5, R6 | unit |
| AC-7 | Given 실제 재빌드 뒤, Then 교정 15건의 id가 모두 카탈로그에 있고(`none` 1건 제외) 잘못 맞춘 곡의 옛 곡 4개(슬픔이여 이제 안녕·TSUBAKIYA 踊り子·アーリャ 可愛くてごめん·벚꽃엔딩 G 남자키)가 없으며(다섯째 Jay Park "All I Wanna Do"는 매시업 챕터의 검색 결과로 남는다), `catalog.csv`가 400곡이고 meta의 출처별 수와 `notFound`(4곡)가 맞고, `answers.csv`의 행이 영상 A·B·D 곡 챕터 수와 같으며 모든 `song_id`가 카탈로그에 있거나 `none`·`skip`이다 | R5, R7 | 문서 (spec-verify에서 확인) |
| AC-8 | Given 갱신된 문서, Then 019 spec·contract·recognition.md·DESIGN.md·specs/README.md가 코드·데이터와 같다 | R8 | 문서 (spec-verify에서 확인) |

## 계약
[contract.md](contract.md). 도메인 계약: [recognition.md](../../docs/contracts/domains/recognition.md).

## 데이터 변경
DB 스키마 변경 없음. 저장소에 `data/catalog_stream_overrides.csv`, `data/spike-017/answers.csv`가 추가되고 `data/catalog.csv`·`catalog.meta.json`이 바뀐다.
`data/catalog-build/overrides.json`은 gitignore(`data/catalog-build/`)에 이미 포함된다.

## 범위 밖
- 임베딩 모델 비교(Discogs-VINet·CQTNet vs `chroma@0`)와 정답표를 읽는 평가 코드 → 033(020 임베딩 비교).
- 스트림 곡을 자동으로 더 잘 찾는 검색 개선(번역 곡명 매칭 등): 곡이 47개뿐이라 교정 파일로 충분하다.
- 매시업 `All I Wanna Do × Click Me`의 카탈로그 항목(검색 결과 그대로 둔다. 채점에서만 뺀다).
- 곡명에 아티스트가 없는 챕터(`아기 상어`·`아빠와 크레파스`)의 정답.
- 화면 변경 없음.

## 실행 결과 (T7·T8, 2026-11-17)

- 카탈로그 400곡: stream 41 · seed 30 · chart 97 · artist 232 (019 시점 30·30·98·242). `notFound` 4곡: 박화요비 이런밤, 솔리드 이밤의 끝을 잡고, 박재범 몸매, 빈지노 Aqua Man.
- 바뀐 곡 76곡(들어온 76 = 나간 76). 나간 곡: 잘못 맞춘 스트림 곡 4(위 AC-7), 그 아티스트(자우림·アーリャ·TSUBAKIYA QUARTET)의 아티스트 확장 곡 9,
  그리고 **스트림 곡이 늘어 새 아티스트(YENA·이무진·조유리·장범준 등)의 곡이 앞서 들어오면서 밀려난 아티스트 확장 곡 63**(TWICE·세븐틴·Stray Kids·i-dle·ITZY·레드벨벳·EXO·소녀시대·BIGBANG·아이브·르세라핌·NCT DREAM·에이티즈·지민·투모로우바이투게더·태연 등의 곡과 피처링 곡).
  들어온 곡: 교정된 스트림 곡 14(`0+0`은 chart에서 stream으로 출처만 바뀜), 새 스트림 아티스트의 확장 곡 62.
- 아티스트 확장에 섞인 커버 곡: HoneyWorks의 `Kawaikutegomen … [Cover]` 8곡이 들어왔다(아티스트 id별 3곡 상한이 커버한 사람마다 따로 적용된다). `cover` 표기 거르기는 이 스펙 범위 밖이라 백로그에 올렸다(specs/README.md).
- 정답표 53행: 영상 A 22 · B 9 · D 22. `song_id` 46(카탈로그 곡 40개) · `none` 6 · `skip` 1. `none`은 솔리드(1)·박화요비(2)·빈지노(1)·박재범 몸매(2: 영상 B·D).
  곡명에 아티스트가 없는 챕터(영상 D의 `아기 상어 (발라드 ver.)`·`아빠와 크레파스 (발라드 ver.)`·앙코르 `아기 상어`)는 행이 없다.

## 미결 사항
없음.

## 검증 기록
- 날짜: 2026-11-17. 커밋 범위: `3634899..5d3852d` (구현·데이터·문서 9커밋 + 계약 수정 1커밋 + 이 검증 커밋).
- 백엔드: ruff·format·mypy(54 파일) 통과. `pytest -m unit` 328 passed, `-m integration` 170 passed, 전체 `498 passed, 5 deselected`,
  `TOTAL 1991 0 328 0 100%` (`Required test coverage of 100% reached. Total coverage: 100.00%`). e2e(`-m e2e`) `5 passed`.
- 프론트엔드(무변경, `pnpm install --frozen-lockfile` 뒤): lint 통과, typecheck는 새 체크아웃이라 빌드 전에는 `layout.tsx LayoutProps` 오류, 빌드 뒤 통과(018·019 보고와 같음),
  vitest `36 files, 227 passed`, 구문 603/603·분기 545/545·함수 173/173·라인 521/521, build 통과.
  **Playwright e2e는 돌리지 못했다**: 3000 포트를 도커 컨테이너 `setlister-frontend`(내가 띄우지 않음)가 쓰고 있어 `reuseExistingServer`가 그것을 재사용하게 되므로 껐다. 이 스펙은 프론트엔드를 바꾸지 않았다.
- 수용 기준:

| AC | 테스트 | 결과 |
|---|---|---|
| AC-1 | test_catalog_build.py::test_load_overrides_reads_ids_and_none, ::test_load_overrides_rejects_bad_files_with_the_row_number[4] | 통과 |
| AC-2 | test_catalog_itunes.py::test_is_other_version_flags_versions_the_wanted_title_lacks[male-key-backing-track·female-key-backing-track·accompaniment-album·wanted-has-the-key-mark·a-song-named-karaoke] | 통과 |
| AC-3 | test_catalog_build.py::test_main_applies_overrides_instead_of_searching_and_caches_them | 통과 |
| AC-4 | test_catalog_build.py::test_main_stops_on_an_override_it_cannot_use[3] | 통과 |
| AC-5 | test_catalog_answers.py::test_answer_key_maps_song_chapters_to_catalog_ids, ::test_answer_key_refuses_a_chapter_it_cannot_map[2] | 통과 |
| AC-6 | test_catalog_answers.py::test_main_writes_the_answer_csv_from_cached_answers | 통과 |
| AC-7 | 스크립트 대조: 교정 16행(id 15 전부 `catalog.csv`에 있음·`none` 1), 옛 곡 4개 없음, 400곡·출처별 수가 meta와 같음(41·30·97·232)·`notFound` 4, `answers.csv` 53행(A 22·B 9·D 22)의 모든 `song_id`가 카탈로그에 있거나 `none`·`skip` | 확인 |
| AC-8 | 019 spec·contract, recognition.md, DESIGN.md, README.md, specs/README.md를 코드·데이터와 대조 | 확인 |

- 계약 대조: contract.md의 상수·시그니처(`load_overrides`·`stream_tracks`·`answer_key`·`main` 인자·파일 열)가 코드와 같다. 코드에서 `Manifest`·`Video`·`SongRules`가 공개 이름이 되고 `Video.videoId`가 생겼다(계약의 `answers.main`이 매니페스트를 읽는 데 필요, tasks.md T6에 기록).
  diff에 `Any`·`# type: ignore`·`setlister.api` import 없음. 교정 id 조회 순서(US 먼저, 없으면 KR)와 `ValueError` 조건은 계약과 같다.
- 화면 확인: UI 변경 없음.
- 범위 밖 발견: 아티스트 확장에 `[Cover]` 커버 곡이 섞인다(HoneyWorks 8곡) — 백로그에 올림. 로컬 임베딩 인덱스(`data/reference_index.*`, gitignore)는 이 카탈로그 기준이 아니므로 `build_catalog_index`를 다시 돌려야 한다.
