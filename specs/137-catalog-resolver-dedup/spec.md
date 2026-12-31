---
id: "137"
title: 비교 목록 도구 — 셋리스트 해석기(가수 확인·한국 상점 이름)와 중복 곡 검사
status: Done
milestone: Post-MVP
domains: [REC]
prd: [FR-15]
depends_on: ["127", "129"]
---

# 137 — 셋리스트 해석기와 중복 곡 검사

곡 목록 확장(137~140)의 첫 단계. 129 때 저장소 밖 임시 스크립트(`recheck2.py`)로 한 해석 방법을 저장소 도구(`recognition/history.py resolve`)로 옮기고,
목록을 만들 때 같은 곡이 두 번 들어가지 않게 한다. 근거는 노션 "Dev 곡명 추천 실전 점검" 12·13절.

## 배경

- `catalog/resolve.py` `candidates`는 `"왼쪽 - 오른쪽"` 줄에서 왼쪽만으로도 제목 검색을 한다(`("", left)`). "가수 - 제목" 형식 셋리스트에서 가수 이름을 제목으로 찾아
  엉뚱한 곡이 들어갔다(예: "10cm - 사랑은 은하수 다방에서" → June의 곡 "10cm"). 127에서 넣은 71곡 중 67곡이 가수 확인 없이 들어갔다.
- 가수 확인은 미국 상점 이름으로만 한다. 미국 상점은 가수명을 영어로 주어(이문세 → Lee Moon Sae) 한국어 셋리스트와 맞지 않는다.
  같은 곡 번호를 한국 상점에서 조회하면 한국어 이름이 나온다(`ItunesClient.lookup_tracks(ids, country="KR")`).
- 목록에 저장하는 곡명도 미국 상점 영어 이름이라 화면에 "Bumble Bee"(땡벌)처럼 보였다.
- 번들 빌더(`recognition/extend.py build_bundle`)는 **iTunes 곡 번호만** 보고 중복을 거른다. 같은 곡이 다른 번호(앨범·싱글·리마스터)나
  다른 표기(WOODZ / WOODZ(조승연), 10cm / 10CM)로 오면 두 번 들어간다. 차트(TJ·KY) 698곡 중 52곡이 가수+제목 키로, 33곡이 제목만 같은 상태로 이미 목록과 겹쳤다.

## 사용자 결정 (2026-12-30)

- 곡 목록 출처: 같은 채널 지난 방송·노래방 차트(TJ·KY)·iTunes 한국 차트·Dev 분석 방송·같은 가수 인기곡. 목표 5,000곡 이상(137~140).
- 목록 도구를 저장소 코드로 먼저 옮긴다.
- **겹치는 곡은 반드시 들어가지 않게 확인한다.** 같은 제목이라도 부른 가수가 다르면(리메이크) 다른 녹음이므로 남긴다.

## 요구사항

- R1. 셋리스트 줄의 곡명·가수 이름에서 `(feat. …)`를 빼고, 괄호 안 다른 이름을 별칭으로 나눈다("TVXQ(동방신기)" → TVXQ, 동방신기).
- R2. 애니 OP·ED·OST·오프닝·엔딩처럼 곡명이 아닌 줄은 해석하지 않고 `not_song`으로 센다.
- R3. 가수가 적힌 줄(`제목(가수)`) 또는 `"A - B"` 줄은 (B=제목, A=가수), (A=제목, B=가수) 순으로 찾고, **가수가 미국 또는 한국 상점 가수명과 맞을 때만** 받아들인다(`match="artist"`).
- R4. 가수 확인에 실패하면 제목만으로 찾되(`match="title"`), `"A - B  C"`(두 칸 띄움) 형식이면 B를, 아니면 A를 제목으로 쓴다. 제목만 고른 곡은 오디오 검증(138) 대상이다.
- R5. 받아들인 곡의 곡명·가수명은 한국 상점 이름으로 저장하고, 미국 상점 이름은 `us_title`·`us_artist`로 함께 남긴다(한국 상점에 없으면 미국 이름).
- R6. 번들을 만들 때 기존 목록과 이번에 더하는 곡 모두에 대해 ① 같은 iTunes 번호 ② 같은 `song_key(가수, 제목)`(한국·미국 이름 모두) ③ 같은 `core_title`이고 `same_artist`인 곡은 **더하지 않고** 이유별로 센다. 같은 제목·다른 가수는 더한다.
- R7. 만든 번들의 catalog.json에 같은 `song_key`가 두 번 나오지 않는다.

## 수용 기준

