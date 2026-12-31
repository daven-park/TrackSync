---
id: "136"
title: YouTube 봇 확인 자동 재시도 — 링크 조회·다운로드
status: Done
milestone: Post-MVP
domains: [ING]
prd: [FR-01]
depends_on: ["124", "125", "135"]
---

# 136 — YouTube 봇 확인 자동 재시도

브랜치 `feature/chunk-progress-logs`(135와 같은 PR #17).

## 배경

- Dev 서버는 데이터센터 IP라 YouTube가 봇 확인(`Sign in to confirm you're not a bot`)으로 막는다. yt-dlp 갱신(124)·PO 토큰 제공기(125)는 Dev에서 동작 중이고 버전도 최신이지만, 2026-12-30에 링크 조회가 두 번 연속 막혔다(`YouTube lookup: access`). 오전에는 작업 5가 막힌 직후 다시 낸 작업 6이 성공했다 → **막힘이 간헐적**이다.
- 지금 코드는 봇 확인을 다시 시도하지 않는다.
  - 링크 조회 `ingest/size_check.py` `probe_youtube`: 실패하면 바로 `YoutubeProbeError` → API 422(사용자 화면 "오디오를 가져올 수 없음").
  - 다운로드 `ingest/youtube.py` `download_youtube_audio`: 분류가 `network`일 때만 `TransientError`(재시도)이고, 봇 확인은 `access` → `RuntimeError`라 재시도하지 않는다. 재시도 사이 대기도 0초다(`pipeline.py` `retry_with_backoff`).
- 근본 대책(가정용 회선)은 이슈 [#18](https://github.com/daven-park/TrackSync/issues/18)로 따로 둔다.

## 사용자 결정 (2026-12-30)

- 자동 재시도를 넣는다. 집 회선 경유는 이슈 #18로 남긴다.

## 요구사항

- R1. yt-dlp 오류 출력에 봇 확인 문구(`sign in to confirm`, 대소문자 무시)가 있으면 "봇 확인"으로 판정한다. 로그·오류 메시지의 분류 이름은 지금처럼 `access`로 둔다.
- R2. 링크 조회는 봇 확인이면 최대 3번까지 시도하고, 시도 사이에 5초·10초 기다린다. 그래도 막히면 지금과 같은 422를 준다. 다른 실패는 다시 시도하지 않는다.
- R3. 다운로드는 봇 확인이면 재시도 대상(`TransientError`)으로 보고, 재시도 사이에 30초씩 기다린다(최대 3번 시도는 그대로). 네트워크 오류도 같은 대기를 쓴다.
- R4. 재시도할 때마다 경고 한 줄을 남긴다(단계·분류·몇 번째·대기 초). 영상 주소·서명 URL·오류 원문은 넣지 않는다.
- R6. 재시도를 다 썼는데도 봇 확인이면, 그 뒤 10분 동안은 링크 조회·다운로드 모두 재시도 없이 한 번만 시도한다(막힌 IP에 요청이 불어나지 않게). `429`(`rate`)는 처음부터 재시도하지 않는다.
- R5. 봇 확인이 아닌 `access`(403·비공개·연령 제한)와 `unavailable`·`format`·`runtime`은 지금처럼 바로 실패한다.

## 수용 기준

| ID | 수용 기준 (Given / When / Then) | 요구사항 | 티어 |
|---|---|---|---|
| AC-1 | Given 오류 출력 `"ERROR: Sign in to confirm you’re not a bot"`·`b"sign in to confirm"` / `"HTTP Error 403"`·`"Private video"`·`None`, When `is_bot_check`, Then True / False. `failure_category`는 모두 지금 값 그대로(`access`·`unknown`) | R1, R5 | unit |
| AC-2 | Given 조회가 봇 확인 2번 뒤 성공, When `probe_youtube`, Then 3번 호출·대기 5초, 10초·경고 2줄·정상 결과 | R2, R4 | unit |
| AC-3 | Given 조회가 3번 모두 봇 확인, When `probe_youtube`, Then 3번 호출 뒤 `YoutubeProbeError("could not read the YouTube video")` | R2 | unit |
| AC-4 | Given 조회가 `HTTP Error 403`(봇 확인 아님)·`video unavailable`, When `probe_youtube`, Then 1번 호출·대기 없음·바로 오류 | R5 | unit |
| AC-5 | Given 다운로드가 봇 확인, When `download_youtube_audio`, Then `BotCheckError`(`TransientError`의 하위)이고 메시지 `"yt-dlp failed to download: access"` | R3 | unit |
| AC-6 | Given 다운로드가 봇 확인 2번 뒤 성공, When YouTube 파이프라인, Then 3번 시도·30초씩 2번 대기·경고 2줄·분석 계속 | R3, R4 | unit |
| AC-9 | Given 조회가 봇 확인으로 3번 모두 실패한 직후(10분 안), When 다시 조회·다운로드, Then 1번만 시도·대기 없음. 10분이 지나면 다시 재시도한다. `HTTP Error 429`는 언제나 1번 | R6 | unit |
| AC-7 | 백엔드 전체 테스트 통과, 커버리지 100% | R1~R6 | unit |
| AC-8 | Given Dev 릴리스, When 봇 확인이 간헐적인 시간대에 분석, Then 로그에 재시도 경고와 성공이 보인다(재현되면) | R2~R4 | 수동 |

## 계약

[contract.md](contract.md).

## 데이터 변경

없음.

## 범위 밖

- 가정용 회선 경유(이슈 #18), 로그인 쿠키, VM IP 변경.
- 라이브 확인(`ingest/live.py`)·제목만 찾기(`lookup_title`)의 재시도.
- 화면 문구 변경(마지막에 실패하면 지금과 같은 422).

## 미결 사항

없음.

## 검증 기록

- 날짜: 2026-12-30~2027-01-01. 커밋 범위: `0c3ebfb..e551ff8`.
- 전체 테스트: PR #20 CI 실행 52995412815(커밋 `df8a73e`): 백엔드 단위 `2405 passed`, 통합 `944 passed`, `Required test coverage of 100% reached. Total coverage: 100.00%`, e2e `12 passed, 1 skipped`; 프런트엔드 `Test Files 92 passed (92)`, `All files 100 | 100 | 100 | 100`, Playwright `56 passed`.

| AC | 테스트·확인 | 결과 |
|---|---|---|
| AC-1·AC-5 | `test_is_bot_check_matches_only_the_sign_in_prompt`, `test_download_bot_check_is_a_transient_bot_check_error`, `test_bot_check_cooldown_blocks_retries_for_ten_minutes` | 통과 |
| AC-2~AC-4·AC-9 | `test_probe_retries_the_bot_check_then_succeeds`, `test_probe_gives_up_after_three_bot_checks`, `test_probe_does_not_retry_other_failures`, `test_probe_skips_retries_during_the_cooldown` | 통과 |
| AC-6·AC-9 | `test_retry_calls_on_retry_before_each_wait`, `test_youtube_download_waits_and_logs_between_bot_check_retries`, 쿨다운 두 테스트 | 통과 |
| AC-7 | 전체·커버리지 100% | 통과 |
| AC-8 | Dev 작업 7 `YouTube lookup: access, retry 2/3 in 5s` 뒤 성공, 작업 8 `YouTube download: access, retry 2/3·3/3 in 30s` 뒤 성공 | 통과 |

- 계약 대조: 태스크마다 diff를 계약과 대조해 일치. `Any`·`# type: ignore`·`cast` 없음. 사용자 질문(재시도가 IP 차단을 키우는가)에 따라 10분 쿨다운·429 제외를 넣었다. 근본 대책은 이슈 #18.

