---
id: "086"
title: 설정(내 YouTube 채널) + 최근 내 라이브 가져오기 (시안 _4)
status: Done
milestone: Post-MVP
domains: [UI, ING, IDN]
prd: [FR-32, FR-02, NFR-08]
depends_on: ["085"]
---

# 086 설정 + 최근 내 라이브 가져오기

## 배경
시안 `~/Downloads/tracksync_UI/_4` 제출 카드에 "빠른 가져오기: 최근 내 라이브 가져오기(5월 18일 방송)"가 있다. 지금은 링크를 직접 붙여넣어야 한다.
결정: [UI-ROADMAP-2026-12](../UI-ROADMAP-2026-12.md) 086 — 설정에 내 YouTube 채널 URL을 한 번 저장하면 **yt-dlp로 최근 다시보기 5개**를 보여 주고, **누르면 바로 분석**(API 키 불필요).

코드에서 확인한 사실:
- yt-dlp는 이미 쓴다(`ingest/size_check.py` `probe_youtube` — `subprocess.run(["yt-dlp", …])`, 테스트는 `subprocess.run`을 흉내). 채널의 라이브 다시보기 목록은 `yt-dlp --flat-playlist -J --playlist-end 5 <채널>/streams`로 영상 하나씩 내려받지 않고 받는다(JSON `entries`).
- 사용자 설정을 둘 곳이 없다 → 새 테이블 `user_settings`(기존 `users`는 바꾸지 않는다 — 085와 같은 이유).
- 설정 화면이 없다 → `/settings`. 상단바에서 갈 수 있게 "설정" 링크를 둔다(083 상단바의 이메일·로그아웃은 그대로).
- 제출 패널의 링크 탭(`components/submit-panel.tsx`)에 넣고, 고르면 그 링크로 기존 제출 흐름(`POST /jobs/youtube`)을 바로 탄다(085의 인증 제한·오류 안내 그대로).

## 사용자 스토리
- 스트리머로서 방송이 끝나면 링크를 찾아 붙이지 않고 최근 다시보기를 눌러 바로 분석하고 싶다.

## 요구사항
- R1. **설정 저장.** `GET /settings`는 `{youtubeChannelUrl}`(없으면 null), `PUT /settings {youtubeChannelUrl}`는 YouTube 채널 주소(`@핸들`·`/channel/UC…`·`/c/…`·`/user/…`, 호스트 `youtube.com`·`www.`·`m.`)만 받아 정규형(`https://www.youtube.com/<경로>`)으로 저장하고, null이면 지운다. 그 밖 422. 로그인 필요. (FR-32)
- R2. **최근 다시보기.** `GET /settings/recent-lives`는 저장된 채널의 `/streams`에서 최근 5개 `{videoId, title, url, thumbnailUrl, durationSeconds}`를 준다. 채널이 없으면 200 `{channelSet: false, items: []}`(정상 상태라 오류 코드가 아니다), yt-dlp 실패면 502 `"could not read the channel"`. (FR-32)
- R3. **설정 화면.** `/settings`에 "YouTube 채널" 칸(현재 값), "저장"·"지우기", 저장 결과 안내. 상단바에 "설정" 링크. (FR-32)
- R4. **최근 내 라이브.** 링크 탭에 "최근 내 라이브" 줄: 채널이 있으면 다시보기 칩(제목·길이) 최대 5개, 누르면 그 링크를 칸에 넣고 바로 분석을 시작한다. 채널이 없으면 "채널을 설정하면 최근 라이브를 바로 고를 수 있어요"(→ `/settings`), 불러오는 중·실패 안내, 비로그인이면 줄 없음. (FR-32, FR-02)
- R5. **회귀.** 기존 제출 흐름·이름·셸은 그대로다. (NFR-08)

## 수용 기준

