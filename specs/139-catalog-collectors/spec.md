---
id: "139"
title: 비교 목록 도구 — 노래방 차트(TJ·KY)·iTunes 한국 차트·영상 지정 수집·같은 가수 인기곡 수집
status: Done
milestone: Post-MVP
domains: [REC]
prd: [FR-15]
depends_on: ["137", "138"]
---

# 139 — 곡 목록 출처 수집기

곡 목록 확장(137~140)의 셋째 단계. 목표 5,000곡 이상의 출처를 저장소 도구로 모은다.

## 배경

- 지금 목록(clews-129) 517곡은 069 기본 408곡 + 같은 채널 지난 방송 셋리스트 곡이다. Dev 작업 4에서 113개 트랙 중 90개가 0.70 미만이었다 — 부른 곡이 목록에 없는 경우가 많다.
- 조사(2026-12-30):
  - **TJ 노래방 인기차트**: 공개 API(`POST https://www.tjmedia.com/legacy/api/topAndHot100`, robots 허용)가 기간·장르(1 가요, 2 팝, 3 J-POP)별 상위 100곡을 곡명·가수로 준다. **2024년부터만** 데이터가 있다. 3개 장르 36개월 고유 668곡.
  - **KY(금영) 인기차트**: `https://kysing.kr/popular/?period=`(일·주·월·연, robots 허용) 현재 기간 상위 50곡만 공개. 4개 합쳐 66곡, TJ에 없는 곡 30곡.
  - **iTunes 한국 차트**: 기존 `ItunesClient.chart_track_ids()`(한국 인기곡 100).
  - **같은 가수 인기곡**: 기존 `ItunesClient.artist_tracks(artist_id)`(한국 상점, 25곡).
  - TJ+KY 698곡 중 52곡은 가수+제목 키로, 33곡은 제목만 같은 채로 이미 목록과 겹친다 → 137 중복 검사로 거른다.
- 차트 곡은 가수가 정확하므로 137 해석기의 "가수 확인" 경로로 들어가게 셋리스트 형식(`제목(가수)`)으로 만든다.

## 사용자 결정 (2026-12-30)

- 출처: 같은 채널 지난 방송, TJ·KY 차트, iTunes 한국 차트, Dev에서 분석한 방송, 같은 가수 인기곡.
- 같은 가수 인기곡: **가수당 25곡(iTunes 최대)**, **가수가 확인된 곡의 가수만**(차트 곡·`match="artist"` 셋리스트 곡). 제목만 고른 곡의 가수는 쓰지 않는다.
- 겹치는 곡은 넣지 않는다(137).

## 요구사항

- R1. `ResolvedSong`에 출처(`origin`: channel·chart·artist)를 두고, 번들 catalog.json 항목의 `origin`에 그대로 쓴다. 기본값 channel(지금 동작).
- R2. `history build`는 `--resolved`를 여러 번 받아 순서대로 합친다(앞 파일이 우선, 중복은 137 규칙).
- R3. `history charts`는 TJ 월별 차트(지정한 첫 달부터 지난달까지, 장르 1·2·3), KY 현재 차트(일·주·월·연), iTunes 한국 차트를 모아 `setlists.json` 형식(출처 `chart`)으로 쓴다. 각 줄은 `제목(가수)`. 같은 (제목, 가수)는 한 번만. 요청 사이 1.2초 이상 쉰다.
- R4. `history collect`는 채널 대신 영상 id를 직접 받을 수 있다(`--video ID`, 여러 번). Dev에서 분석한 방송 등.
- R5. `history artists`는 해석 결과들에서 `match="artist"` 곡의 iTunes 가수 id를 모아(중복 제거), 가수마다 한국 상점 곡 최대 25곡(미리듣기 있음·`usable`·그 가수 본인 곡)을 `ResolvedSong`(match `artist`, origin `artist`, 미국 이름은 미국 상점 조회)으로 쓴다.
- R6. 평가 방송(작업 3 — 영상 id는 실행 때 Dev DB의 `sources.source_url`에서 확인, 2024-09-18 `N5Fk0S5Kea0`)은 어떤 수집에도 넣지 않는다 — `--exclude`로 막는다(실행 기록에 남긴다).

## 수용 기준

