---
id: "138"
title: 비교 목록 도구 — 제목만 고른 곡을 원래 방송 오디오로 검증·대체
status: Done
milestone: Post-MVP
domains: [REC]
prd: [FR-15]
depends_on: ["137"]
---

# 138 — 원래 방송 오디오로 곡 검증

곡 목록 확장(137~140)의 둘째 단계. 129 때 저장소 밖 임시 스크립트(`verify59/scripts`)로 한 검증을 저장소 도구(`history verify`)로 옮긴다.
근거는 노션 "Dev 곡명 추천 실전 점검" 13절.

## 배경

- 가수가 적히지 않은 셋리스트 줄은 제목만으로 곡을 고른다(137 `match="title"`). 129 때 이렇게 고른 59곡 중 **11곡이 다른 곡**이었다(Butterfly → Crazy Town, Tears → Sabrina Carpenter 등).
  가수까지 확인한 대조군 63줄은 62줄이 0.77 이상이었다.
- 검증 방법: 그 곡을 부른 원래 방송(목록 재료 방송, 평가 방송 아님)의 셋리스트 시각 −15초부터 다음 곡 시각까지(최대 300초)를 10초 간격 20초 창으로 임베딩하고,
  고른 곡의 미리듣기 창들과의 최고 코사인을 본다. 0.70 이상이면 맞음, 0.50 미만이면 다른 곡. 다른 곡이면 같은 제목의 다른 판(최대 12개)을 같은 구간과 비교해 0.80 이상이면 바꾸고, 없으면 뺀다.
- 지금 저장소 도구에는 이 단계가 없다. 해석 결과(resolved.json)에 셋리스트 줄과 곡의 연결도 남지 않는다.

## 요구사항

- R1. `history resolve`는 셋리스트 줄마다 (영상, 시각, 다음 곡 시각, 원문, 고른 곡 id, 일치 방식)을 `lines.json`에 남긴다.
- R2. `history verify`는 `match="title"` 곡(옵션으로 전체)마다 그 곡을 고른 줄들의 원래 방송 구간을 임베딩해 최고 점수를 잰다. 방송 오디오는 영상마다 한 번 받아 폴더에 둔다.
- R3. 곡 판정: 어느 줄이든 0.70 이상 → 맞음(유지), 아니고 어느 줄이든 0.50 이상 → 애매(유지), 모두 0.50 미만 → 다른 곡.
- R4. 다른 곡이면 같은 제목 후보(미국 상점 검색, 제목 일치·미리듣기 있음, 원래 곡 제외, 최대 12개)를 같은 줄들과 비교해 최고 점수 0.80 이상인 곡으로 바꾸고(`match="audio"`, 한국 이름), 없으면 목록에서 뺀다.
- R5. 결과로 `verified.json`(137 `ResolvedSong` 목록, `history build` 입력과 같은 형식)과 `verify-report.json`(곡마다 점수·판정·바꾼 곡)을 쓰고, 요약 `{"verified", "unclear", "replaced", "dropped", "skipped"}`을 출력한다.
- R6. 평가 방송(작업 3, 2024-09-18)은 목록 재료가 아니므로 도구가 받지 않는다 — 셋리스트 입력에 없으면 검증하지 않는다(입력 관리는 사용자·Claude 몫, 도구는 입력의 영상만 쓴다).

## 수용 기준

| ID | 수용 기준 (Given / When / Then) | 요구사항 | 티어 |
|---|---|---|---|
| AC-1 | Given 셋리스트 2줄(두 번째가 마지막 줄)·해석 결과, When `history resolve`, Then `lines.json`에 두 줄의 `video_id`·`seconds`·`next_seconds`(마지막은 null)·`raw`·`song_id`·`match` | R1 | unit |
| AC-2 | Given 시각 100·다음 500, When `span_for`, Then 시작 85, 길이 300. 다음 200이면 길이 115. 시각 10이면 시작 0 | R2 | unit |
| AC-3 | Given 질의·참조 벡터, When `best_score`, Then 정규화 코사인의 최댓값(손 계산 값) | R2 | unit |
| AC-4 | Given 줄 점수 [0.95], [0.6, 0.3], [0.4, 0.1], [], When `judge`, Then 맞음·애매·다른 곡·건너뜀 | R3 | unit |
| AC-5 | Given 다른 곡과 대체 후보 점수 [0.85, 0.79] / [0.79], When `pick_replacement`, Then 0.85 곡 / 없음 | R4 | unit |
| AC-6 | Given 미국 검색 결과(제목 같은 곡 13개·제목 다른 곡·미리듣기 없는 곡·원래 곡), When `alternatives`, Then 제목 같고 미리듣기 있는 곡 최대 12개(원래 곡 제외), 이름은 한국 상점 | R4 | unit |
| AC-7 | Given 가짜 다운로드·임베딩·검색으로 맞음 1·애매 1·다른 곡(대체 있음) 1·다른 곡(대체 없음) 1, When `history verify`, Then verified.json은 3곡(대체 곡 `match="audio"`), report 4개, 요약 `{"verified":1,"unclear":1,"replaced":1,"dropped":1,"skipped":0}` | R2~R5 | unit |
| AC-8 | 백엔드 전체 테스트 통과, 커버리지 100% | R1~R5 | unit |
| AC-9 | Given 129 셋리스트·137 해석 결과, When 실제로 `history verify`, Then 129 임시 검증(13절)과 같은 방향: Butter-Fly·Tears 등이 바뀌거나 빠지고, 맞음 곡 수가 비슷하다 | R2~R5 | 수동 |