| ID | 수용 기준 (Given / When / Then) | 요구사항 | 티어 |
|---|---|---|---|
| AC-1 | Given `"TVXQ(동방신기)"`, `"삼촌 (Feat. 이적)"`, `"Brave Heart(디지몬어드벤처OST)"`, `"OHAYO MY NIGHT"`, When `song_names`, Then contract 1절 표의 결과 | R1 | unit |
| AC-2 | Given `"드래곤볼z OP - 뇨롱이"`, `"이누야샤 오프닝"`, When `is_not_song`, Then True. `"Butter-Fly - 모두"`는 False | R2 | unit |
| AC-3 | Given `"10cm - 사랑은 은하수 다방에서  채현찌"`와 미국 상점 "10cm / June"·"사랑은 은하수 다방에서 / 10CM", When `resolve`, Then 10CM의 곡(`match="artist"`), June의 "10cm"는 받지 않는다 | R3 | unit |
| AC-4 | Given 미국 상점 가수명 "Lee Moon Sae", 한국 상점 "이문세", 셋리스트 가수 "이문세", When `resolve`, Then 받아들이고 곡명·가수명은 한국 이름, `us_title`·`us_artist`는 영어 | R3, R5 | unit |
| AC-5 | Given `"좋아 좋아 - 김진우"`(가수 없음)와 제목이 맞는 곡, When `resolve`, Then `match="title"`. `"가수 - 제목  부른사람"`에서 가수 확인 실패 시 제목은 오른쪽 | R4 | unit |
| AC-6 | Given 기존 목록에 (it1, "Drowning", "WOODZ")가 있고 새 곡 (it2, "Drowning", "WOODZ(조승연)")·(it1, …)·(it3, "땡벌", "강진")과 기존 (땡벌, 진성), When `build_bundle`, Then it2·it1은 더하지 않고 이유별(`same_id`, `same_song`)로 세며 it3(다른 가수)는 더한다 | R6 | unit |
| AC-7 | Given 이번 목록 안에서 같은 곡이 두 출처로 두 번(다른 번호), When `build_bundle`, Then 한 번만 더하고 catalog.json의 `song_key`가 모두 다르다 | R6, R7 | unit |
| AC-8 | Given 해석 CLI, When `history resolve`, Then resolved.json에 `us_title`·`us_artist`·`match`가 있고 요약 JSON에 `artist`·`title`·`not_song`·`unresolved` 수가 나온다 | R2~R5 | unit |
| AC-9 | 백엔드 전체 테스트 통과, 커버리지 100% | R1~R7 | unit |
| AC-10 | Given 129의 셋리스트 2편(`E:/TrackSync/runtime/catalog127/setlists.json`), When 저장소 도구로 해석, Then 129 임시 스크립트 결과와 견줘 가수 확인 곡 수가 같거나 많고, 12절의 엉뚱한 곡(10cm/June, Twice/Little Dragon 등)이 나오지 않는다 | R1~R5 | 수동 |

## 계약

[contract.md](contract.md).

## 데이터 변경

없음(DB). 번들 catalog.json 항목 형식은 그대로(`title`·`artist`가 한국 이름이 될 뿐).

## 129 셋리스트 비교 (2026-12-30, T5)

| | 저장소 도구 1차(T1~T4) | 저장소 도구 수정 후(T6) | 129 임시 스크립트 |
|---|---|---|---|
| 가수 확인 줄 | 35 | **61** | 61 |
| 제목만 줄 | 78 | 77 | 59 |
| 곡명 아님 / 못 찾음 | — / 28 | 23 / **8** | 16 / 29 |
| 고유 곡 | 113 | **133** | 120 |
| 12절의 엉뚱한 곡(10cm/June, TWICE/Little Dragon, 노을/TOMTOMI, 거북이/DAVICHI, SOLE/Turnstile) | 2곡 다시 들어옴 | **0** | 0 |

- 1차 원인: 한 칸 띄워 붙은 부른 사람 이름("악뮤 - Love Lee 채현찌"), 괄호+하이픈 줄을 괄호 규칙으로 읽음, 제목만 찾기를 늘 왼쪽으로 함 → 계약 2-1·3-1절로 고쳤다(T6 `9ee27a7`).
- 같은 곡 번호 113곡이 겹치고, 새 도구만 찾은 곡 20곡·임시 스크립트만 찾은 곡 7곡(같은 곡의 다른 번호 포함)이다. 제목만 곡은 138에서 원래 방송 오디오로 검증한다.
- 결과: `E:/TrackSync/runtime/catalog137b`(resolved.json, lines.json, unresolved.json).

## 범위 밖

- 원래 방송 오디오 검증·대체 판 찾기(138), 차트·가수 인기곡 수집(139), 5,000곡 번들·평가·Dev 반영(140).
- 기존 408곡(069)의 영어 이름 정리.

## 미결 사항

없음.

## 검증 기록

- 날짜: 2026-12-30~31. 커밋 범위: `fed82ee..9ee27a7`.
- 전체 테스트: PR #20 CI 실행 52995412815(커밋 `df8a73e`): 백엔드 단위 `2405 passed`, 통합 `944 passed`, `Required test coverage of 100% reached. Total coverage: 100.00%`, e2e `12 passed, 1 skipped`; 프런트엔드 `Test Files 92 passed (92)`, `All files 100 | 100 | 100 | 100`, Playwright `56 passed`.

| AC | 테스트·확인 | 결과 |
|---|---|---|
| AC-1·AC-2 | `test_song_names_split_aliases_and_drop_featuring`, `test_is_not_song_marks_anime_theme_lines` | 통과 |
| AC-3~AC-5 | `tests/test_catalog_resolve.py`(형식 순서·다른 가수 거절·한국 상점 확인·제목만·`resolve_with_side`) | 통과 |
| AC-6·AC-7 | `test_build_skips_the_same_song_by_id_key_or_title_and_artist`, `test_build_keeps_one_copy_of_a_song_from_two_sources`, `test_build_keeps_a_remake_by_another_artist` | 통과 |
| AC-8 | `test_resolve_counts_not_song_lines_and_writes_store_names`, `test_resolve_cli_decides_title_side_per_setlist` | 통과 |
| AC-9 | 전체·커버리지 100% | 통과 |
| AC-10 | 129 셋리스트 비교: 가수 확인 61줄·엉뚱한 곡 0(위 표) | 통과 |

- 계약 대조: 태스크마다 diff를 계약과 대조해 일치. `Any`·`# type: ignore`·`cast` 없음. 1차 계약의 해석 규칙 3가지 빈틈을 T5 비교에서 찾아 T6로 고쳤다.

