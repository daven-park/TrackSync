---
id: "140"
title: Dev 곡 목록 5,915곡(clews-140) 반영 — 곡별 점수 계산 속도, "확신 낮음" 0.80
status: Done
milestone: Post-MVP
domains: [REC, UI]
prd: [FR-15, NFR-10]
depends_on: ["129", "137", "138", "139"]
---

# 140 — 5,915곡 목록 Dev 반영

곡 목록 확장(137~140)의 마지막 단계. 137~139 도구로 만든 목록을 Dev에 넣는다.

## 배경

- 지금 Dev 목록 `clews-129`는 517곡이다. Dev 작업 4에서 노래 트랙 113개 중 90개가 0.70 미만 — 부른 곡이 목록에 없는 경우가 많았다.
- 2026-12-31 저장소 도구(137~139)로 만든 `clews-140`(로컬 `E:/TrackSync/runtime/catalog140/clews-140`):

| 출처 | 넣은 입력 | 비고 |
|---|---|---|
| 기본(069) | 408곡 | 그대로 |
| 129 셋리스트 2편 | 120곡 | 제목만 곡은 138 오디오 검증 통과분만 |
| 같은 채널 지난 방송 30편(평가 방송 제외) | 150곡 | 제목만 178곡 중 맞음 71·애매 4·대체 7, 다른 곡 88은 뺌, 다운로드 실패 8은 뺌 |
| Dev에서 분석한 방송 4편(작업 3 제외) | 134곡 | 맞음 59·애매 2·대체 8, 다른 곡 30 뺌 |
| TJ 월별(2024~)·KY·iTunes 한국 차트 | 480곡 | 가수 확인 곡만 |
| 확인된 가수 350명의 인기곡(가수당 25곡) | 6,063곡 | |
| **합계** | **5,915곡** | 같은 녹음 551·같은 곡 889 건너뜀, 실패 0, 재현 검사 코사인 1.0 |

- 평가 방송 2편(작업 3 `_iUjtuiyKr0`, 2024-09-18 `N5Fk0S5Kea0`)으로 129 규칙(트랙 앞 2분 20초 창 6개·최고값) 측정. 같은 곡의 한국어·영어·일본어 제목(Laundry·킹스타·벚꽃만월·사랑의 배터리·120BPM·리와인드·그런 일은)은 맞음으로 바로잡은 수:

| 지표 | clews-129 (517곡) | clews-140 (5,915곡) |
|---|---|---|
| 셋리스트 곡 중 목록에 있는 곡 | 36 | **73** |
| 1위 적중 | 30 | 약 60 |
| 0.75 기준 정답 / 오답 | 37 / 0 | 76 / 4 |
| **0.80 기준 정답 / 오답** | 32 / 0 | **65 / 0** |

  0.75~0.80 사이 오답 4개: 그 곳이 어디든 0.779, 나랑 사귈래 0.765, Free! 0.757, 외롭다 0.751.
- 이 PC에서 창 하나 추론 시간이 약 1.1초 → 1.4~3.3초로 늘었다. 원인은 `clews.song_scores`가 참조 벡터 약 6만 줄을 파이썬 반복문으로 곡별 최고값을 모으는 것(목록이 10배). 메모리는 references.npz 47 MB로 문제없다.

## 사용자 결정 (2026-12-31)

- "확신 낮음" 기준 0.75 → **0.80**.
- 같은 가수 인기곡은 가수당 25곡, 확인된 가수만(139).

## 요구사항

- R1. 곡별 최고 점수 계산을 반복문 없이 numpy로 한다. 결과(곡 순서·점수·같은 점수일 때 곡 id 순)는 지금과 똑같다.
- R2. 서비스는 `clews-140` 번들(069와 references.npz·catalog.json만 다름)의 해시를 고정하고 MLflow catalog 해시를 그 값으로 기록한다.
- R3. API `lowConfidence`는 점수 < 0.80일 때 true.
- R4. Dev 릴리스는 `clews-140` → `clews-129` → `clews-127` → `clews-069` 순으로 처음 있는 번들을 붙인다. 설치 스크립트는 `clews-140` 이름을 받는다.
- R5. Dev에 설치·릴리스하고 새 분석 1건으로 확인한다. 롤백은 `clews-140` → `clews-140.off` 후 재릴리스(129로).

## 수용 기준