## 계약

[contract.md](contract.md).

## 데이터 변경

없음(DB). 도구 출력 파일만.

## 실제 검증 (2026-12-30, T5)

137 해석 결과(`E:/TrackSync/runtime/catalog137b`, 제목만 곡 74곡)를 원래 방송 2편(2026-01-07 `KiG6asLfoJ8`, 2025-10-04 `RZjrhT74Hds`, 129 때 받아 둔 오디오 재사용)으로 검증:

| 판정 | 곡 수 |
|---|---|
| 맞음(≥0.70) | 51 |
| 애매(0.50~0.70, 유지) | 4 — 甜蜜蜜/주화건 0.613, 티라미수 케익/10CM 0.563, 미안해 널 미워해/식케이 0.509, APT. 0.700(경계 아래) |
| 다른 곡 → 다른 판으로 바꿈 | 6 — Tears → 소찬휘 0.925, Drowning(Chris Young) → WOODZ 0.876, Near → MORE MORE JUMP! 0.869, 노래방에서 → 피아노 가이 0.859, 사랑과 전쟁 → SRB Project 0.850, 카사노바 → HeMeets 0.841 |
| 다른 곡 → 뺌 | 13 — 깁스, 나랑 같이 걸을래, Lonely, Christmas Song, Butterfly(Crazy Town), 활주, 얼마나 좋을까, 바람, Fix You, Sunny Hill, 집에 가지마, 사랑을 주세요, 이 노래가 |

- 129 손 검증(노션 13절)에서 다른 곡으로 판정한 곡이 모두 같게 걸렸다. 그 밖에 새로 들어온 제목만 곡에서 Drowning·카사노바·Fix You 등을 더 걸렀다.
- **차이 1건**: Butter-Fly는 이번에 바꾸지 못하고 뺐다(129 때는 전영호 판 0.969로 바꿈). 대체 판 검색어가 목록 곡명("Butterfly")뿐이고 셋리스트 원문("Butter-Fly")을 쓰지 않아 전영호 판이 후보 20개 안에 없었다. 개선 후보: 대체 판 검색어에 그 곡을 고른 셋리스트 줄의 제목 후보를 더한다(후속 과제).
- 결과: `E:/TrackSync/runtime/catalog138`(verified.json 120곡 = 가수 확인 59 + 제목만 유지 55 + 바꾼 곡 6, verify-report.json).

## 범위 밖

- 차트·가수 인기곡 수집(139), 5,000곡 번들·평가·Dev 반영(140).
- 가수가 확인된 곡의 검증(옵션 `--all`로 할 수 있게만 둔다).

## 미결 사항

없음.

## 검증 기록

- 날짜: 2026-12-30~31. 커밋 범위: `e2b7741..eacb4a5`.
- 전체 테스트: PR #20 CI 실행 52995412815(커밋 `df8a73e`): 백엔드 단위 `2405 passed`, 통합 `944 passed`, `Required test coverage of 100% reached. Total coverage: 100.00%`, e2e `12 passed, 1 skipped`; 프런트엔드 `Test Files 92 passed (92)`, `All files 100 | 100 | 100 | 100`, Playwright `56 passed`.

| AC | 테스트·확인 | 결과 |
|---|---|---|
| AC-1 | `test_resolve_writes_lines_with_next_seconds` | 통과 |
| AC-2~AC-5 | `tests/test_recognition_verify.py`(구간·창·점수·판정·대체) | 통과 |
| AC-6 | `test_alternatives_keep_same_title_with_previews_up_to_12`, `test_alternatives_use_us_names_when_the_korean_lookup_fails` | 통과 |
| AC-7 | `tests/test_recognition_history_verify.py`(유지·대체·빼기, 다운로드 한 번, 실패 영상, `--all`, 짧은 구간·받는 중 파일·미리듣기 실패) | 통과 |
| AC-8 | 전체·커버리지 100% | 통과 |
| AC-9 | 129 셋리스트 실제 검증(위 표), 139 채널·Dev 방송 실제 검증 | 통과 |

- 계약 대조: 태스크마다 diff를 계약과 대조해 일치. `Any`·`# type: ignore`·`cast` 없음. 실제 실행에서 방송 끝을 넘는 구간에서 멈춘 문제를 T6로 고쳤다. 대체 판 검색어에 셋리스트 원문 제목을 쓰는 개선은 후속.