| ID | 수용 기준 (Given / When / Then) | 요구사항 | 티어 |
|---|---|---|---|
| AC-1 | Given `origin="chart"`인 곡, When `build_bundle`, Then catalog.json 항목 `origin`이 `chart`. 기본은 `channel` | R1 | unit |
| AC-2 | Given 해석 파일 2개(같은 곡이 둘에 있음), When `history build --resolved a --resolved b`, Then 앞 파일 곡이 들어가고 뒤 파일 같은 곡은 `skipped_*`에 | R2 | unit |
| AC-3 | Given 가짜 TJ 응답(코드 99·100곡, 코드 98 빈 달), When `tj_chart_rows`, Then 곡명·가수의 `​`·앞뒤 공백 제거, 98은 빈 목록 | R3 | unit |
| AC-4 | Given 가짜 KY 페이지 HTML(`<span title="…" class="tit">`·`class="tit mo-art"` 쌍), When `ky_chart_rows`, Then (곡명, 가수) 목록 | R3 | unit |
| AC-5 | Given TJ·KY·iTunes 결과(겹치는 곡 포함), When `history charts`, Then setlists.json 한 개(출처 `chart`)에 `제목(가수)` 줄이 중복 없이, 요청 사이 `sleep(1.2)` 호출 | R3 | unit |
| AC-6 | Given `--video a --video b --exclude b`, When `history collect`, Then a만 모은다. `--channel`과 `--video` 중 하나는 꼭 있어야 한다 | R4, R6 | unit |
| AC-7 | Given 해석 결과(가수 id 2명, `match="title"` 곡 1), When `history artists --per-artist 25`, Then 2명의 곡만, 가수당 최대 25곡, 다른 가수 곡·미리듣기 없음·리믹스는 빠지고 origin `artist` | R5 | unit |
| AC-8 | 백엔드 전체 테스트 통과, 커버리지 100% | R1~R5 | unit |
| AC-9 | Given 실제 수집, When 모든 출처를 해석·합침, Then 출처별 곡 수와 중복 제거 수를 기록하고 5,000곡 이상이 되는지 본다 | R1~R6 | 수동 |

## 계약

[contract.md](contract.md).

## 데이터 변경

없음(DB).

## 실제 수집 (2026-12-30~31, T7)

평가 방송 `_iUjtuiyKr0`(작업 3)·`N5Fk0S5Kea0`(2024-09-18)는 `--exclude`로 모든 수집에서 뺐다.

| 출처 | 수집 | 해석(가수 확인 / 제목만) | 오디오 검증(제목만) | 목록 입력 |
|---|---|---|---|---|
| 같은 채널 지난 방송 | 30편, 1,082줄 | 246곡(68 / 178), 못 찾음 686줄 | 맞음 71·애매 4·대체 7·뺌 88·건너뜀 8(다운로드 실패 2편) | 150곡 |
| Dev 분석 방송 | 4편, 211줄 | 164곡(65 / 99) | 맞음 59·애매 2·대체 8·뺌 30 | 134곡 |
| TJ 2024-01~·KY·iTunes 차트 | 719곡(TJ 4,500행·KY 200·iTunes 100) | 665곡(503 / 193, OST 포함 T8 뒤) | — | 가수 확인 480곡 |
| 확인된 가수 인기곡 | 350명 × 최대 25곡 | — | — | 6,063곡 |

- 처음 실행에서 드러나 고친 것: 검증 구간이 방송 끝을 넘으면 멈춤·받는 중 파일·미리듣기 실패(138-T6), 차트의 OST 줄 121개가 "곡명 아님"으로 빠짐(139-T8).
- PC 메모리 부족으로 Claude Code 백그라운드 작업이 세 번 강제 종료됐다 → 긴 작업은 Orca 터미널에서 돌렸다.
- 이 입력으로 만든 목록과 평가는 140.

## 범위 밖

- 5,000곡 번들 만들기·평가 방송 재측정·Dev 반영(140).
- 멜론·지니 등 공개 API가 없는 곳의 수집(약관 위반 위험).
- 운영 적용(미리듣기 레퍼런스 사용권 재검토 전에는 하지 않는다).

## 미결 사항

없음.

## 검증 기록

- 날짜: 2026-12-30~31. 커밋 범위: `57a451d..814ee6a`.
- 전체 테스트: PR #20 CI 실행 52995412815(커밋 `df8a73e`): 백엔드 단위 `2405 passed`, 통합 `944 passed`, `Required test coverage of 100% reached. Total coverage: 100.00%`, e2e `12 passed, 1 skipped`; 프런트엔드 `Test Files 92 passed (92)`, `All files 100 | 100 | 100 | 100`, Playwright `56 passed`.

| AC | 테스트·확인 | 결과 |
|---|---|---|
| AC-1 | `test_build_writes_each_song_origin` | 통과 |
| AC-2 | `test_build_cli_merges_resolved_files_in_order` | 통과 |
| AC-3·AC-4 | `tests/test_catalog_charts.py` | 통과 |
| AC-5 | `tests/test_recognition_history_charts.py`(차트 CLI·실패 건너뜀·`--origin chart`·OST 유지) | 통과 |
| AC-6 | `test_collect_cli_takes_video_ids`, `test_collect_cli_needs_a_channel_or_videos` | 통과 |
| AC-7 | `tests/test_recognition_history_artists.py` | 통과 |
| AC-8 | 전체·커버리지 100% | 통과 |
| AC-9 | 실제 수집(위 표) → 입력 6,947곡 | 통과 |

- 계약 대조: 태스크마다 diff를 계약과 대조해 일치. `Any`·`# type: ignore`·`cast` 없음. 실제 수집에서 차트 OST 121줄이 빠지는 문제를 T8로 고쳤다.