| ID | 수용 기준 (Given / When / Then) | 요구사항 | 티어 |
|---|---|---|---|
| AC-1 | Given 무작위 질의·참조·id(같은 곡 여러 줄, 같은 점수 포함), When 새 곡별 점수 계산, Then 기존 `song_scores`와 결과 목록이 똑같다 | R1 | unit |
| AC-2 | Given `ClewsSongRanker`, When `rank`, Then 지금과 같은 Top 3(기존 rank 테스트 통과)이고 곡별 계산에 파이썬 반복문이 없다(초기화 때 한 번 정렬) | R1 | unit |
| AC-3 | Given `.../clews-140`, When `verify_named_bundle`·`bundle_catalog_sha256`, Then 140 표로 검사, catalog 해시 `5d0f45ea…` | R2 | unit |
| AC-4 | Given 점수 0.79 / 0.80, When API, Then `lowConfidence` true / false. `SUGGESTION_CONFIDENCE == 0.80` | R3 | unit |
| AC-5 | Given 번들 조합, When 릴리스 오버레이·설치, Then 140 우선·129 대체·…·OFF, `clews-140` 설치 이름을 받는다 | R4 | integration |
| AC-6 | 백엔드 전체 테스트 통과, 커버리지 100% | R1~R4 | unit |
| AC-7 | Given 로컬 `clews-140`, When 실제 로더로 창 추론, Then 창당 시간이 clews-129와 비슷하다(곡별 계산이 병목이 아님) | R1 | 수동 |
| AC-8 | Given Dev 설치·릴리스, When 새 분석 1건, Then 런타임 `ready`, 추천 저장, MLflow catalog `5d0f45ea…`·창 시간·분석 시간, 로그의 곡명 추천 요약 1줄 | R5 | 수동 |

## 계약

[contract.md](contract.md).

## 데이터 변경

없음(DB). 번들 파일만.

## 로컬 속도 확인 (2026-12-31, T5)

이 PC에서 실제 로더로 같은 방송(2024-09-18)의 창 6개를 추론(첫 창은 워밍업):

| | T1 전(파이썬 반복문) | T1 뒤(numpy, `ece0aa9`) |
|---|---|---|
| clews-129(517곡) 창당 | 약 1.1초 | 0.79~0.86초 |
| clews-140(5,915곡) 창당 | 1.4~3.3초 | **0.80~0.85초** |

목록이 10배여도 창당 시간이 같다 — 곡별 점수 계산이 더는 병목이 아니다.

## Dev 반영 기록 (2026-12-31, T6)

- 바뀐 2개 파일(`catalog.json` `5d0f45ea…`, `references.npz` `e31752c7…` 47 MB)만 IAP `scp`로 올려 VM의 `clews-069` 6개 파일과 합쳐 `install-recognition-bundle.sh <staging> clews-140`로 설치. 8개 SHA OK.
- 릴리스 `67fc329`(develop 포함 확인, 진행 중 분석 없음 확인): 오버레이가 `clews-140`을 골랐다. 컨테이너 5개 healthy, `/api/health` 200.
- 백엔드 안에서 `verify_named_bundle` 통과, 5,915곡, catalog 해시 `5d0f45ea…`, `SUGGESTION_CONFIDENCE` 0.8, 창 6개, `SETLISTER_LOG_LEVEL=INFO`.
- 남은 확인: 다음 분석 1건에서 런타임 `ready`, 추천 저장, MLflow catalog·창 시간·분석 시간, 곡명 추천 요약 로그 1줄(135).

## 범위 밖

- 운영 적용(미리듣기 레퍼런스 사용권 재검토 전에는 하지 않는다).
- 대체 판 검색어에 셋리스트 원문 제목 쓰기(138 후속), 리메이크 여러 판 넣기, 기존 408곡 한국어 이름 정리.

## 미결 사항

없음.

## 검증 기록

- 날짜: 2026-12-31~2027-01-01. 커밋 범위: `b872372..67fc329`.
- 전체 테스트: PR #20 CI 실행 52995412815(커밋 `df8a73e`): 백엔드 단위 `2405 passed`, 통합 `944 passed`, `Required test coverage of 100% reached. Total coverage: 100.00%`, e2e `12 passed, 1 skipped`; 프런트엔드 `Test Files 92 passed (92)`, `All files 100 | 100 | 100 | 100`, Playwright `56 passed`.

| AC | 테스트·확인 | 결과 |
|---|---|---|
| AC-1·AC-2 | `test_indexed_song_scores_matches_song_scores`, `test_song_index_sorts_once_by_song_id`, 기존 rank 테스트 | 통과 |
| AC-3 | `test_bundle_tables_pin_069_127_129_and_140` 등 | 통과 |
| AC-4 | `test_suggestion_confidence_is_080`, `test_low_confidence`(0.79·0.80) | 통과 |
| AC-5 | `bash tests/check_recognition_release.sh` → `recognition release checks passed` | 통과 |
| AC-6 | 전체·커버리지 100% | 통과 |
| AC-7 | 로컬 창당 0.80~0.85초(위 표) | 통과 |
| AC-8 | Dev 작업 8: `ready`, 86개 트랙 추천, MLflow catalog `5d0f45ea…`, 창당 중앙값 0.75초, 23분 17초, 요약 1줄, "확신 높음" 17개 | 통과 |

- 계약 대조: 태스크마다 diff를 계약과 대조해 일치. `Any`·`# type: ignore`·`cast` 없음. 간헐 실패 테스트(`test_live_tracking_activation`, 단독 3번 중 1번 실패)는 140과 무관해 이슈 #19로 남겼다.