| ID | 수용 기준 (Given / When / Then) | 요구사항 | 티어 |
|---|---|---|---|
| AC-1 | Given 로그인 사용자, When `PUT /settings {"youtubeChannelUrl": "youtube.com/@Ine_Ch"}`, Then 200 `{"youtubeChannelUrl": "https://www.youtube.com/@Ine_Ch"}`이고 `GET`이 같은 값; `/channel/UCabc…`·`m.youtube.com/c/x` 허용; `https://evil.com/@x`·`https://youtube.com/watch?v=1`·`abc` 422; null로 지움; 비로그인 401 | R1 | integration |
| AC-2 | Given yt-dlp 흉내가 `entries` 6개(썸네일 https·http 섞임, duration 없음 포함), When `recent_streams(channel)`, Then 5개, `url` = `https://www.youtube.com/watch?v=<id>`, https가 아닌 썸네일은 null, duration 없으면 null; 호출 인자에 `--flat-playlist`·`-J`·`--playlist-end`·`5`·`<채널>/streams`; 실패(returncode≠0·JSON 아님)면 `ChannelReadError` | R2 | unit |
| AC-3 | Given 채널이 저장된 사용자, When `GET /settings/recent-lives`(흉내), Then 200 `channelSet: true` 목록; 채널 없음 200 `{channelSet: false, items: []}`; `ChannelReadError` 502; 비로그인 401 | R2 | integration |
| AC-4 | Given 설정 화면, Then 칸 "YouTube 채널"에 현재 값, "저장" → `saveSettings` 호출 후 "채널을 저장했어요", 422 → "YouTube 채널 주소를 확인해 주세요", "지우기" → null 저장 후 칸 비움 | R3 | unit |
| AC-5 | Given 로그인 상태 상단바, Then 링크 "설정"(`href="/settings"`, 아이콘); 비로그인이면 없음 | R3 | unit |
| AC-6 | Given 최근 다시보기 2개, Then 링크 탭에 "최근 내 라이브"와 칩 2개(제목·길이), When 칩을 누르면, Then 링크 칸 값이 그 주소가 되고 `POST /jobs/youtube`가 그 주소로 불린다 | R4 | unit |
| AC-7 | Given 채널 없음(`channelSet: false`)·실패·비로그인(401), Then 각각 설정 안내 링크 / "최근 라이브를 불러오지 못했어요" / 줄 없음; 불러오는 동안 "최근 라이브를 찾는 중" | R4 | unit |
| AC-8 | Given 실제 프런트·백엔드, When 설정에서 채널을 저장하고(백엔드 yt-dlp는 e2e 흉내 응답 — 아래 계약), 홈 링크 탭을 열면, Then "최근 내 라이브" 칩이 보이고 누르면 결과 화면(`/jobs/<id>`)으로 간다 | R1~R4 | e2e |
| AC-9 | Given 기존 pytest·Playwright 전체, Then 통과한다 | R5 | e2e |
| AC-10 | Given 갱신된 문서, Then PRD FR-32, ERD `user_settings`, 계약 색인, DESIGN.md 11장이 이 스펙과 같다 | R1~R4 | 문서 (spec-verify에서 확인) |
| AC-11 | Given 홈 링크 탭(칩 있음·채널 없음)과 설정 화면을 라이트·다크 × 1440·375px로 봄, Then 칩이 줄바꿈되며 넘치지 않고 375px 가로 스크롤이 없다 | R3, R4 | 문서 (설계 대조 점검·spec-verify 스크린샷) |

## 계약
[contract.md](contract.md).

## 데이터 변경
새 테이블 `user_settings`.

## 범위 밖
- YouTube Data API·OAuth 채널 소유 확인, 치지직·트위치 채널(시안의 "지원 예정" 칩 그대로), 다시보기 날짜 표시(목록 응답에 날짜가 없다 — 영상마다 따로 부르면 느리다), 자동 분석 예약.

## 미결 사항
없음. 결정: [UI-ROADMAP-2026-12](../UI-ROADMAP-2026-12.md) 086.

## 검증 기록
- 날짜: 2026-12-05. 커밋 범위: `2301aa2..HEAD`의 086 커밋 (Codex 구현 커밋 13개 `9678002`~`00a9c61` + Claude 문서 커밋). Codex STOPPED 2회 — T8: T7이 빈 껍데기용으로 넣은 테스트가 실제 동작과 반대 → 삭제 허용(`f48bd01`); T9: 채널 미설정 404가 홈을 거치는 모든 e2e의 콘솔 오류가 됨(기존 5개 실패) → 200 `channelSet: false`로 계약 변경·T10(`03d6170`).
- 백엔드(T10 뒤, 이후 백엔드 변경 없음): ruff·format(673 files)·mypy(88 files) 통과, unit `871 passed`, integration `285 passed`, 전체 `1150 passed, 8 deselected`,
  `TOTAL 4078 0 810 0 100%` (`Required test coverage of 100% reached. Total coverage: 100.00%`; `api/routers/settings.py 27 0 2 0`, `ingest/channel.py 60 0 16 0` 모두 100%), e2e `8 passed`.
