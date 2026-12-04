---
id: "086"
title: 설정(내 YouTube 채널) + 최근 내 라이브 가져오기 (시안 _4)
status: In Progress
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
spec-verify가 채운다.