- 프런트엔드(T13 뒤): lint·typecheck 통과, vitest `73 files, 389 passed`, 구문 1188/1188·분기 1080/1080·함수 359/359·라인 1044/1044(100%), build 통과, Playwright `41 passed`(기존 40 + recent-lives 1).

| AC | 테스트 | 결과 |
|---|---|---|
| AC-1 | tests/test_settings_api.py (저장·정규화·거부·지움·401) | 통과 |
| AC-2 | tests/test_channel.py | 통과 |
| AC-3 | tests/test_settings_api.py recent-lives 테스트 (`channelSet` true/false·502·401) | 통과 |
| AC-4 | settings-form.test.tsx, app/settings/page.test.tsx | 통과 |
| AC-5 | topbar.test.tsx | 통과 |
| AC-6 | submit-panel.test.tsx "analyses a picked recent live right away", recent-lives.test.tsx | 통과 |
| AC-7 | recent-lives.test.tsx, lib/settings.test.ts | 통과 |
| AC-8 | e2e/recent-lives.spec.ts (흉내 yt-dlp 출력, 제출 가로채기, afterEach로 채널 정리) | 통과(확인 테스트, 가드: 칩 이름 한 글자 변경 → 1 failed) |
| AC-9 | pytest·Playwright 전체 | 통과 |
| AC-10 | PRD FR-32, ERD `user_settings`, 계약 색인, DESIGN.md 11장 | 일치(`1df5d83`; 색인 상태는 아래에서 "구현됨"으로) |
| AC-11 | 스크린샷 대조 | 통과(T11~T13 뒤) |

- 계약 대조: 3경로·상태 코드·본문(`channelSet` 포함), `user_settings` 테이블(`users` 변경 없음), 채널 주소 정규화(호스트 3개·경로 4형식·쿼리 버림), yt-dlp 한 번 호출(`--flat-playlist -J --playlist-end 5 <채널>/streams`, 60초 제한), https 썸네일만, `SETLISTER_FAKE_CHANNEL_STREAMS`는 e2e 환경에서만. 화면 문구·상태(불러오는 중·채널 없음·실패·0개·칩) 일치. 브랜드 아이콘 `Youtube`는 lucide에 없어 계약이 허용한 `Tv`를 썼다. diff에 `Any`·`any`·`# type: ignore`·`@ts-ignore`·hex 색 없음. 새 의존성 없음. `agent_scope --range` 전 구간 통과.
- 설계 대조 점검에서 고친 것: 375px에서 긴 제목 칩이 말줄임되지 않음(T11 칩 `min-w-0` + T13 홈 grid `grid-cols-1` — `lg` 아래의 기본 `auto` 열이 가장 긴 제목 폭까지 넓어져 237px 넘쳤다), 설정 버튼이 늘어 375px 상단바에서 로고가 잘림(T12 로그아웃 모바일 아이콘만).
- 화면 확인: Playwright로 e2e 계정 로그인 상태에서 `page.route`로 `/settings/recent-lives`(칩 5개 — 긴 제목·제목 없음·길이 없음 포함, 채널 없음)와 `GET /settings`를 흉내 내 홈 링크 탭·설정 화면 × 라이트·다크 × 1440·375px — T13 뒤 가로 넘침 0px, 콘솔 오류 0건. 임시 스크립트는 지웠다.
- 확인 못 함: 실제 YouTube 채널에 yt-dlp 호출(테스트는 모두 흉내 — 실제 채널의 `/streams` 응답 형식은 yt-dlp 2026.08.19 기준 문서에 근거), 실제 유튜브 링크 제출 뒤 분석(기존 흐름 그대로, e2e는 가로채기), Safari·Firefox.
