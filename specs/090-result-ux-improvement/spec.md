---
id: "090"
title: 분석 결과 UX와 반응형 개선 (작업 목록 컨테이너 배치 · 트랙 재생/일시정지 토글 · 곡명 미확인 안내 · 가창 감지)
status: Done
milestone: Post-MVP
domains: [UI]
prd: [FR-10, FR-11, FR-12, FR-13, FR-14, FR-20, FR-24, NFR-08, NFR-09, NFR-10]
depends_on: ["029", "077", "078", "079", "082"]
---

# 090 분석 결과 UX와 반응형 개선

> 2026-12-22 총괄 검토 결정을 반영해 준비 범위의 미결 사항을 없앴다(아래 "결정 기록"). 같은 날 T4 진단 뒤 상단바 결함(배경 5, R13, AC-22, D7, T18)을 더했다. T18 브라우저 확인 뒤 md~lg 동작 묶음 정렬(배경 6, R14, AC-23, D8, T19)을 더했다. 인터페이스 합의가 더 필요한 후속 범위는 "조율 항목"에 둔다.
> 기준: 브랜치 `feature/result-ux-improvement`, HEAD `9d066fbbc4e8d1fcd07220c77a544a9f455d6b22`(qa 승인 기준).

## 배경

### 1. 작업 목록 제목이 세로로 한 글자씩 보인다 (`frontend/src/components/job-list.tsx`)

`job-list.tsx:183`(열 머리)과 `:202`(행)은 **뷰포트** 기준 `md:`(≥768px)에서 고정 열
`7rem_minmax(0,1fr)_6rem_11rem_8rem_6rem`으로 바뀐다. 고정 열 합 608px + 간격 5×16px = 688px, 행 안쪽 여백 32px을 빼면
제목 열(`minmax(0,1fr)`)은 목록 **실제 너비 − 720px**이다. 앱 셸(`app-shell.tsx`)은 ≥768px에서 사이드바 `17.5rem`(280px)을 차지하고,
홈·전체 기록(`app/page.tsx`, `app/jobs/page.tsx`)은 `max-w-6xl p-4 md:p-8`이다. 계산한 목록 카드 너비(스크롤바 제외, 실측은 검증에서):

| 뷰포트 | 목록 카드 너비 | 지금 배치 | 제목 열 너비 |
|---|---|---|---|
| 320 | 288 | 세로 쌓기(<md) | — |
| 375 | 343 | 세로 쌓기 | — |
| 390 | 358 | 세로 쌓기 | — |
| 768 | 424 | **표** | **0 (음수)** → 한 글자씩 |
| 1024 | 680 | **표** | **0 (음수)** |
| 1280 | 936 | 표 | 216 |
| 1440 | 1088 | 표 | 368 |
| 1920 | 1088 | 표 | 368 |

즉 뷰포트가 아니라 **목록 컨테이너 너비**로 배치를 골라야 한다. 제목은 `break-words`뿐이라(`:214`) 줄 수 제한이 없고,
`section`의 `break-keep`(`:146`) 때문에 공백 없는 긴 한글은 최소 폭 계산에서 줄을 나눌 곳이 없다.
썸네일(`thumbnail.tsx`)은 `width`·`height`를 인라인 style로 고정해 좁은 카드형에서 비율을 유지한 채 넓힐 수 없다.

### 2. 트랙을 다시 눌러도 일시정지되지 않는다 (`video-player.tsx`, `result-area.tsx`, `track-list.tsx`)

- `result-area.tsx:185-189`: 트랙을 누르면 **항상** `seek(track.startTime)`. 같은 트랙을 다시 눌러도 처음으로 돌아가 재생한다.
- `video-player.tsx:67-76`: 탐색 요청마다 `seekTo(time, true)` + `playVideo()`. 일시정지 명령이 없다.
- `video-player.tsx:49-53`: `onStateChange`는 `PLAYING`일 때만 500ms 폴링을 켠다. 일시정지·버퍼링·종료 상태를 화면이 모르고,
  사용자가 YouTube 안에서 직접 탐색한 뒤 일시정지하면 마지막 폴링 시각이 남는다.
- `lib/youtube.ts:22-27, 46-49`: `YtPlayer`에 `pauseVideo`·`getPlayerState`가 없고 `PlayerState`는 `PLAYING`만 선언한다.
- `track-list.tsx:246-249`: 재생 타일 아이콘은 재생 중이면 정지된 `AudioLines`, 아니면 `Play`. 움직임·일시정지 아이콘·접근성 이름 변화가 없다(`:228` 이름은 항상 "{이름} 재생").
- C(파형·타임라인)도 같은 플레이어를 쓴다: `segment-timeline.tsx:19-20`의 `currentTime`·`onSeek(seconds)`, `:74-76` 클릭 이동, `:116` 마커 이동.
  재생 위치·상태·탐색을 B와 C가 같은 계약으로 써야 오디오가 겹치지 않는다(플레이어는 결과 화면에 하나).

외부 근거(YouTube IFrame Player API 참조, 2026-12-22 확인): 상태 값 `-1` unstarted, `0` ended, `1` playing, `2` paused, `3` buffering, `5` cued.
`pauseVideo()`는 ended면 상태를 바꾸지 않는다. **`seekTo()`는 일시정지 상태에서 부르면 일시정지를 유지하고, 다른 상태에서 부르면 재생한다.**
`playVideo()`의 최종 상태는 playing. 자동 재생이 막히면 `onAutoplayBlocked`가 온다.

### 3. "곡명 입력 필요"가 121번 반복된다

- `track-list.tsx:266-270`: 곡명 없는 행마다 배지 "곡명 입력 필요". Dev 분석 ID 1(관측값, 재조회 필요)은 후보 121개가 모두 곡명 없음이라 같은 배지가 121번 나온다.
- 같은 뜻이 화면마다 다른 말이다: 헤더 "곡명 미정 N개"(`result-header.tsx:65`), 지금 재생 카드 "곡명 미정"(`now-playing-card.tsx:16`).
- 자동 식별이 꺼져 있다는 사실(`ingest/pipeline.py:45` `LOCAL_RECOGNIZER = None`, `:160`)과 직접 입력 방법,
  곡명 없는 트랙이 댓글·TXT에서 빠진다는 사실(`lib/export.ts:32-46`, `export-buttons.tsx:18-28`)을 화면이 알려주지 않는다.
  CSV는 곡명 없는 트랙도 모두 넣는다(`export.ts:52-64`).
- 자동 식별 활성화 여부를 프론트가 알 API 필드가 없다(`GET /timeline/{id}` 응답, `job-view.tsx:44-54`).

### 4. "가창 14%"가 품질 점수처럼 읽힌다

- `track-list.tsx:259-263`: `confidence`(구간 분류기의 노래 점수, 0~1)가 유효하면 "가창 {반올림%}". Dev 관측 최소·평균·최대 0.0734·0.1335·0.2080,
  10~19%로 표시된 트랙 109개. 후보 기준(0.05)을 넘었다는 뜻일 뿐 정확도·신뢰도가 아니다(NFR-10, DESIGN.md 11장).
- 현재 편집·내보내기 동작(코드 확인, 090이 바꾸지 않는다):
  - 곡명·시각·메모 수정(PATCH)은 `method`·`confidence`를 그대로 둔다(`tracklist/service.py:131-133`). 기계 트랙이 실제로 바뀌면 정정 기록 before/after 스냅숏을 남긴다(`:149-161`).
  - 챕터 전환만 `method=manual`, `confidence=None`(`:134-136`). 추천 곡 확정은 `confidence=None`, `method`는 `segment` 유지(`:187`).
  - 삭제는 기계 트랙이면 정정 기록 `delete`(`:209`).
  - 댓글 복사·TXT는 `confidence`를 쓰지 않고 곡명 없는 트랙을 뺀다(`export.ts:32-46`). CSV는 `confidence` 원값 열을 넣는다(`:61-63`).
  - 공유 화면은 `confidence`를 null로 지워 내보낸다(`shared-view.tsx:19`).
  - 078 spec.md 배경의 "사람이 고치면 `None`"은 위 코드와 다르다(챕터 전환·추천 확정만 None). 090 기준은 코드다.

### 5. 768~999px에서 상단바가 넘치고 문구가 세로로 눌린다 (`frontend/src/components/topbar.tsx`, 090 이전부터 있던 결함)

090-T4 확인 테스트가 홈 768px에서 문서 폭 800 > 768로 멈췄다. 2026-12-22 브라우저 진단(`.agent-reports/090-T4-diag/README.md`, HEAD `8fbf45e`와 `9d066fb` 스냅숏 수치 동일)의 결과:

- 넘치는 요소는 header 오른쪽 동작 묶음 `div.flex.items-center.gap-2.md:gap-3`(PRO 업그레이드·알림·설정·아바타+이메일·플랜·로그아웃) 하나다. 작업 목록(T1·T2)은 원인이 아니다.
- `md`(768)부터 서버 상태 배지(`hidden md:inline-flex`)와 이메일·플랜 블록(`hidden md:flex`)이 함께 켜지는데, header 내용 폭은 488 − 24×2 = 440px다. 배지 최소 52.4 + 간격 16 + 묶음 최소 427.7 = 496px라 문서가 768px에서 32px 넘치고, 1px마다 1씩 줄어 800px부터 0이다.
- 넘치지 않아도 768~999px에서 문구가 눌린다: 배지 높이 122px, PRO 문구 80px, "로그아웃" 폭 12px·높이 80px(한 글자씩 줄바꿈, 버튼 밖에서 잘림). 950px에서 두 줄, 1000px부터 한 줄.
- 임시 스타일 실험(768px): header `min-width: 0`은 효과 없음. 이메일 블록만 숨기면 넘침 0이지만 문구가 여전히 눌림. **이메일·플랜 블록과 서버 배지를 함께 숨기면 768~1023px 전 구간에서 넘침 0, 모든 문구 한 줄**. 1024px 이상은 지금 그대로 한 줄.

### 6. 768~1023px에서 상단바 동작 묶음이 왼쪽에 붙는다 (`frontend/src/components/topbar.tsx`, T18 뒤)

T18(`c479b32`) 브라우저 확인(`.agent-reports/090-T18-browser/README.md`, `after/topbar.json`)에서 넘침은 모든 폭에서 0이었다. 대신 다음 결함이 드러났다:

- header는 `flex … justify-between`이고 자식은 서버 상태 배지와 동작 묶음 둘이다. 768~1023px에서 배지가 `display:none`이면 보이는 자식이 묶음 하나뿐이라 시작(왼쪽) 쪽에 놓인다.
- 로그아웃 버튼 오른쪽 끝이 704px로 고정되고, header 내용 오른쪽 끝(744~999px)까지 40px(768)에서 295px(1023)의 빈칸이 생긴다(`after/topbar-768.png`·`-900.png`·`-1023.png`).
- 640~767px(628·688·755)과 1024px 이상(1000·1076·1256·1416)에서는 로그아웃 오른쪽 끝이 header 내용 오른쪽 끝과 같다. 640~767px은 내용 열이 묶음 폭만큼만 잡혀 남는 공간이 없다.
- 원인은 T18 계약(배지만 숨김)이 정렬을 다루지 않은 것이고, 구현은 계약과 같다. T4(`49c8608`) 768px 스크린샷에도 같은 모습이 보인다.

## 사용자 스토리

- 스트리머로서 사이드바가 열린 노트북·태블릿 폭에서도 작업 목록 제목을 두 줄로 읽고 싶다.
- 스트리머로서 트랙을 눌러 듣다가 같은 트랙을 다시 눌러 멈추고, 한 번 더 눌러 멈춘 자리부터 이어 듣고 싶다.
- 스트리머로서 곡명이 빈 후보가 왜 비어 있는지, 무엇을 하면 되는지, 내보내기에 어떻게 반영되는지 한 곳에서 알고 싶다.
- 스트리머로서 근거 없는 퍼센트 대신 "이 구간은 노래로 감지됐다"는 사실만 보고 싶다.

## 요구사항

- R1. **작업 목록 컨테이너 배치.** 작업 목록 카드는 자기 너비(컨테이너 쿼리)로 배치를 고른다: <24rem 세로 카드형(16:9 썸네일 전체 폭), 24rem~<64rem 행형(썸네일 112×63 + 제목, 메타데이터는 제목 아래 줄), ≥64rem 표형(열 머리 포함). (FR-10, FR-24, NFR-09)
- R2. **제목.** 작업 목록 제목은 최대 두 줄로 자르고(공백 없는 문자열도 줄바꿈), 전체 제목은 행의 접근성 이름과 `title` 툴팁으로 얻는다. 결과 화면 헤더 제목은 자르지 않는다. (FR-10, NFR-08)
- R3. **썸네일 비율.** 모든 배치에서 썸네일은 16:9를 유지하고 늘어나거나 찌그러지지 않는다. (FR-10)
- R4. **재생 제어 계약.** 결과 화면의 플레이어는 하나이며, 재생 상태(`unstarted·cued·playing·paused·buffering·ended`)와 재생 위치(초)를 실제 YouTube 이벤트로 갱신해 B·C 화면에 같은 값을 준다. 시각 단위는 영상 시작 기준 초(실수)다. (FR-20)
- R5. **트랙 토글.** 트랙을 누르면: 현재 재생 위치의 트랙이 아니면 그 시작점으로 탐색해 재생하고, 그 트랙이 재생·버퍼링 중이면 일시정지하고, 일시정지 중이면 멈춘 위치에서 이어 재생한다. (FR-20)
- R6. **YouTube 직접 조작 동기화.** YouTube 플레이어 안에서 재생·일시정지·탐색·종료하면 트랙 표시·지금 재생 카드·타임라인 커서가 따라간다. (FR-20)
- R7. **재생 표시.** 재생 중인 트랙 타일은 움직이는 이퀄라이저를, 마우스 호버·키보드 포커스 때는 일시정지 아이콘을, 터치(호버 없음) 환경에서는 재생 중 일시정지 아이콘을 바로 보인다. 일시정지면 재생 아이콘. 모션 감소 설정이면 이퀄라이저가 움직이지 않는다. (FR-20, NFR-08)
- R8. **키보드·접근성.** 트랙 재생 블록은 Enter·Space로 같은 토글을 하고, 접근성 이름이 상태에 맞게 "{이름} 재생 / 일시정지 / 이어서 재생"으로 바뀐다. (NFR-08)
- R9. **곡명 미확인 문구 통일.** 곡명 없는 트랙은 행 배지·헤더·지금 재생 카드 모두 "곡명 미확인"으로 부른다. (FR-14)
- R10. **후보 안내.** 트랙 카드 위에 가창 후보 수·곡명 미확인 수·자동 곡명 식별 상태·직접 입력 방법·곡명 없는 트랙의 댓글/TXT 제외(CSV 포함)를 한 번 안내한다. 기존 편집·저장·삭제·추천 확정 동작은 그대로다. (FR-11, FR-12, FR-13, FR-14)
- R11. **가창 감지.** 결과 화면 트랙 카드의 "가창 {N}%"를 퍼센트 없는 "가창 감지"로 바꾼다. 내부 `confidence` 값과 API·CSV·정정 기록은 바꾸지 않는다. 신뢰도 등급을 새로 만들지 않는다. (FR-14, NFR-10)
- R12. **반응형·규모 검증.** 320·375·390·768·1024·1280·1440·1920px, 사이드바 표시, 긴 한글·공백 없는 제목, 후보 121개, 라이트·다크에서 가로 스크롤 없이 동작한다. (NFR-08, NFR-09)
- R13. **상단바 md~lg 구간.** 768~1023px에서 상단바는 내용 열 폭 안에 들어가고 PRO 업그레이드·알림·설정·아바타·로그아웃 문구가 한 줄이다. 서버 상태 배지와 이메일·플랜 블록은 lg(1024px)부터 보인다. 넘침을 `overflow` 숨김으로 가리지 않는다. 640~767px과 1024px 이상의 모습은 바꾸지 않는다. (NFR-08, NFR-09)
- R14. **상단바 동작 묶음 끝 정렬.** 서버 상태 배지가 숨어도 동작 묶음(PRO 업그레이드~로그아웃, 로그아웃 상태에서는 로그인)은 header 내용의 끝(LTR에서 오른쪽)에 붙는다. 넘침 0, R13의 lg 표시 경계, 640px 미만·640~767px·1024px 이상의 위치는 그대로다. 넘침을 숨김으로 가리지 않는다. (NFR-08, NFR-09)

## 수용 기준

| ID | 수용 기준 (Given / When / Then) | 요구사항 | 티어 |
|---|---|---|---|
| AC-1 | Given 작업 1건, Then 목록 카드 감싸개에 `@container`가 있고, 행·열 머리의 표 배치 클래스는 `@5xl:` 접두사만 쓰며 뷰포트 `md:grid` 클래스가 없다 | R1 | unit |
| AC-2 | Given 행형 배치(컨테이너 ≥24rem·<64rem), Then 썸네일 오른쪽에 제목이, 제목 아래 줄에 플랫폼·상태·길이가 놓인다 | R1 | unit |
| AC-3 | Given 공백 없는 120자 한글 제목, Then 제목 요소에 `line-clamp-2`와 `[overflow-wrap:anywhere]`가 있고 `title` 속성이 전체 제목, 행(role=link)의 접근성 이름에 전체 제목이 들어 있다 | R2 | unit |
| AC-4 | Given `fluid` 썸네일, Then `img`는 인라인 style 없이 `aspect-video h-auto w-full object-cover`, 자리 표시 상자는 인라인 style 없이 `aspect-video w-full`이고, 기본(`fluid` 없음)은 지금과 같다 | R3 | unit |
| AC-5 | Given 뷰포트 320·375·390·768·1024·1280·1440·1920(≥768은 사이드바 표시), 긴 제목 작업 5건, Then 문서 가로 스크롤 0px, 제목 상자 너비 ≥ 160px, 제목 높이 ≤ 두 줄, 썸네일 너비/높이 비 16:9(±1px) | R1, R2, R3, R12 | e2e |
| AC-6 | `playerStatusFromYt(-1·0·1·2·3·5)`는 `unstarted·ended·playing·paused·buffering·cued`, 그 밖의 값은 `null` | R4 | unit |
| AC-7 | `trackPressAction`: 다른 트랙 → `start`; 같은 트랙 + playing/buffering → `pause`; 같은 트랙 + paused → `resume`; 같은 트랙 + 그 밖 → `start` | R5 | unit |
| AC-8 | Given 플레이어, When YouTube가 상태 이벤트를 보낸다(playing·paused·buffering·ended), Then `onPlaybackChange`가 그 상태와 그 순간 `getCurrentTime()` 초를 받고, playing·buffering 동안만 500ms(지금 `POLL_MS`)마다 시각을 다시 보낸다 | R4, R6 | unit |
| AC-9 | Given 명령 `seek{seconds}`·`resume`·`pause`, Then 각각 `seekTo(s,true)+playVideo()`·`playVideo()`만(seekTo 없음)·`pauseVideo()`만 부르고, 같은 nonce는 한 번만, 준비 전 명령은 준비 직후 마지막 하나만 실행한다 | R4, R5 | unit |
| AC-10 | Given 결과 화면, When 트랙 A를 누른다 → 다시 누른다 → 다시 누른다, Then `seekTo(A.start)+playVideo` → `pauseVideo` → `playVideo`(seekTo 없음)이고, 이어서 트랙 B를 누르면 `seekTo(B.start)+playVideo` | R5 | unit |
| AC-11 | Given 트랙 A 재생 중, When YouTube 안에서 B 구간으로 탐색해 일시정지한다, Then B가 "일시정지됨"으로 표시되고, B를 누르면 seekTo 없이 이어 재생한다 | R6 | unit |
| AC-12 | Given 타임라인 클릭(C의 `onSeek(seconds)`), Then 일시정지 상태여도 `seekTo(seconds,true)+playVideo()`로 그 시각부터 재생한다(지금 동작 유지) | R4 | unit |
| AC-13 | Given 상태별 타일, Then playing → 이퀄라이저(`data-state="playing"`, 막대 3개 `animate-equalizer` + `motion-reduce:animate-none`)와 호버·포커스·`(hover:none)`에서 보이는 일시정지 아이콘; buffering → 멈춘 이퀄라이저; paused·그 밖 → 재생 아이콘 | R7 | unit |
| AC-14 | Given 상태별 행, Then 재생 블록 접근성 이름은 playing/buffering "{이름} 일시정지", paused "{이름} 이어서 재생", 그 밖 "{이름} 재생"; 배지는 playing/buffering "재생 중", paused "일시정지됨"; Enter·Space가 클릭과 같은 동작 | R7, R8 | unit |
| AC-15 | Given 곡명 없는 트랙 2개, Then 행 배지 "곡명 미확인" 2개, 헤더 "곡명 미확인 2개", 그 트랙 재생 시 지금 재생 카드 "곡명 미확인"; "곡명 입력 필요"·"곡명 미정"은 화면 어디에도 없다 | R9 | unit |
| AC-16 | Given 가창 후보 3개(곡명 없는 2개), Then 안내에 "가창 후보 3개 · 곡명 미확인 2개", 직접 입력 안내, "곡명이 없는 트랙은 댓글 복사와 TXT에서 빠져요. CSV에는 모두 들어가요."가 보인다; 후보·미확인 모두 0이면 안내가 없다 | R10 | unit |
| AC-17 | Given `recognitionEnabled` true / false / null, Then 각각 켜짐 문구 / 꺼짐 문구 / "자동 식별 여부 미기록" 문구(분석 당시 값이 없음) | R10 | unit |
| AC-18 | Given `method="segment"` 후보(`confidence` 0.134), Then "가창 감지"가 보이고 "%"가 들어간 가창 문구가 없다; `method="manual"`이면 없다; 수정·삭제·추천 확정 버튼과 동작은 그대로다 | R11 | unit |
| AC-19 | Given 실제 백엔드 + 시각 응답을 가로챈 후보 121개(곡명 없음, 긴 한글 메모 포함)와 YouTube 스텁, When 1번 후보를 클릭→클릭→클릭, 이어 Space·Enter로 2번 후보, Then 스텁 호출이 AC-10 순서이고 안내·배지·접근성 이름이 계약대로, 콘솔 에러 0 | R5, R8, R10, R11 | e2e |
| AC-20 | Given 같은 화면, `reducedMotion: "reduce"`와 `hasTouch` 컨텍스트, Then 재생 중 이퀄라이저 막대의 계산된 `animation-name`이 `none`, 터치 컨텍스트에서 일시정지 아이콘이 포인터 없이 보인다 | R7 | e2e |
| AC-21 | Given 결과 화면 후보 121개, 뷰포트 8종 × 라이트·다크, Then 문서 가로 스크롤 0px, 트랙 카드의 수정·삭제 버튼이 카드 안에 있다(`boundingBox` 오른쪽 ≤ 카드 오른쪽) | R12 | e2e |
| AC-22 | Given 로그인한 상단바, Then 서버 상태 배지는 `hidden lg:inline-flex`, 이메일·플랜 블록은 `hidden lg:flex`이고 두 요소에 `md:`로 시작하는 클래스가 없다; PRO 문구 `hidden sm:inline`, 아바타 `hidden sm:grid`, 로그아웃 문구 `hidden sm:inline`, 동작 묶음 `flex items-center gap-2 md:gap-3`는 그대로다(T19가 `ms-auto`만 더한다) | R13 | unit |
| AC-23 | Given 로그인한 상단바와 로그아웃한 상단바, Then 동작 묶음(`getByRole("link", { name: "PRO 업그레이드" }).parentElement`, 로그아웃 상태는 `getByRole("link", { name: "로그인" }).parentElement`)이 `ms-auto`·`flex`·`items-center`·`gap-2`·`md:gap-3`를 갖고, `ml-auto`·`mr-auto`·`me-auto`·`justify-*`·`overflow-*`·`truncate`·`whitespace-nowrap`·`min-w-0`이 없으며, header `className`은 T18 그대로다 | R14 | unit |

## 계약

[contract.md](contract.md). 도메인 계약: 변경 없음(트랙·내보내기 도메인 규칙 그대로). B↔C 재생 제어는 contract.md "공유 재생 제어 계약".

## 데이터 변경

없음. `confidence`·`method` 저장값과 API 응답은 바꾸지 않는다.
자동 식별 여부는 **분석 당시 실행 상태**를 A/E가 합의할 기록 스키마에서 받는다. 090은 API·DB를 편집하지 않고 `recognitionEnabled: boolean | null` 입력의 표시·테스트만 정한다. 지금은 넘겨줄 값이 없으므로 화면은 null("미기록")로 보인다.

## 범위 밖

- 파형·타임라인 렌더링과 확대·드래그 탐색(C, 이 계약의 소비자).
- 가창 점수의 계산·보존·기록(A·D). CSV `confidence` 열과 API 원점수는 바꾸지 않는다(결정 D2).
- 자동 곡명 식별·추천 저장(E). 090은 상태 문구만 보인다.
- 플레이어 자체 컨트롤 UI, 재생 속도·반복 재생, 다음 트랙 자동 이동.
- `onError` 처리 화면. 자동 재생 차단은 실제 YouTube 상태를 그대로 보이고 별도 안내를 하지 않는다(결정 D5).

## 미결 사항

없음.

### 결정 기록 (2026-12-22 총괄 검토)

- D1 공용 파일: B가 `frontend/src/app/globals.css`(이퀄라이저 애니메이션만), `thumbnail.tsx`, `result-header.tsx`, `now-playing-card.tsx`를 수정한다.
- D2 CSV `confidence` 열과 API 원점수는 보존한다. 화면 표시만 "가창 감지"로 바꾼다.
- D3 자동 식별 여부 = 분석 당시 실행 상태. 과거 값이 없으면 `null` → 화면 "자동 식별 여부 미기록". 추천 모드와 자동 확정은 의미가 달라 전역 설정을 추정해 대입하지 않는다. B는 입력 표시·테스트만, API·DB는 편집하지 않는다.
- D4 C는 기존 `currentTime`·`onSeek(seconds)`를 재사용한다. 드래그 탐색은 포인터 이동 동안 C 내부 미리보기 위치만 움직이고, 드래그 확정 때 유효 시각으로 `onSeek` **1회**. 같은 트랙 이어 재생은 seek 없이 `playVideo()`만.
- D5 브라우저가 자동 재생을 막으면 실제 YouTube 상태(`cued`·`unstarted` 등)를 그대로 반영하고 별도 안내를 추가하지 않는다.
- D6 DESIGN.md 문구("가창 감지"·"곡명 미확인") 갱신은 통합 전에 설계 담당에게 모아 요청한다(090 커밋에 넣지 않는다).
- D7 (2026-12-22 총괄, 진단 뒤) 768px 넘침은 090 이전부터 있던 상단바 결함이지만 090-T4의 전제라 090에서 고친다. B는 `frontend/src/components/topbar.tsx`와 `topbar.test.tsx` 두 파일만 배타적으로 수정할 수 있다. 태스크 번호는 `scripts/agent_scope.py`가 숫자 `T<n>`만 받으므로 다음 빈 번호 **T18**이고, **T18을 먼저 끝낸 뒤 T4를 재실행**한다. 기존 번호는 바꾸지 않는다.
- D8 (2026-12-22 총괄, T18 브라우저 확인 뒤) md~lg 동작 묶음 정렬(배경 6)은 090 후속 **T19**(다음 빈 번호, T4 다음)로 고친다. 수정 범위는 D7과 같은 `topbar.tsx`·`topbar.test.tsx` 두 파일이다. 방법은 동작 묶음의 `margin-inline-start: auto`(Tailwind 논리 유틸리티 `ms-auto`, LTR에서 `ml-auto`와 같은 결과)다. header의 `justify-between`, T4 단언, T18의 lg 표시 클래스는 바꾸지 않는다.

### 조율 항목 (090 구현을 막지 않음)

- `recognitionEnabled` 실제 값의 출처: A/E가 합의할 분석 기록 스키마와 그 API 노출. 정해지면 `job-view.tsx`에서 `ResultArea`로 넘기는 연결 태스크를 090 후속(또는 E 스펙)에 추가한다.
- C의 `playback?: Playback` prop 추가 여부(C 소유 파일, contract.md 1.5).
- specs/README.md 현황 행 추가: 공용 문서라 총괄이 통합 때 반영한다.

## 검증 기록

### spec-verify — 2026-12-23, 커밋 범위 `9d066fb..0bf8b8f` (T1~T20 전부), 판정 **통과 → Done**

근거 원본(gitignore): `.agent-reports/090-screens/VERIFY.md`, 로그 `logs/`, 전후 스크린샷 `before/`·`after/`. 이 기록 커밋은 검증된 HEAD `0bf8b8f` 위의 문서 변경뿐이다.

**1. test-pipeline (프론트, 고정 순서, 같은 HEAD `0bf8b8f`)**

| 단계 | 결과 |
|---|---|
| `pnpm lint` · `pnpm typecheck` | 둘 다 exit 0 |
| `pnpm test` (`--pool forks --maxWorkers 1`) | `Test Files 82 passed (82)`, `Tests 441 passed (441)`, 318.03s. Statements 100% (1344/1344), Branches 100% (1251/1251), Functions 100% (393/393), Lines 100% (1173/1173) — v8 파일별 표는 모든 파일 100%라 행 없이 출력 |
| `pnpm build` | exit 0 (라우트 13개, 오프라인 글꼴 목 — 아래 5) |
| Playwright 전체, 필터 없음 (46개 / 28파일) | **`46 passed (3.1m)`**, exit 0, `database is locked` 0회. `home.spec.ts:5`(T20)·`stream-monitor.spec.ts:18` 포함 |

- 백엔드: `git diff 9d066fb 0bf8b8f -- src tests pyproject.toml uv.lock` 빈 출력 → 090은 백엔드 변경 0이라 백엔드 파이프라인은 돌리지 않았다(spec-verify "건드린 쪽").
- 첫 Playwright 시도는 Git Bash `MSYS_NO_PATHCONV=1`이 corepack 경로를 깨서 시작 전에 끝났다(테스트 실행 0). 설정을 wsl 호출에만 두고 같은 단계부터 다시 돌렸다.

**2. 수용 기준 대조** (단위 테스트 이름은 090 파일 13개 verbose 재실행 `13 passed / 197 passed`에서, e2e는 위 46개 실행 로그에서 확인)

| AC | 테스트 | 결과 |
|---|---|---|
| AC-1·2·3 | job-list.test.tsx "lays the list out by its own container width" 외 | 통과 |
| AC-4 | thumbnail.test.tsx "fills its box at 16:9 when fluid, for an image and a placeholder" | 통과 |
| AC-5 | e2e job-list-layout.spec.ts "keeps job titles readable at every width" | 통과 |
| AC-6 | player.test.ts "names every YouTube player state and ignores unknown codes" | 통과 |
| AC-7 | player.test.ts "decides what pressing a track does" ×7 | 통과 |
| AC-8 | video-player.test.tsx "reports each state change with the current time and polls only while playing or buffering" | 통과 |
| AC-9 | video-player.test.tsx "runs each command once by nonce" ×3, "keeps only the latest command until the player is ready" | 통과 |
| AC-10 | result-area.test.tsx "toggles the same track between pause and resume and starts another from its start" | 통과 |
| AC-11 | result-area.test.tsx "follows a seek and pause made inside the youtube player", "passes the playback status to the track list" | 통과 |
| AC-12 | result-area.test.tsx "keeps seeking and playing from the timeline" | 통과 |
| AC-13 | track-play-indicator.test.tsx "draws the %s tile" ×4, globals.test.ts "defines the equalizer animation in the theme" | 통과 |
| AC-14 | track-list.test.tsx "names and badges the row for %s", "toggles with Enter and Space like a click" | 통과 |
| AC-15 | result-header.test.tsx "counts untitled tracks as 곡명 미확인" + track-list·now-playing-card·job-view 기대 | 통과 |
| AC-16·17 | candidate-summary.test.tsx "summarises candidates, untitled tracks and how export treats them", "says whether recognition ran, or that it was not recorded"; result-area.test.tsx "places the candidate summary between the track heading and the search box" | 통과 |
| AC-18 | track-list.test.tsx "labels a detected singing candidate without a percentage" | 통과 |
| AC-19 | e2e result-playback-toggle.spec.ts "toggles a candidate between play, pause and resume" | 통과 |
| AC-20 | e2e result-playback-toggle.spec.ts "stills the equalizer for reduced motion and shows pause on touch" | 통과 |
| AC-21 | e2e result-layout-widths.spec.ts "fits 121 candidates at every width in both themes" | 통과 |
| AC-22·23 | topbar.test.tsx "keeps the server status and the email for lg and up so the top bar fits from 768px", "keeps the action group at the end of the top bar when the server status is hidden" | 통과 |
| T20 (R1·AC-1 `@5xl` 경계) | e2e home.spec.ts "shows the new home and opens a job from its row" | 통과 |

**3. 계약 대조** (contract.md ↔ 코드, `frontend/src` 기준)

| 계약 | 구현 | 판정 |
|---|---|---|
| 1.2 타입·`playerStatusFromYt`·`trackPressAction` | `lib/player.ts:2,5,7,10,18,37` | 일치 |
| 1.3 명령: seek = `seekTo(s,true)`+`playVideo()`, resume = `playVideo()`만, pause = `pauseVideo()`만 | `components/video-player.tsx:20-24` | 일치 |
| 1.4 상태 이벤트마다 `onPlaybackChange`, playing·buffering 동안 500ms 폴링, 언마운트 뒤 무시 | `video-player.tsx:10,16,34-50` | 일치 |
| 2 작업 목록 `@container`, `@5xl:` 표 배치, 제목 `line-clamp-2 [overflow-wrap:anywhere]`, "결과 보기 →" `hidden @5xl:inline` | `job-list.tsx:180,183,202,215,237` | 일치 |
| 2.1 썸네일 fluid `aspect-video h-auto w-full … object-cover` / 자리 상자 `aspect-video w-full` | `thumbnail.tsx:44,24` | 일치 |
| 2.2 결과 헤더 h1 자르지 않음 + `[overflow-wrap:anywhere]` | `result-header.tsx:62` | 일치 |
| 2.3 배지 `hidden lg:inline-flex`, 이메일 `hidden lg:flex` | `topbar.tsx:23,63` | 일치 |
| 2.4 동작 묶음 `ms-auto flex items-center gap-2 md:gap-3` | `topbar.tsx:50` | 일치 |
| 3 문구 "곡명 미확인", "곡명 입력 필요"·"곡명 미정" 없음(비테스트 `src` 검색 0) | `now-playing-card.tsx:16`, `result-header.tsx:65` | 일치 |
| 4 후보 안내 세 문구·"자동 식별 여부 미기록" | `candidate-summary.tsx:15,26,32` | 일치 |
| 5 "가창 감지", % 문구 없음 | `track-list.tsx:267` | 일치 |
| 6.1 `send`·`trackPressAction`·타임라인 `onSeek`·`playbackStatus` 전달 | `result-area.tsx:62,88,120` | 일치 |
| 6.2 이퀄라이저 `--animate-equalizer: equalizer 0.9s ease-in-out infinite`, 지연 0/150/300ms | `globals.css:75-76`, `track-play-indicator.tsx` (브라우저 실측 아래 4) | 일치 |
| 6.3 행 이름 "재생/일시정지/이어서 재생", 배지 "재생 중"·"일시정지됨", 재생 블록 `group` | `track-list.tsx:231,254,270,271` | 일치 |
| 7 API·DB 편집 없음 | 백엔드 diff 0 | 일치 |
| 3.1 설계 원칙 | `frontend` diff 추가 줄에 `any`·`as any`·`@ts-ignore`·`@ts-expect-error`·`eslint-disable` 0 | 일치 |

추가됨·다름·없음: 없음.

**4. 화면 확인** (Chromium, 고정 포트 직렬 창, 하네스 `.agent-reports/090-screens/harness.cjs`)

- 조건: 같은 WSL 격리 백엔드(매번 새 seed), 3초 합성 무음 wav 업로드 1건을 전·후가 공유, `/timeline` → 후보 121개(곡명 없음·긴 공백 없는 제목), `GET /jobs` → 결과 작업 + 090-T4 제목 픽스처, YouTube는 로컬 대역, localhost 밖 요청 abort(차단 기록 0). 전 = `9d066fb` frontend git archive 빌드, 후 = `0bf8b8f` 빌드.
- **스크린샷 96장씩**: `before/screens/`·`after/screens/<home|jobs|result>-<폭>-<light|dark>.png` — 3화면 × 320·375·390·768·1024·1280·1440·1920 × 2테마, 전체 페이지.

| 측정 | 전 `9d066fb` | 후 `0bf8b8f` |
|---|---|---|
| 문서 가로 넘침 | 768px 6장 모두 32px(배경 5의 상단바 결함), 나머지 0 | 48장 모두 0 |
| 테마 | `prefers-color-scheme` 일치, body light `rgb(255, 255, 255)` / dark `rgb(0, 0, 0)`, h1 `rgb(10, 10, 10)` / `rgb(250, 250, 250)`, PNG sha256 48개 모두 다름 | 같음 |
| 글꼴 | mono 10자 96.00px(JetBrains Mono), Pretendard loaded | 같음 |
| 콘솔·페이지 에러 | 0 | 0 |
| 키보드 | Space·Space·Enter가 매번 처음부터 재생(`seekTo(0,true)+playVideo` ×3), 이름 "제목 없음 재생" 유지 | 아래 통과 |
| 이퀄라이저 | 없음 | 아래 통과 |
| 편집 10초 | 통과 | 통과 |

- **키보드만(후, 1280 light)**: `/jobs` Tab 9번 → 첫 작업 행 `:focus-visible` 링 → Enter → 결과 → Tab 7번 → 첫 재생 블록(링) → Space "제목 없음 일시정지"·일시정지 아이콘 보임 → Space "제목 없음 이어서 재생" → Enter "제목 없음 일시정지". 대역 호출 `seekTo(0,true), playVideo, pauseVideo, playVideo`. 단계마다 포커스 링 보임.
- **이퀄라이저(후)**: 재생 중 막대 3개 `running`, 900ms, 지연 0/150/300ms, 반복 Infinity, `ease-in-out`, 1초 표본 scaleY 0.35~1. 버퍼링(상태 3) → `paused`·값 고정. 일시정지 → 막대 0·재생 아이콘. 모션 감소 → `animation-name: none` ×3.
- **편집 10초 + 재생(후, 390×844, 대역 4배속, 후보 121개)**: 6번 트랙 곡명 입력 포커스·값·캐럿(3)·`scrollY`·입력 top이 500ms 간격 20번 표본 내내 불변, 폴링 21회, 재생 1.4s → 42.7s로 1번 → 2번 트랙 전환, 10초 뒤 입력이 캐럿 자리에 들어감.
- **실제 YouTube 임베드: 확인 못 함** — 네트워크 허용 창이 없었다. 플레이어 안 직접 재생·일시정지·탐색·끝까지 재생 동기화는 로컬 대역(상태 이벤트 흉내)과 단위 테스트(AC-8·AC-11)로만 확인했다.

**5. 한계**

- 글꼴: JetBrains Mono(`next/font/google`)는 외부 요청 없이 090-T4 목(`local('Consolas')`)으로 빌드했다. 화면 확인은 CSS 청크의 그 `@font-face`를 091 일반 빌드가 만든 실제 woff2(latin·latin-ext, SHA-256 `1e06740a…`·`7db7affb…`)로 바꿔 내려 96.00px를 확인했다(Consolas면 87.97px). 실제 Google 빌드와 달리 키릴·그리스·베트남 부분집합·preload 링크가 없다. Playwright 46개는 목 그대로(Consolas)였고 mono 폭에 의존하는 단언은 없다.
- e2e 환경: 프론트·Chromium은 Windows, 백엔드는 WSL Ubuntu(`git archive 0bf8b8f`, `uv sync --frozen --offline` — 091의 sha256 검증된 uv·ffmpeg·캐시를 읽기 전용 복사, 외부 다운로드 0), `spawn` 시작 uvicorn. 단일 플랫폼 `pnpm test:e2e` 그대로가 아니고 리눅스 기본 fork도 아니다. Windows 백엔드의 `monitor.py:123` SIGINT 문제는 090 범위 밖 기존 결함으로 남는다.
- 정리: 소유 프로세스·리스너 0(Windows·WSL 3000/8000/8099), WSL 090 스크래치·스냅숏·세션 파일·빈 `data/e2e-mail` 삭제, Windows `data/e2e.db` SHA-256 전후 같음, 로그·JSON에 토큰 0, `git status` 깨끗.

### 태스크별 중간 기록 (090 전체 검증 아님 — 위 spec-verify가 최종)

- **T18 `c479b32`** (Claude 검토 + 브라우저 확인, 2026-12-22):
  - 코드: `topbar.tsx` 두 접두사만 바뀌었다(`hidden lg:inline-flex`, `hidden lg:flex`). 커밋 파일은 두 개, `agent_scope.py --range 0fffb7c..c479b32` 종료 0, 트레일러 `Task: 090-T18`·`Co-Authored-By: Codex`.
  - 전체 게이트: Vitest 79 files / 406 tests, 커버리지 100%(1294/1184/383/1132).
  - 브라우저(`.agent-reports/090-T18-browser/README.md`): 홈·`/jobs` × 768·800·900·1000·1023은 모두 `scrollWidth == clientWidth`이고 넘침 요소 0. 상단바 14개 폭 모두 넘침 0, PRO·로그아웃 문구 20px, 1023 숨김 / 1024 보임(배지 26px). `shell.spec.ts` 2/2 통과. 정렬 결함은 배경 6 → T19.
- **T4 `49c8608`** (Claude 독립 검토, 2026-12-22, 이번 검토는 브라우저·고정 포트 없이 저장된 근거만 확인):
  - 커밋된 blob `a80abdc2488065607b482683aad11416426f6179`가 보존본 `.agent-reports/090-T4-job-list-layout.spec.ts`의 `git hash-object`와 같다(`diff` 차이 없음). 단언 변경 없음.
  - 범위: `frontend/e2e/job-list-layout.spec.ts` 한 파일(+96). `agent_scope.py --range c479b32..49c8608` 종료 0. 트레일러 `Task: 090-T4`·`Co-Authored-By: Codex`, 훅 agent scope Passed.
  - Chromium(Playwright 1.63 설치본 153.0.8010.12), 글꼴 대체 없는 일반 빌드(`result.log`에 대체 줄 없음): 첫 실행 `1 passed (2.3m)`, GREEN `1 passed (1.1m)`.
  - `green.json`에 10단계(홈 320·375·390·768·1024·1280·1440·1920, `/jobs` 1024·1440)가 있다. 별도 스크린샷 실행도 `1 passed`(`.agent-reports/090-T4-replay/screenshots/` 10장).
  - 임시 가드: 제목 최소 너비 2000 → 홈 320px `job #1 title width` Expected ≥ 2000, Received 254로 실패(종료 1). 보존본 SHA-256 `47CFE6B4…BBE70`로 원복.
  - VERIFY: lint 0, typecheck 0, Vitest 406/406, 커버리지 100%(1294/1184/383/1132). 포트 3000·8000·8099는 단계마다 전후로 비어 있었다(`ports.log`). `data/setlister.db` 없음, `data/e2e.db`만 사용(`preflight.log`).
- **T19 `b3236ca`** (Claude 독립 검토 + 브라우저 확인, 2026-12-23, 고정 포트 단독 창, `.agent-reports/090-T19-browser/README.md`):
  - 코드: `topbar.tsx` 동작 묶음에 `ms-auto` 하나만 더했다(contract 2.4). 새 it이 AC-23을 로그인·401 양쪽에서 단언한다. 커밋 파일 두 개, `agent_scope.py --range 48e88f4..b3236ca` 종료 0, 트레일러 `Task: 090-T19`·`Co-Authored-By: Codex`.
  - Codex VERIFY 보고: lint·typecheck 0, Vitest 79 files / 407 tests, 커버리지 100%(1294/1184/383/1132). 이번 검토는 전체 게이트를 다시 돌리지 않았다.
  - `src/eslint-config.test.ts` 단독 forks 재확인(표준 30s, 수정 없음): 1 passed, 테스트 9,471ms(Duration 12.46s·13.29s 두 번). 단언은 맞고, 중단된 중복 실행의 56,749ms 실패는 경합 중 타임아웃이다(T18 VERIFY의 41,869ms와 같은 유형). 그 실행의 로그는 남아 있지 않다.
  - 브라우저(Chromium, 일반 빌드): 상단바 14개 폭 모두 묶음·로그아웃 right − header 내용 right = 0px, 넘침 0, 1023 숨김 / 1024 보임(배지 26px, left 차이 0), T18 기준 7개 폭 값 그대로. 768~1023은 704 고정에서 744~999(내용 끝)로 바뀌었다. 로그아웃 상태 `/`의 `로그인` 링크도 차이 0. 홈·`/jobs` × 768·800·900·1000·1023 넘침 0.
  - e2e: `shell.spec.ts` 2개와 T4 `job-list-layout.spec.ts`(blob `a80abdc…` 그대로) `3 passed (57.9s)`.
  - 포트 3000·8000·8099는 전후로 비어 있었고 `data/setlister.db` 없음, `data/e2e.db`만 사용.
- **T5 `604c8bd`** (Claude 독립 검토, 2026-12-23, 브라우저·고정 포트·전체 게이트 없이 범위 테스트만):
  - 코드: `track-list.tsx` 두 곳만 바뀌었다. 가창 배지 조건이 `confidence` 0~1에서 `method === "segment" && kind === "song"`으로, 문구가 "가창 감지"(`tabular-nums` 뺌, 나머지 클래스 그대로)로, 행 배지가 "곡명 미확인"(클래스 그대로)으로. contract 3절 첫 줄·5절과 글자 단위로 같다. 퍼센트 계산 코드는 남지 않았다.
  - 범위: 커밋 파일 두 개(`track-list.tsx`, `track-list.test.tsx`). `agent_scope.py --range 14dda90..604c8bd` 종료 0, 트레일러 `Task: 090-T5`·`Co-Authored-By: Codex`.
  - 테스트: 새 it 두 개가 AC-18(segment 0.134 → "가창 감지", confidence null인 segment도 표시, manual·chapter 없음, `/가창 \d+%/` 0개)과 AC-15 행 배지를 단언한다. 옛 "valid confidences" it은 계약에서 사라진 동작이라 대체됐다. 나머지 기존 변경은 tasks.md "기존 테스트 변경" 표의 문구 치환뿐이고, 편집·삭제·추천 확정 테스트와 "제목 없음 재생/수정/삭제" 접근성 이름 단언은 그대로다.
  - RED는 Codex 보고(`.agent-reports/090-T5.md`, 2 failed / 38 skipped)로 확인했다. 새 문구가 이전 코드에 없었으므로 RED는 성립한다. 이번 검토는 제품 파일을 되돌려 재현하지 않았다.
  - 재실행(Node v22.24.0, `corepack pnpm@10.30.1`, forks·단일 워커): `track-list.test.tsx` 40 passed. 같은 파일만으로 `track-list.tsx` 커버리지 100%(구문 107·분기 111·함수 27·라인 94).
  - Codex 전체 VERIFY 보고(`.agent-reports/090-T5-coverage.log`): Vitest 79 files / 408 tests, 100%(1294/1183/383/1132). 분기가 1184→1183으로 준 것은 confidence 범위 조건 제거 때문이다.
  - 남은 "곡명 미정"(`result-header.tsx:65`, `now-playing-card.tsx:16`)은 T6 범위다. 제품 코드 어디에도 가창 퍼센트 문구는 없다.
- **T6 `41ceaf2`** (Claude 독립 검토, 2026-12-23, 브라우저·고정 포트·전체 게이트 없이 범위 테스트만):
  - 코드: `result-header.tsx`의 "곡명 미정 {n}개" → "곡명 미확인 {n}개", `now-playing-card.tsx`의 `track.title ?? "곡명 미정"` → `"곡명 미확인"` 두 줄만 바뀌었다. contract 3절 표 둘째·셋째 줄과 글자 단위로 같고, 클래스·`untitledCount > 0` 조건·헤더 제목 대체 "제목 없음"·트랙 행 aria "제목 없음 재생/수정/삭제"·region 이름("작업 요약", "지금 재생 중", "분석 결과")은 그대로다.
  - 범위: 커밋 파일 여섯 개 — 제품 두 개(`result-header.tsx`, `now-playing-card.tsx`)와 테스트 네 개(`result-header.test.tsx`, `now-playing-card.test.tsx`, `job-view.test.tsx`, `result-area.test.tsx`). tasks.md "기존 테스트 변경" 표의 T6 두 줄과 일치한다(`result-header.test.tsx`의 실제 줄은 표의 42·114·117·125가 아니라 43·139·142·150(it 이름은 125)으로 밀려 있었을 뿐 대상 단언은 같다). `agent_scope.py --range 318e66d..41ceaf2` 종료 0(Windows에서는 `PYTHONUTF8=1` 필요), 트레일러 `Task: 090-T6`·`Co-Authored-By: Codex`.
  - 테스트: `it("counts untitled tracks as 곡명 미확인", …)`이 0개(문구 없음)·2개·1개를 단언하고, `job-view`는 후보 이름 저장 뒤 2개 → 1개로 줄어드는 셈을, `now-playing-card`·`result-area`는 곡명 없는 트랙 재생 시 카드 문구를 단언한다. 새 동작 없이 문구 치환뿐이다.
  - RED는 Codex 보고(`.agent-reports/090-T6.md`, 5 failed / 61 passed)로 확인했다. 이번 검토는 제품 파일을 되돌려 재현하지 않았다.
  - 재실행(Node v22.24.0, `corepack pnpm@10.30.1`, forks·단일 워커): 네 파일 66 passed.
  - Codex 전체 VERIFY 보고(`.agent-reports/090-T6-coverage.log`): lint·typecheck 통과, Vitest 79 files / 408 tests, 100%(1294/1183/383/1132) — T5와 같은 수치(문구만 바뀜).
  - `frontend/src`·`frontend/e2e`에 "곡명 미정"이 더 없고, "곡명 입력 필요"는 `track-list.test.tsx:162`의 부재 단언에만 남는다. AC-15 세 위치(행 배지 T5, 헤더·지금 재생 카드 T6)가 모두 충족됐다. `docs/erd.md`의 "곡명 미정 후보"는 데이터 설명이라 화면 문구 범위 밖이다.
  - T7 준비: 선행 조건 없음. `candidate-summary.tsx`는 아직 없고(새 파일), contract 4절 문구·`@/lib/tracks`의 `Track` 타입으로 바로 인계할 수 있다.
- **T7 `cf758db`** (Claude 독립 검토, 2026-12-23, 브라우저·고정 포트·전체 게이트 없이 범위 테스트만):
  - 코드: 새 파일 `candidate-summary.tsx` 하나. 셈 두 줄(`kind === "song" && method === "segment"`, `kind === "song" && title === null`)·둘 다 0이면 `null`·`section aria-label="후보 안내"`와 클래스·`<strong className="text-on-surface">`·식별 문구 세 갈래·`untitled > 0`일 때 입력·내보내기 두 줄이 contract 4절과 글자 단위로 같다. 반환 타입은 추론(`JSX.Element | null`)이다.
  - 내보내기 문구는 실제 동작과 맞다: `export.ts:35` `formatComment`(댓글·TXT 공용)가 `title === null`을 빼고, `toCsv`는 `title ?? ""`로 모든 트랙을 넣는다.
  - 범위: 커밋 파일 정확히 두 개(새 파일 `candidate-summary.tsx`, `candidate-summary.test.tsx`). `agent_scope.py --range c203c6c..HEAD` 종료 0, 트레일러 `Task: 090-T7`·`Co-Authored-By: Codex`.
  - 테스트: AC-16 — 후보 3개(챕터·수동 입력 곡 제외)·미확인 2개 문구·네 줄 순서와 클래스, 수동 입력 곡만 미확인인 경우(0개·1개), 빈 목록과 "챕터+제목 있는 수동 곡"에서 아무것도 안 그림. AC-17 — true/false/null 세 문구, 미확인 0개면 두 줄만.
  - RED는 Codex 보고(`.agent-reports/090-T7.md`, `./candidate-summary` 해석 실패)로 확인했다. 새 파일이라 되돌려 재현하지 않았다.
  - 재실행(Node v22.24.0, `corepack pnpm@10.30.1`, forks·단일 워커): `candidate-summary.test.tsx` 3 passed.
  - Codex 전체 VERIFY 보고(`.agent-reports/090-T7.md`): lint·typecheck 통과, Vitest 80 files / 411 tests, 100%(1302/1197/386/1137) — T6보다 파일 1·테스트 3 늘었다.
  - T8 분리: `frontend/src`에서 `CandidateSummary`·`recognitionEnabled`는 새 두 파일에만 있다. `result-area.tsx`·`job-view.tsx`는 바뀌지 않았다.
  - T8 준비: 선행 조건(T7) 충족. 넣을 자리는 `result-area.tsx:77-80` 트랙 제목 `h2` 바로 뒤·`:81` 검색 `div.relative` 앞이고, `Props`에 `recognitionEnabled?: boolean | null`(기본 `null`)을 더하면 된다. 바로 인계할 수 있다.
- **T8 `21da402`** (Claude 독립 검토, 2026-12-23, 브라우저·고정 포트·전체 게이트 없이 범위 테스트만):
  - 코드: `result-area.tsx`에 `CandidateSummary` import, `Props.recognitionEnabled?: boolean | null`(구조 분해 기본값 `null`), 트랙 제목 `h2` 바로 뒤·검색 `div.relative` 앞에 `<CandidateSummary tracks={tracks} recognitionEnabled={recognitionEnabled} />` 한 줄. contract 4절 마지막 줄(자리·props·기본값)과 같다. 후보·미확인이 모두 0이면 `CandidateSummary`가 `null`을 돌려 제목 다음이 곧 검색창이 된다(빈 자리 없음, 0건 동작은 T7 테스트가 단언).
  - 범위: 커밋 파일 정확히 두 개(`result-area.tsx`, `result-area.test.tsx`). `agent_scope.py --range 5734b2f..HEAD` 종료 0(`PYTHONUTF8=1`), 트레일러 `Task: 090-T8`·`Co-Authored-By: Codex`. `job-view.tsx`는 바뀌지 않았고 `ResultArea`에 `recognitionEnabled`를 넘기지 않으므로 지금 화면은 "자동 식별 여부 미기록"이다(실제 값 출처는 조율 항목).
  - 테스트: `it("places the candidate summary between the track heading and the search box", …)` — `heading.nextElementSibling`이 `region "후보 안내"`, 그 다음 형제가 검색창의 부모 `div`, 안내 안에 "자동 식별 여부 미기록". `true`/`false` 전달은 prop을 그대로 넘기는 한 줄이라 `result-area`에서 따로 단언하지 않고, 세 문구는 T7 `candidate-summary.test.tsx`가 덮는다.
  - RED는 Codex 보고(`.agent-reports/090-T8.md`, region 부재로 1 failed)로 확인했다. 이번 검토는 되돌려 재현하지 않았다.
  - 재실행(Node v22.24.0, `corepack pnpm@10.30.1`, forks·단일 워커): `result-area.test.tsx` 14 passed.
  - Codex 전체 VERIFY 보고(`.agent-reports/090-T8.md`): lint·typecheck 통과, Vitest 80 files / 412 tests, 100%(1302/1198/386/1137) — T7보다 테스트 1·브랜치 1(기본값) 늘었다.
  - AC-16·AC-17: T7(컴포넌트)·T8(결과 화면 자리·전달 경로)로 단위 범위가 채워졌다. 실제 백엔드 화면 확인은 AC-19(e2e, T16/T17)에 남는다.
  - T9 준비: 선행 조건 없음(T8과 독립). `frontend/src/lib/player.ts`·`player.test.ts`는 아직 없고(새 파일), contract 1.2의 타입·`playerStatusFromYt` 대응표(AC-6)로 바로 인계할 수 있다. `trackPressAction`은 T10이다.
- **T9 `a8c7392`** (Claude 독립 검토, 2026-12-23, 브라우저·설치·전체 게이트 없이 범위 테스트만):
  - 코드: 새 파일 `player.ts`의 `PlayerStatus`·`Playback`·`INITIAL_PLAYBACK`(`{ status: "loading", time: null }`)·`PlayerCommand`(seek·resume·pause, 모두 `nonce`)·`TrackPressAction`과 주석이 contract 1.2와 글자 단위로 같다. `playerStatusFromYt`는 `switch`로 `-1·0·1·2·3·5 → unstarted·ended·playing·paused·buffering·cued`, `default → null`(반환 `PlayerStatus | null`). `any`·`@ts-ignore` 없음.
  - T10 분리: `trackPressAction`은 아직 없다(`frontend/src` 전체에 정의·사용 없음). 새 타입은 아직 어디서도 import하지 않는다(T11~T13).
  - 범위: 커밋 파일 정확히 두 개(새 파일 `player.ts`, `player.test.ts`). `agent_scope.py --range f6244c0..HEAD` 종료 0, 트레일러 `Task: 090-T9`·`Co-Authored-By: Codex`. `.agent-reports/090-T9.md`는 `.gitignore:34`로 무시된다.
  - 테스트: `it("names every YouTube player state and ignores unknown codes", …)` — 여섯 코드 전부와 미등록 `4`·`99 → null`(AC-6).
  - RED는 Codex 보고(`.agent-reports/090-T9.md`, `./player` 모듈 없음으로 import 실패)로 확인했다. 새 파일이라 되돌려 재현하지 않았다.
  - 재실행(Node v22.24.0, `corepack pnpm@10.30.1`, forks·단일 워커): `player.test.ts` 1 passed, `player.ts` 커버리지 100%(9/7/1/9).
  - Codex 전체 VERIFY 보고(`.agent-reports/090-T9.md`): lint·typecheck 통과, Vitest 81 files / 413 tests, 100%(1311/1205/387/1146) — T8보다 파일 1·테스트 1 늘었다. 첫 전체 실행은 대기 지시로 중단됐고 승인 뒤 처음부터 다시 돌려 통과했다고 적혀 있다.
  - T10 준비: 선행 조건(T9 타입) 충족. 같은 두 파일(`player.ts`·`player.test.ts`)에 contract 1.2 `trackPressAction` 표(다른 트랙/null → start, 같은 트랙 playing·buffering → pause, paused → resume, ended·cued·unstarted·loading → start)를 `it.each`로 더하면 된다. `activeTrackId` 계산은 T13. 바로 인계할 수 있다.
- **T10 `000f29b`** (Claude 독립 검토, 2026-12-23, 브라우저·설치·전체 게이트 없이 범위 테스트만):
  - 코드: `trackPressAction(trackId, activeTrackId: number | null, status: Playback["status"]): TrackPressAction` 시그니처가 contract 1.2와 같다. 본문은 `trackId !== activeTrackId → "start"`(null 포함), `playing·buffering → "pause"`, `paused → "resume"`, 나머지(`ended·cued·unstarted·loading`) → `"start"`로 1.2 표 네 줄과 그대로 대응한다. `any`·`@ts-ignore` 없음.
  - T9 불변: `a9d3da0..HEAD`에서 `playerStatusFromYt`·타입·`INITIAL_PLAYBACK`은 한 글자도 바뀌지 않았다. 테스트 파일은 import 한 줄과 새 `it.each`만 더했고 기존 T9 테스트는 그대로다.
  - 테스트: `it.each`의 일곱 상태(`playing·buffering·paused·ended·cued·unstarted·loading` = `Playback["status"]` 전부)마다 같은 트랙(1,1)·다른 트랙(1,2)·null(1,null) 세 조합 → 21개 조합 전부 단언(AC-7). 같은 트랙 기대값은 pause 2·resume 1·start 4, 다른/null은 모두 start. 사소한 점: 테스트 이름에 `%s`가 없어 일곱 케이스가 같은 이름으로 찍힌다(태스크가 정한 이름이라 그대로 둔다).
  - 범위: 커밋 파일 정확히 두 개(`frontend/src/lib/player.ts`, `player.test.ts`). `agent_scope.py --range a9d3da0..HEAD` 종료 0, 트레일러 `Task: 090-T10`·`Co-Authored-By: Codex`. `.agent-reports/090-T10.md`는 `.gitignore:34`로 무시된다.
  - RED는 Codex 보고(`trackPressAction is not a function`, 7 failed | 1 skipped)로 확인했다. 함수 추가만이라 되돌려 재현하지 않았다.
  - 재실행(Node v22.24.0, `corepack pnpm@10.30.1`, forks·단일 워커): `player.test.ts` 8 passed(T9 1 + T10 7), `player.ts` 커버리지 100%(16/15/2/13).
  - Codex 전체 VERIFY 보고(`.agent-reports/090-T10.md`): lint·typecheck 통과, Vitest 81 files / 420 tests, 100%(1318/1213/388/1150) — T9보다 테스트 7, 구문 7·분기 8·함수 1·라인 4 늘었고 이는 `player.ts` 증가분(7/8/1/4)과 맞는다.
  - T11 준비: 선행 조건(T9의 `Playback`·`PlayerCommand`) 충족, T10과는 독립. 현재 `video-player.tsx`는 `seekRequest`·`onTimeUpdate` props, 호출부는 `result-area.tsx:77-78`, `youtube.ts`에 `pauseVideo` 없음 — 태스크가 적은 세 소스 그대로다. 바로 인계할 수 있다.
- **T11 사전 검토 STOPPED (`efd1ed6`, `.agent-reports/090-T11.md`)** (Claude 설계 보정, 2026-12-23, 실행 없이 정적 확인):
  - 원인 확인: contract 1.4의 필수 `YtPlayer.pauseVideo(): void`를 더하면 `onReady({ target })`(`youtube.ts:38`, `target: YtPlayer`)에 넘기는 기존 대역이 메서드를 빠뜨려 typecheck가 깨진다. Codex가 지목한 `result-area.test.tsx:36`·`job-view.test.tsx:88` 외에, `window.YT.Player: new (…) => YtPlayer`에 클래스를 넣고 `{ target: this }`를 넘기는 e2e 스텁 네 개(`video-player`·`segment-timeline`·`segment-waveform`·`submit.spec.ts`)도 같은 이유로 깨진다(tsconfig `**/*.ts`가 e2e를 포함, 별도 e2e tsconfig 없음). `video-player.test.tsx`는 이미 T11 범위다.
  - 보정: tasks.md T11 `테스트:`에 여섯 파일을 더하고 메모 "대역 보강"에 파일별 정확한 한 줄(`pauseVideo: vi.fn()` / 상태 2 보냄 / `dataset.playing = "false"`)만 허용했다. 필수 타입·RED·기존 단언·T11 테스트 이름은 그대로. T12(video-player만)·T13(result-area 285-319 토글 기대)과 겹치지 않는다 — T13은 T11이 더한 `pauseVideo` 대역을 그대로 쓴다.
- **T11 두 번째 사전 검토 STOPPED (`dc98a09`, `.agent-reports/090-T11.md` 두 번째 항목)** (Claude 설계 보정, 2026-12-23, 실행 없이 정적 확인):
  - 원인 확인: 지금 `video-player.tsx:49-53`은 상태 이벤트에서 `getCurrentTime()`을 읽지 않고 PLAYING 동안 500ms 틱에서만 읽는다. AC-8·contract 1.4는 상태 이벤트마다 그 자리에서 읽으므로 `result-area.test.tsx:322-329`(playing → 500ms → paused → 1500ms)의 호출은 1회가 아니라 3회(playing 즉시·500ms 폴링·paused 즉시)다. 314·319행 클릭은 `seekTo`·`playVideo`만 부르고 이 대역의 `playVideo`는 상태 이벤트를 보내지 않으므로 앞선 호출은 0회. 또 `:184`·`:233`·`:324`·`:327`·`:341`의 상태 이벤트가 이제 곧바로 `setPlayback`을 부르므로 `act` 밖 갱신이 된다.
  - 다른 소비자 점검: `job-view.test.tsx`는 상태 이벤트를 보내지 않음. e2e 네 파일은 `getCurrentTime` 횟수를 세지 않고(`toContainEqual`·`some`·`find`), 즉시 보고가 "재생 중"·NOW PLAYING을 더 일찍 보여 줄 뿐이라 기대가 그대로다. `video-player.test.tsx`의 언마운트 뒤 `getCurrentTime` 0회 단언은 T11이 유지한다(`cancelled` 확인 먼저). 즉시 보고 값은 폴링과 같은 mock 값이라 `:186` 25%·`:235-237`·`:330`·`:343-347` 단언은 그대로 통과해야 한다.
  - 보정: tasks.md T11 메모 "result-area 기대 보정"에 이 파일의 허용 변경을 못박았다 — 상태 이벤트 호출 다섯 곳 `act(() => …)` 감싸기, `:329` `toHaveBeenCalledOnce()` → `toHaveBeenCalledTimes(3)`, 그리고 앞 보정의 `pauseVideo: vi.fn()` 한 줄. 그 밖 단언·이름·개수·mock 순서 그대로, 느슨한 단언으로 바꾸지 않음. "기존 테스트 변경" 표에 한 줄 더함. 필수 `pauseVideo`·RED 테스트 이름·T12·T13 범위 그대로. 참고: T13 표의 `result-area.test.tsx:285-319`는 지금 줄 번호로 298-331이다(T13 인계 때 확인, 이번에는 고치지 않음).
- **T11 `7b408f7`** (Claude 독립 검토, 2026-12-23, 브라우저·설치·포트·전체 게이트 없이 범위 테스트만, 기준 `01857a0` AC-8·contract 1.4):
  - 범위: 커밋 파일 정확히 열 개 — 소스 3(`video-player.tsx`·`lib/youtube.ts`·`result-area.tsx`), 자기 테스트 `video-player.test.tsx`, 대역 6(`result-area.test.tsx`·`job-view.test.tsx`·e2e `video-player`·`segment-timeline`·`segment-waveform`·`submit.spec.ts`). `agent_scope.py --range 01857a0..7b408f7` 종료 0, 트레일러 `Task: 090-T11`·`Co-Authored-By: Codex`. `.agent-reports/090-T11.md`는 `.gitignore:34`로 무시된다.
  - 코드(contract 1.4): props `command`·`onPlaybackChange`, effect 의존성 `[videoId, onPlaybackChange]`. `onStateChange`는 `cancelled` 확인 → `playerStatusFromYt` null이면 무시(폴링도 유지) → `clearInterval` → 아직 시각을 보낸 적 없는 `unstarted`·`cued`는 `time: null` → 그 밖은 그 자리에서 `getCurrentTime()`으로 보고, `playing`·`buffering`만 `POLL_MS` 500 폴링. `hasTime`은 effect 지역 변수라 `videoId`가 바뀌면 초기화된다. 정리 함수는 폴링 해제·`destroy()`·보관 명령·nonce 초기화 그대로. 언마운트 뒤 이벤트는 `cancelled`가 `getCurrentTime()`보다 먼저라 읽기 0회. `command`는 `seek`일 때만 기존 `seekTo(s,true)+playVideo()` — `resume`·`pause` 실행·`pendingSeek` 일반화는 없다(T12). `result-area.tsx`는 호출부 이름만(`INITIAL_PLAYBACK`, `playback.time`, `seek` 명령 생성) — 낙관적 갱신·토글 없음(T13). `youtube.ts`는 필수 `pauseVideo(): void` 한 줄, `PlayerState`는 넓히지 않았다. `any`·`@ts-ignore`·`?` 완화 없음.
  - 대역: 여섯 파일 모두 메서드 한 줄만 — 단위 둘은 `pauseVideo: vi.fn()`, e2e 셋은 `pauseVideo() { this.options.events.onStateChange?.({ data: 2 }); }`, `submit.spec.ts`는 `this.iframe.dataset.playing = "false"`. `YtCall`·`__ytCalls`·다른 줄 그대로.
  - `result-area.test.tsx`: 허용 변경과 정확히 같다 — `pauseVideo` 한 줄, 상태 이벤트 다섯 곳(`:184`·`:233`·`:324`·`:327`·`:341`) `act` 감싸기, `:329` `toHaveBeenCalledTimes(3)`. 이름·개수·mock 순서·`:186`·`:235-237`·`:330`·`:343-347` 단언 그대로. 사소한 점: `:324` 주석 "onTimeUpdate receives 150 via the first poll tick"은 이제 즉시 보고라 낡았지만 "주석 그대로" 지시를 따른 것이고 T13이 이 테스트를 다시 쓴다.
  - 새 테스트: -1·5 첫 보고 `time: null`·`getCurrentTime` 0회 → playing 즉시 12 → 499ms에 알 수 없는 코드 99(호출 수 3 유지) → 500ms 정확히 13 → buffering 즉시 40·폴링 41 → paused 즉시 42·2000ms 동안 7회 유지 → playing·ended 즉시 60·2000ms 동안 9회 유지 → 시각을 보낸 뒤 cued는 `time: 0` → playing 뒤 언마운트·2000ms 11회 유지. AC-8의 playing·paused·buffering·ended 전부와 null 무시·폴링 경계를 단언한다. 기존 seek 두 테스트는 새 props로만 옮겼고 언마운트 테스트의 `getCurrentTime` 0회 단언 유지. 첫 테스트 끝의 `vi.useRealTimers()` 삭제는 `afterEach`가 같은 일을 하므로 문제없다.
  - RED는 Codex 보고(첫 `unstarted`에 콜백 없음, 1 failed | 6 skipped)로 확인했다. 되돌려 재현하지 않았다.
  - 재실행(Node v22.24.0, `corepack pnpm@10.30.1`, forks·단일 워커): `video-player.test.tsx`·`result-area.test.tsx`·`job-view.test.tsx` 3 files / 56 passed, act 경고 0. 범위 커버리지: `video-player.tsx` 100%(전부 덮인 파일은 표에서 생략). `result-area.tsx:117`(`TrackForm` `onAdded`)은 이 두 파일만으로는 안 덮이지만 T11과 무관하고 전체 실행에서 덮인다.
  - Codex 전체 VERIFY 보고(`.agent-reports/090-T11.md`·`090-T11-verify.log`): lint·typecheck 통과, Vitest 81 files / 420 tests(테스트 하나를 교체해 개수 그대로), 100%(1329/1222/388/1160) — T10보다 구문 11·분기 9·라인 10 늘고 함수 그대로다. e2e는 지시대로 실행하지 않았다(대역 네 파일은 lint·typecheck로만 확인).
  - T12 준비: 선행 조건 충족. 손댈 곳은 `video-player.tsx:21` `pendingSeek`(seek 전용 타입)·`:43-46` `onReady` 실행·`:78-87` 명령 effect(`kind !== "seek"`면 반환) — 이를 `PlayerCommand` 전체 보관·종류별 실행(1.3 표)으로 넓히면 된다. 기존 `video-player.test.tsx:108`("seeks and plays when the seek request's nonce changes")·`:127`("keeps only the latest seek until the player is ready…")은 T12의 새 두 테스트와 겹치므로, 인계 때 "새 테스트로 교체하거나 그대로 둔다" 중 하나를 메모에 적어 준다(지금 메모에는 없다). 바로 인계할 수 있다.
  - T13 참조: "기존 테스트 변경" 표의 `result-area.test.tsx:285-319`는 지금 `:298-331`("seeks the stubbed player on a track click…")이라 이번에 고쳤다. 트랙 클릭은 `result-area.tsx:110-114` `onPlay`, `seek`은 `:54`. 나머지 T13 메모에는 줄 번호가 없다.
- **T12 `5bab443`** (Claude 독립 검토, 2026-12-23, 브라우저·설치·포트·전체 게이트 없이 범위 테스트만, 기준 `17532c7` AC-9·contract 1.3·1.4):
  - 범위: 커밋 파일 정확히 두 개(`video-player.tsx`·`video-player.test.tsx`). `agent_scope.py --range 17532c7..5bab443` 종료 0, 트레일러 `Task: 090-T12`·`Co-Authored-By: Codex`. `.agent-reports/090-T12.md`는 `.gitignore:34`로 무시된다.
  - 코드(1.3 표): `runCommand` 하나를 즉시 실행(명령 effect)과 준비 시 실행(`onReady`)이 함께 쓴다 — `pause`는 `pauseVideo()`만 하고 반환, `seek`은 `seekTo(s,true)` 뒤 `playVideo()`, `resume`은 `playVideo()`만(seekTo 없음). `pendingSeek`(seek 전용)는 `pendingCommand: PlayerCommand | null`로 넓혔다. 명령 effect는 `!command`·같은 nonce면 반환 → `lastNonce` 갱신 → 플레이어가 있으면 실행, 없으면 마지막 하나만 보관(덮어쓰기). `onReady`는 `cancelled` 확인 뒤 보관 명령을 한 번 실행하고 비운다. 정리 함수는 폴링 해제·`destroy()`·`playerRef`·보관 명령·`lastNonce` 초기화 그대로. 상태 구독(T11)은 건드리지 않았다. `any`·`@ts-ignore` 없음.
  - 테스트: `it.each` "runs each command once by nonce" — 준비 뒤 seek·resume·pause 각각 nonce 1·2를 두 번씩 다시 그려도 nonce마다 한 번, seek는 `(42,true)`이고 `seekTo`가 `playVideo`보다 먼저(`invocationCallOrder`), resume은 seekTo 0·pause 0, pause는 seekTo·playVideo 0. "keeps only the latest command until the player is ready" — 준비 전 seek→resume→pause 중 마지막 pause만 준비 때 1회, seekTo·playVideo 0, 같은 nonce 재렌더·두 번째 `onReady`에서 반복 없음. 기존 seek 회귀 두 테스트(`:108`·`:127`)와 언마운트 테스트는 그대로 남겼다(교체하지 않음). 사소한 점: `it.each` 세 경우가 같은 이름이라 실패 시 어느 명령인지 이름으로 구분되지 않는다(고치지 않음).
  - RED는 Codex 보고(3 failed | 1 passed | 7 skipped — seek 경우는 기존 경로로 통과, resume·pause·준비 전 pause가 0회)로 확인했다. 되돌려 재현하지 않았다.
  - 재실행(Node v22.24.0, `corepack pnpm@10.30.1`, forks·단일 워커, 이 파일만): `video-player.test.tsx` 11 passed, `video-player.tsx` 100%(구문 59/59·분기 31/31·함수 9/9·라인 52/52). `onReady`의 보관 명령 없음 분기는 `it.each`(준비 때 command null)가 덮는다.
  - Codex 전체 VERIFY 보고(`.agent-reports/090-T12.md`): lint·typecheck 통과, Vitest 81 files / 424 tests(+4 = 새 `it.each` 3 + 1), 100%(1332/1226/389/1162). e2e·브라우저는 지시대로 실행하지 않았다.
  - T13 준비 — **인계 전 메모 보정 필요**: 선행(T10 `trackPressAction`, T11 `command`·`onPlaybackChange`, T12 명령 실행)은 모두 충족했고 줄 번호(`result-area.tsx:54` `seek`, `:110-114` `onPlay`, `result-area.test.tsx:298` 테스트)도 그대로다. 그러나 AC-11("B가 '일시정지됨'으로 표시")과 "기존 테스트 변경" 표의 T13 줄("'일시정지됨' 표시로")은 행 배지 "일시정지됨"을 요구하는데, 그 배지는 `TrackList`가 `playbackStatus`를 받아야 나오고(contract 6.3 표·AC-14) T13 메모는 그 전달을 T15로 미룬다. T13 단독으로는 이 단언을 통과시킬 수 없다. 보정안 둘 중 하나를 총괄이 고른다: (가) T13 메모에 "T13은 AC-10·12와 AC-11의 플레이어 호출(seekTo 없는 이어 재생)·강조만 단언하고 '일시정지됨' 배지 단언은 T15로 옮긴다"를 적고 T15 테스트에 AC-11 배지를 더한다, (나) T15를 T13 앞으로 옮기거나 T13에서 `playbackStatus` 한 줄 전달을 허용한다(T15 수정 파일과 겹침). (가)가 범위가 작다.
- **T13 인계 전 보정** (Claude 설계 보정, 2026-12-23, 기준 `bb2df7c`, 총괄 (가) 선택 — 코드·테스트 변경 없음):
  - 순서 T13 → T14 → T15 그대로. AC 문구·화면 문구는 바꾸지 않았다. AC-11을 두 태스크로 나눴다: T13은 플레이어 쪽(YouTube 안 탐색·일시정지 뒤 B가 "지금 재생 중" 카드·행 강조를 받고, B 누름이 seekTo 없이 `playVideo`), T15는 표시 쪽(B 행 "일시정지됨"·"B 이어서 재생", A 배지 없음).
  - T13은 `TrackList`에 `playbackStatus`를 넘기지 않고 `track-list.*`를 바꾸지 않는다. 새 `it` 셋(토글, YouTube 안 탐색, 타임라인+낙관적 갱신)만 `result-area.test.tsx` 끝에 더하고 **기존 테스트는 바꾸지 않는다** — `:298-331`의 두 클릭은 상태 이벤트 전(`loading` → `start`)이라 그대로 통과하고, `:330` "재생 중" 유지 회귀 단언은 T15까지 남는다. 새 테스트는 재생 블록을 `^{제목} (?:재생|일시정지|이어서 재생)$` 정규식으로 찾고 배지 문구를 단언하지 않아 T15 뒤에도 바뀌지 않는다.
  - T15는 `playbackStatus` 전달 한 줄과 `it("passes the playback status to the track list", …)`에 AC-11 표시를 더하고, 기존 변경은 `:330` 한 줄을 "일시정지됨" 있음·"재생 중" 없음 두 줄로 바꾸는 것뿐이다.
  - 앞 기록(T11 보정·T11 준비)의 "T13이 `:298-331`(옛 `:285-319`)을 토글 기대로 다시 쓴다"는 이 보정으로 대체한다 — T13은 그 테스트를 바꾸지 않는다. tasks.md AC 표·"기존 테스트 변경" 표·T13·T15 메모를 함께 고쳤다.
  - 다른 T13 막힘 점검: 선행(T10~T12) 충족, `result-area.tsx:54`·`:80`·`:110-114`와 `result-area.test.tsx:160`·`:298` 줄 번호 그대로. 낙관적 갱신이 기존 테스트를 깨지 않는다(`:160`은 시각 300이 기본 트랙 100~200 밖이고 트랙 클릭은 `loading`, `:298`도 `loading`). `job-view.test.tsx`는 트랙을 누르지 않는다. e2e(`video-player.spec.ts:74`·`submit.spec.ts:98`)는 트랙을 한 번만 누른다. 단위 대역 `pauseVideo`·`playVideo`는 상태 이벤트를 보내지 않으므로 테스트가 직접 보낸다. **T13 인계 가능.**
- **T13 `bb65e87`** (Claude 독립 검토, 2026-12-23, 브라우저·설치·포트·전체 게이트 없이 범위 테스트만, 기준 `a02424d` AC-10·AC-11 플레이어 쪽·AC-12·contract 6.1):
  - 범위: 커밋 파일 정확히 두 개(`result-area.tsx`·`result-area.test.tsx`). `track-list.*`·`job-view.test.tsx` 변경 없음. `agent_scope.py --range a02424d..bb65e87` 종료 0, 트레일러 `Task: 090-T13`·`Co-Authored-By: Codex`. `.agent-reports/090-T13.md`(와 Codex가 남긴 `090-T13-previous.diff`)는 `.gitignore:34`로 무시된다.
  - 코드(6.1, `playbackStatus` 전달 줄만 뺌): `seek`을 `send(c)`로 바꿨다 — nonce 이전 +1, `seek`이면 `setPlayback(p => ({ ...p, time: c.seconds }))`(낙관적 시각, `status`는 그대로라 YouTube 이벤트로만 바뀐다). `playTrack`은 `trackPressAction(track.id, nowPlaying?.id ?? null, playback.status)` → `start`면 트랙 시작 seek, 아니면 `pause`·`resume` 명령. 타임라인 `onSeek={(s) => send({ kind: "seek", seconds: s })}`, `onPlay={videoId === null ? undefined : playTrack}`. `TrackList`에 `playbackStatus`를 넘기지 않았다(T15). `NowPlayingCard`·`nowPlayingTrackId`는 그대로 `nowPlaying` 기준. `any`·`@ts-ignore` 없음.
  - 테스트: 마지막 기존 `it` 뒤에 헬퍼 둘(`setupPlayback`: 트랙 A 100~200·B 200~300, 준비 대기, `state(data, time)`이 `getCurrentTime` 값을 정하고 `act`로 상태 이벤트; `playButton`: `^{제목} (?:재생|일시정지|이어서 재생)$`)과 새 `it` 셋만 더했다. 기존 줄 삭제·수정 0(diff에 `-` 줄 없음).
    - 토글(AC-10): A → `seekTo(100,true)`+`playVideo` 1회·seekTo가 먼저 → 상태 1·150에서 A → `pauseVideo` 1회, seekTo·playVideo 그대로 → 상태 2에서 A → `playVideo` 2회, seekTo 1회 → 상태 1에서 B → `seekTo(200,true)`, `playVideo` 3회, 두 번째 seekTo가 세 번째 playVideo보다 먼저.
    - YouTube 안 탐색(AC-11 플레이어 쪽): A → 상태 1·150 → 3·250 → 2·250 → "지금 재생 중" 영역에 B, B `<li>`만 `border-secondary` → B 누름 → `playVideo` 2회, seekTo는 `(100,true)` 1회 그대로, `pauseVideo` 0회.
    - 타임라인(AC-12 + 낙관적 갱신): 상태 2·150에서 막대 400px의 x=100 클릭 → `seekTo(300,true)`+`playVideo`, `pauseVideo` 0회, 이벤트 없이 커서 `left` 25%. 이어 상태 1·150에서 B → 곧바로 B → `pauseVideo` 1회, seekTo 호출 `[[300,true],[200,true]]`(B 시작 seek 1회뿐).
    - 배지 문구("재생 중"·"일시정지됨")와 재생 블록의 정확한 이름은 단언하지 않는다 — T15 범위 그대로. 기존 `:298-331`(두 클릭 모두 `loading` → `start`, `:330` "재생 중" 유지)은 바뀌지 않고 통과한다.
  - 사소한 점(고치지 않음): `playButton` 정규식이 제목을 이스케이프하지 않지만 제목이 "A"·"B"뿐이라 무해하다.
  - RED는 Codex 보고(3 failed | 14 skipped — 재클릭 일시정지 누락, 이어 재생의 추가 seek, 커서 12.5%)로 확인했다. 되돌려 재현하지 않았다.
  - 재실행(Node v22.24.0, `corepack pnpm@10.30.1`, forks·단일 워커, 이 파일만): `result-area.test.tsx` 17 passed, act 경고 0. 범위 커버리지 `result-area.tsx` 분기 26/26 100%, 미덮인 곳은 `:121` `TrackForm` `onAdded` 하나(T11 기록과 같은 기존 사항, 전체 실행에서 덮인다).
  - Codex 전체 VERIFY 보고(`.agent-reports/090-T13.md`): lint·typecheck 통과, Vitest 81 files / 427 tests(+3), 100%(1337/1232/391/1166). e2e·브라우저는 지시대로 실행하지 않았다.
  - T14 준비: T13과 무관한 새 파일(`track-play-indicator.tsx`·테스트)과 `globals.css`·`globals.test.ts`뿐이라 선행 조건이 없다. `no-color-literals.test.ts`는 `src/app/`에 있고 6.2의 `style`(`animationDelay`·`height` %)은 색 리터럴이 아니다. 주의 하나: `test-utils/color-tokens.ts`의 `blockAfter`는 `@theme static` 뒤 첫 `}`까지만 읽으므로, `@keyframes`를 `@theme static` 안에 넣으면 그 뒤 토큰이 빠진다 — contract 6.2대로 **별도 `@theme { … }` 블록**에 두면 문제없다. **T14 인계 가능.**
- **T14 `4fee434`** (Claude 독립 검토, 2026-12-23, 브라우저·설치·포트·전체 게이트 없이 범위 테스트만, 기준 `b27fd70` AC-13·contract 6.2):
  - 범위: 커밋 파일 정확히 네 개(`track-play-indicator.tsx`·테스트, `globals.css`·`globals.test.ts`). `track-list.*`·`result-area.*` 변경 없음, 새 컴포넌트는 아직 어디서도 import하지 않는다(T15). `agent_scope.py --range b27fd70..4fee434` 종료 0, 트레일러 `Task: 090-T14`·`Co-Authored-By: Codex`. `.agent-reports/090-T14.md`는 무시 대상.
  - 코드(6.2와 한 글자씩 대조): 상자 `grid size-10 shrink-0 place-items-center rounded-lg`·`aria-hidden="true"`·`data-state`. 색은 `idle`만 `bg-surface-container text-on-surface-variant`, `playing`·`buffering`·`paused`는 `bg-primary-container text-on-primary-container`. `idle`·`paused` → `Play`(`ICON`). `playing`·`buffering` → 이퀄라이저 `flex h-4 items-end gap-0.5 group-hover:hidden group-focus-visible:hidden [@media(hover:none)]:hidden` 안 막대 3개(`w-1 rounded-sm bg-current origin-bottom animate-equalizer motion-reduce:animate-none`, 지연 0·150·300ms, 높이 40·100·65%) + `Pause`(`ICON hidden group-hover:block group-focus-visible:block [@media(hover:none)]:block`). `buffering`만 막대에 `[animation-play-state:paused]`. `any`·`@ts-ignore` 없음.
  - 상태별: idle·paused 재생 아이콘, playing 움직이는 이퀄라이저, buffering 멈춘 이퀄라이저 — AC-13 그대로. 모션 감소는 `animate-none`이라 막대가 서로 다른 고정 높이로 선다. 키보드(`group-focus-visible`)·호버(`group-hover`)·터치(`(hover:none)`)에서 이퀄라이저를 숨기고 일시정지 아이콘을 보인다 — `group`은 T15가 재생 블록에 단다(지금은 없어 변형이 걸리지 않는 것이 맞다).
  - CSS: 별도 `@theme { … }` 블록(`@theme static`·`@theme inline` 뒤)에 `--animate-equalizer`와 `@keyframes equalizer`를 6.2 그대로 뒀다. `blockAfter`의 `@theme static` 색 파서와 겹치지 않는다. 색은 토큰과 `bg-current`(currentColor)뿐이라 라이트·다크 모두 `text-on-*` 토큰을 따른다. `globals.test.ts`의 정규식 `@theme\s*\{`는 `static`·`inline` 블록과 맞지 않아 새 블록만 읽는다.
  - 테스트: `it.each` 네 상태가 상자 속성·색·아이콘·이퀄라이저 유무·막대 클래스·`style`·buffering 정지를 단언하고, 테마 테스트가 변수·keyframes 두 구간을 단언한다. 사소한 점(고치지 않음): 이퀄라이저의 `flex h-4 items-end gap-0.5`와 막대의 `w-1 rounded-sm`은 단언하지 않는다 — 6.2 대조로 확인했다.
  - 시각 메모(고치지 않음, spec-verify 브라우저 확인 대상): 양수 `animation-delay`라 처음 150·300ms 동안 둘째·셋째 막대가 원래 높이로 섰다가 `scaleY(0.35)`로 뛴다. 처음부터 `buffering`이면 지연이 흐르지 않아 그 높이 그대로 멈춘다. 계약대로이고 기능 문제는 없다.
  - RED는 Codex 보고(컴포넌트 모듈 없음으로 수집 실패, 테마 테스트 실패)로 확인했다. 되돌려 재현하지 않았다.
  - 재실행(Node v22.24.0, `corepack pnpm@10.30.1`, forks·단일 워커, 이 두 파일만): 2 files / 10 tests passed. 범위 커버리지 `track-play-indicator.tsx` 구문 4/4·분기 8/8·함수 2/2·라인 4/4 100%.
  - Codex 전체 VERIFY 보고(`.agent-reports/090-T14.md`): lint·typecheck 통과, Vitest 82 files / 432 tests(+5), 100%(1341/1240/393/1170). e2e·브라우저는 지시대로 실행하지 않았다.
  - T15 준비 — **인계 전 메모 보정 필요**: 선행(T13 `pauseVideo`·토글, T14 `TrackPlayIndicator`)은 충족했고 contract 6.3 줄 번호도 맞다(재생 블록 `playProps` `track-list.tsx:224-236`·`:242-245`, 타일 `:246-249`, 배지 `:264`, 강조 `:365`). lucide-react 1.87은 접근성 이름이 없으면 `aria-hidden="true"`를 스스로 달아 `track-list.test.tsx:179`(`svg[aria-hidden="true"]`)는 그대로 통과한다. 그러나 6.3은 `playbackStatus` 기본값을 `"loading"`으로, `nowPlaying` + `loading`을 `idle`로 정하므로, `playbackStatus` 없이 `nowPlayingTrackId`만 주는 기존 세 테스트가 깨진다: `:187-196`(타일 `bg-primary-container`·`lucide-audio-lines`·"재생 중"), `:265-286`(`:283` "재생 중"), `:733-745`("재생 중" 1개·행 안 "재생 중"). "기존 테스트 변경" 표에 T15 `track-list.test.tsx` 줄이 없어 Codex가 STOPPED할 수밖에 없다. 보정안: 세 렌더에 `playbackStatus="playing"` 한 속성씩 더하고, `:195`의 `lucide-audio-lines` 단언을 `data-state="playing"` 타일 안 `getByTestId("equalizer")` 단언으로 바꾸는 것만 허용한다(이름 "… 재생" 단언 `:188`·`:744`·`:745`는 `playing`이면 "… 일시정지"가 되므로 함께 바꿀 목록에 넣는다). `AudioLines` import는 T15에서 쓰이지 않게 되어 지워야 lint가 통과한다. e2e(`video-player.spec.ts:73`·`:77`)는 스텁 `playVideo`가 상태 1을 보내 "재생 중"이 그대로 보인다(T16 실행 대상).
- **T15 인계 보정** (Claude 설계 보정, 2026-12-23, 기준 `7997431`, 제품·테스트 코드 변경 없음, contract 6.3 그대로):
  - 위 T14 기록의 보정안 중 `:745`는 틀렸다 — Hype Boy는 `nowPlaying`이 아니므로 `idle`이고 이름 "Hype Boy 재생"이 그대로다. 같은 이유로 `:197`도 바꾸지 않는다. 바꾸는 이름은 `playing` 행인 `:188`·`:286`·`:744`("사건의 지평선 재생" → "사건의 지평선 일시정지")뿐이다.
  - `track-list.test.tsx` 허용 변경(tasks.md "기존 테스트 변경" 표 T15 줄): `:187`·`:273`·`:740`에 `playbackStatus="playing"`, 이름 `:188`·`:286`·`:744`, `:195` `lucide-audio-lines` 한 줄 → `data-state="playing"`·타일 안 `equalizer`·`lucide-pause`+`ICON` 세 줄(타일 상자·색 `:192-194`는 `TrackPlayIndicator`의 playing 색과 같아 그대로 통과, 아이콘 클래스 단언을 잃지 않음). `:283`·`:743`·`:744`의 "재생 중"은 `playing` 배지라 그대로, `:286` `focus-visible:outline-secondary`는 이름만 바꾸고 단언 그대로.
  - `result-area.test.tsx:298-331`: `INITIAL_PLAYBACK.status`는 `"loading"`(`lib/player.ts:7`)이고 상태는 YouTube 이벤트로만 바뀐다 — `:314`·`:319` 클릭 때 행은 `idle`이라 이름 "… 재생" 그대로. `:330` 시점은 상태 2 + `nowPlaying` = 트랙 1(150초)이라 `paused` → 표의 두 줄("일시정지됨" 있음, "재생 중" 없음). 그 밖 `result-area.test.tsx` 단언 점검: `:179`(상태 이벤트 전), `:294`·`:346`(재생 트랙 없음 → 배지 없음), `:343`(지금 재생 카드 안만 조회), T13 세 테스트(이름 정규식)는 바뀌지 않는다. `job-view.test.tsx`에는 재생 블록 이름·배지 단언이 없다.
  - 충돌 없음. `track-list.tsx`에서 `AudioLines`·`Play` import는 T15 뒤 쓰이지 않으므로 T15 구현에서 지운다(tasks.md T15 메모). e2e는 T16.
  - `agent_scope.py`: T15 `테스트:`·`수정 파일:` 줄의 경로 토큰은 `frontend/src/components/track-list.test.tsx`·`frontend/src/components/result-area.test.tsx`·`frontend/src/components/track-list.tsx`·`frontend/src/components/result-area.tsx` 네 개로, 이번 보정이 허용한 변경 파일을 모두 덮는다(보정 문구는 `메모:` 아래라 토큰을 늘리지 않는다). **T15 인계 가능.**
- **T15 `e9a0deb`** (Claude 독립 검토, 2026-12-23, 브라우저·설치·포트·전체 게이트 없이 범위 테스트만, 기준 `2b5ae14` AC-14·AC-11 표시·contract 6.3):
  - 범위: 커밋 파일 정확히 네 개(`track-list.tsx`·테스트, `result-area.tsx`·테스트). `agent_scope.py --range 2b5ae14..e9a0deb` 종료 0, 트레일러 `Task: 090-T15`·`Co-Authored-By: Codex`.
  - 기존 테스트 변경(표와 한 줄씩 대조): `track-list.test.tsx` `:187`·`:273`·`:740`에 `playbackStatus="playing"`만, 이름 `:188`·`:286`·`:744`만 "… 일시정지", `:195`는 표의 세 줄(`data-state="playing"`·타일 안 `equalizer`·`lucide-pause`+`ICON`) 그대로. `:197`·`:745` "Hype Boy 재생", `:283`·`:743` "재생 중", `:286` `focus-visible:outline-secondary` 단언은 그대로. `result-area.test.tsx`는 `:330` 한 줄 → 표의 두 줄뿐. 표 밖 기존 단언 변경 없음.
  - 코드(6.3): 행 상태는 `nowPlaying`이고 `playing`·`buffering`·`paused`일 때만 그 값, 그 밖 `idle`. 이름 playing·buffering "{name} 일시정지", paused "{name} 이어서 재생", idle "{name} 재생". 배지 "재생 중"은 기존 클래스, "일시정지됨"은 `text-sm font-semibold text-on-surface-variant`. 재생 블록에 `group`(T14 타일의 `group-hover`·`group-focus-visible`이 동작), `FOCUS` 클래스는 그대로. 타일은 `<TrackPlayIndicator state={state} />`로, 터치(`[@media(hover:none)]`)에서 Pause가 보이는 동작은 T14 컴포넌트가 맡는다. 키보드 처리(Enter·Space, `preventDefault`)·`onClick`은 바뀌지 않았다. `<li>` 강조는 `nowPlayingTrackId` 기준 그대로. `Props.playbackStatus` 기본 `"loading"`, `result-area.tsx`는 `playbackStatus={playback.status}` 한 줄. `AudioLines`·`Play` import 제거, `Playback` 타입 import.
  - 새 테스트: `it.each` 일곱 상태(playing·buffering·paused·ended·cued·unstarted·loading)가 이름·`group`·타일 `data-state`·배지와 다른 행 `idle`을 단언. 키보드 테스트는 pause에 Enter·resume에 Space가 `preventDefault`(`fireEvent` false)하고 클릭과 같은 `onPlay(track)`을 부르는지 본다. `result-area` 새 테스트는 메모 순서 그대로(A "재생 중"·"A 일시정지" → 3·250 → 2·250 → B "일시정지됨"(클래스)·"B 이어서 재생", "재생 중" 없음, "A 재생" 배지 없음 → B 누름 → `seekTo` `(100,true)` 1회 그대로·`playVideo` 2회).
  - 사소한 점(고치지 않음): `it.each`는 `paused` 배지 클래스를 단언하지 않지만 `result-area` 새 테스트가 덮는다.
  - RED는 Codex 보고(9 failed — 이름·`group` 누락)로 확인했다. 되돌려 재현하지 않았다.
  - 재실행(Node v22.24.0, `corepack pnpm@10.30.1`, forks·단일 워커, 이 두 파일만): 2 files / 66 tests passed. 범위 커버리지 `track-list.tsx` 구문 110/110·분기 122/122·함수 27/27·라인 97/97 100%. `result-area.tsx:122`(`TrackForm` `onAdded`)는 이 두 파일만으로는 덮이지 않지만 T15 이전 줄이고 Codex 전체 실행에서 100%다.
  - Codex 전체 VERIFY 보고(`.agent-reports/090-T15.md`): lint·typecheck 통과, Vitest 82 files / 441 tests(+9), 100%(1344/1251/393/1173). e2e·브라우저는 지시대로 실행하지 않았다.
  - T16 준비: 선행(T14 타일, T15 이름·배지)을 충족했다. 기존 e2e는 첫 클릭이 `idle` 행("사건의 지평선 재생" `video-player.spec.ts:74`, "연결 검증 재생" `submit.spec.ts:98`)이라 이름이 그대로이고, 스텁 `playVideo`의 상태 1 뒤 "재생 중"(`:77`)도 그대로 나온다. 모션 감소는 `motion-reduce:animate-none`, 터치 Pause는 `[@media(hover:none)]:block`이라 T16 메모의 단언과 맞다. 메모 보정 없이 **T16 인계 가능.**
- **T16 `0a55bde`** (Claude 독립 검토, 2026-12-23, 코드·로그만 — 브라우저·포트·테스트 실행·설치 없음, 기준 `8bc07a5` AC-19·AC-20):
  - 범위: 커밋 파일 정확히 하나(`frontend/e2e/result-playback-toggle.spec.ts`, +154). `agent_scope.py --range 8bc07a5..0a55bde` 종료 0, 트레일러 `Task: 090-T16`·`Co-Authored-By: Codex`. 공용 `finished-job.ts`·스텁 파일은 바꾸지 않았다.
  - 데이터(메모 대조): `finishedJob()` 뒤 `/timeline/{id}`를 `page.route`로 가로채 실제 응답에 덮어쓴다 — `platform:"youtube"`·YouTube `sourceUrl`, 후보 121개(`method:"segment"`·`kind:"song"`·`title:null`, `confidence` `(7 + i%15)/100` = 0.07~0.21, 30초 간격), 1번 후보에 긴 한글 메모(AC-19 "긴 한글 메모 포함"). 재생 블록 `[role="button"]` 121개(수정·삭제 `<button>`은 속성 선택자에 안 걸림).
  - 스텁: `video-player.spec.ts` 방식의 `addInitScript` 클래스, `pauseVideo`는 상태 2·`playVideo`는 상태 1을 보내고 `seekTo`·`pauseVideo`·`playVideo`만 기록(`getCurrentTime` 폴링은 기록하지 않음).
  - AC-19: 1번 클릭 → `seekTo(0,true)`·`playVideo`, 이름 "제목 없음 일시정지"·"재생 중"; 클릭 → `pauseVideo`, "제목 없음 이어서 재생"·"일시정지됨"; 클릭 → `playVideo`만(seekTo 없음). 2번 Space → `seekTo(30,true)`·`playVideo`, 1번은 "제목 없음 재생"으로 돌아감; Enter → `pauseVideo`·"일시정지됨". 호출 배열을 매 단계 `toEqual`로 전체 비교해 AC-10 순서와 같다. 안내 섹션 세 문구(contract.md 표 1·3·4줄)와 "곡명 미확인" 배지 121개 단언. 이름은 contract 6.3 표 그대로.
  - AC-20: `emulateMedia({ reducedMotion: "reduce" })` 뒤 재생 중 막대 3개의 `getComputedStyle(el).animationName`이 모두 `"none"`(`motion-reduce:animate-none`). `mouse.move(0,0)`으로 호버를 떼 이퀄라이저가 보이는 상태에서 잰다. 터치는 `browser.newContext({ storageState, hasTouch, isMobile, 390×844 })`에서 같은 작업 URL을 다시 열고 `tap()` → `blur()` 뒤 `svg.lucide-pause` 보임·이퀄라이저 숨김 — 포커스·호버 없이 `[@media(hover:none)]` 규칙만으로 보인다는 단언이다. 컨텍스트는 `finally`에서 닫는다.
  - 콘솔: 두 테스트 모두 `pageerror`와 `console` error를 모아 `toEqual([])`. 터치 페이지도 같은 배열에 모은다.
  - 사소한 점(고치지 않음): ① "가창 감지" 행 배지 수는 단언하지 않는다(AC-15는 T5 단위가 덮음). ② 2번으로 넘어간 뒤 1번 행에 "재생 중" 배지가 없어졌는지는 이름으로만 간접 확인한다. ③ Playwright 원본 로그는 보존되지 않았다 — 통과 근거는 `.agent-reports/090-T16.md`의 "Chromium 2 passed (51.3s), 첫 실행 통과" 기록뿐이다.
  - Codex VERIFY 보고(`.agent-reports/090-T16.md`·`090-T16-vitest.log`, 무시 파일): Node v22.24.0, lint·typecheck 통과, Vitest 82 files / 441 tests, 100%(1344/1251/393/1173) — 로그 요약과 일치. RED N/A(확인 테스트). 실행 전후 3000·8000 리스너 없음, `e2e.db` 합성 작업 정리로 sources 0건 복구 기록.
  - T17 준비: 선행(T2·T3·T5·T8)을 충족했고 T16의 데이터 준비 방식(타임라인 가로채기)을 그대로 쓸 수 있다. 헤더 h1 제목은 `job-view.tsx:169` `content.timeline.sourceTitle`이라 같은 `route.fulfill`에서 `sourceTitle`을 긴 공백 없는 문자열로 덮으면 된다. 메모 보정 없이 **T17 인계 가능**(e2e 실행은 총괄의 직렬 창에서).
- **T17 `b4acf53`** (Claude 독립 검토, 2026-12-23, 코드·로그만 — 브라우저·포트·테스트 실행·설치 없음, 기준 `699ca57` AC-21):
  - 범위: 커밋 파일 정확히 하나(`frontend/e2e/result-layout-widths.spec.ts`, +109). `agent_scope.py --range 699ca57..b4acf53` 종료 0, 트레일러 `Task: 090-T17`·`Co-Authored-By: Codex`. 공용 `finished-job.ts`는 바꾸지 않았고 공통 함수(`showCandidates`·`rightEdge`)는 이 파일 안에 있다(메모대로).
  - 데이터: T16과 같은 `/timeline/{id}` 가로채기 — 후보 121개(`method:"segment"`·`title:null`·`confidence` 0.07~0.21·30초 간격, 1번에 긴 한글 메모), `sourceTitle`은 공백 없는 한글·영문 264자(`"공백없는긴방송제목TrackSyncLive".repeat(12)`). 헤더 h1을 `hasText: sourceTitle`로 찾아 전체 텍스트를 `toHaveText`로 확인한다.
  - AC-21: `["light","dark"]` × 정확히 8폭 `[320, 375, 390, 768, 1024, 1280, 1440, 1920]`(R12·AC-5와 같은 목록), 높이 900, 16개 `test.step`. 각 단계에서 `html`과 제목 h1의 `scrollWidth − clientWidth ≤ 0`, "후보 안내" 섹션·제목 보임, 첫·마지막 카드(`트랙 목록` 영역 listitem, 121개 `toHaveCount`)의 "제목 없음 수정"·"제목 없음 삭제" 버튼(`exact`, `track-list.tsx:314,326` 이름) `boundingBox` 오른쪽 ≤ 카드 오른쪽. 테마는 `globals.css:37` `prefers-color-scheme` 방식이라 `emulateMedia({ colorScheme })`가 실제로 다크 토큰을 바꾼다.
  - 콘솔: `pageerror`·`console` error를 모아 끝에서 `toEqual([])`.
  - 사소한 점(고치지 않음): ① 다크 적용 자체(배경색 등)는 단언하지 않는다 — 넘침 비교만 테마별로 한다. ② ≥768px 사이드바 표시(R12 문구)는 단언하지 않는다 — AC-21 본문에 없고 AC-5/T4가 덮는다. ③ 높이 900 한 가지, 카드는 첫·마지막만. ④ 원본 로그에 `next_font google … panicked`(Turbopack) 한 줄이 남았지만 빌드·테스트는 통과했다 — 보고서대로 오프라인 글꼴 대체(`090-T4-next-font-mock.cjs`)로 돌린 것이라 실제 글꼴 폭은 spec-verify 스크린샷에서 본다.
  - Codex VERIFY 보고(`.agent-reports/090-T17.md`·`090-T17-playwright.log`·`090-T17-vitest.log`, 무시 파일): Playwright 원본 로그 보존 — `ok 1 [chromium] … fits 121 candidates at every width in both themes (7.6s)`, `1 passed (27.4s)`, 첫 실행. Node v22.24.0, lint·typecheck 통과, Vitest 82 files / 441 tests, 100%(1344/1251/393/1173) — 로그 요약과 일치. RED N/A(확인 테스트). 실행 전후 3000·8000·8099 비어 있음, `e2e.db` 합성 작업 정리로 sources 0건 복구 기록.
  - 다음: Codex 태스크는 모두 끝났다. 남은 것은 tasks.md "Claude 검증(spec-verify)" — test-pipeline 전체, 홈·전체 기록·결과 화면 × 8폭 × 라이트·다크 전후 스크린샷(`9d066fb` 전 / 마지막 커밋 후, `.agent-reports/090-screens/{before,after}/<폭>-<테마>-<화면>.png`, 실제 글꼴), 키보드 경로, 실제 YouTube 임베드(네트워크 창이 있을 때), 121개 편집 폼 10초 재생, T14 이퀄라이저 지연 시각 메모, 계약 대조 표. 모두 총괄의 고정 포트 직렬 창에서만.
- **T20 `5a04c06`** (Claude 독립 검토, 2026-12-23, 코드·로그만 — 브라우저·포트·테스트 실행·설치 없음, 기준 `418ad63` R1·AC-1):
  - 범위: 커밋 파일 정확히 하나(`frontend/e2e/home.spec.ts`, +19 −1). `agent_scope.py --range 418ad63..5a04c06` 종료 0, 트레일러 `Task: 090-T20`·`Co-Authored-By: Codex`, 제목은 tasks.md 그대로. 제품 코드·다른 e2e·설정 변경 없음.
  - 보존: `418ad63`의 1~21행과 커밋 뒤 1~22행을 비교하면 차이는 test 본문 첫 줄 `setViewportSize({ width: 1280, height: 720 })` 한 줄뿐이다(제목·Pro 비활성·업로드·`toHaveURL(/\/jobs\/\d+$/)`·`resultUrl` 그대로). 끝의 `row.click()`·`toHaveURL(resultUrl)`도 그대로이고 test 제목·개수 변화 없음.
  - 단언: 22~26행 교체가 tasks.md T20 코드 블록과 글자 단위로 같다 — 좁은 쪽 `narrow ≥ 384`·`< 1024`·`cue` `toHaveCount(1)`·`toBeHidden()`, 1440×900으로 바꾼 뒤 `goto` 없이 `expect.poll(containerWidth) ≥ 1024`·행 보임·`cue` `toBeVisible()`·클릭·이동. 경계 완화·`toBeAttached` 격하·`?? 0` 없음, `any`·`@ts-ignore` 없음.
  - 컨테이너 대조: 행(`job-list.tsx:195` `role="link"`) → 부모 `divide-y`(193) → 조부모 `${CARD} @container overflow-hidden`(180)이라 `el.parentElement?.parentElement`가 실제 `@container`이고 가드가 이를 확인한다. `CARD`(`ui.ts:22`)는 `border`만 있고 padding이 없어 `clientWidth` = 컨테이너 쿼리 내용 폭. 경계 384·1024는 Tailwind `@sm`(24rem)·`@5xl`(64rem), 문구는 `job-list.tsx:237` `hidden @5xl:inline`(contract 2절). 1280 계산(셸 `md:grid-cols-[17.5rem_…]` → 1000, `max-w-6xl md:p-8` → 936, 테두리 → 934)은 가드 로그 실측 `Received: 934`와 맞는다.
  - 음성 대조 2회(원본 로그 보존, 원복 확인 — 커밋 diff에 흔적 없음): ① 넓은 쪽 width 1280 → `090-T20-width.log` 40행 `expect.poll … toBeGreaterThanOrEqual` `Expected: >= 1024 / Received: 934`, 1 failed. ② 좁은 쪽 `toBeHidden`→`toBeVisible` → `090-T20-hidden.log` 37행 `Expected: visible / Received: hidden`, 로케이터가 `<span aria-hidden="true" class="hidden @5xl:inline …">결과 보기 →</span>`로 풀림(097-T14와 같은 실패), 1 failed.
  - Codex VERIFY 보고(`.agent-reports/090-T20.md`·`-playwright.log`·`-trace.log`·`-lint.log`·`-typecheck.log`·`-vitest.log`·`-hooks.log`, 무시 파일): Playwright 원본 `ok 1 [chromium] … shows the new home and opens a job from its row (1.1s)`, `1 passed (20.4s)`, `--trace on` 재실행 `1 passed (22.1s)`(콘솔 오류·페이지 예외 0건 보고). lint·typecheck 출력 오류 없음, Vitest 82 files / 441 tests, 100%(1344/1251/393/1173) — 로그와 일치. 훅 로그 `agent scope … Passed`. 실행 전후 3000·8000·8099 비어 있음, `e2e.db` 합성 작업 4건 정리로 sources 0건 복구 기록.
  - 사소한 점(고치지 않음): ① 넓은 쪽 음성 대조는 높이도 900으로 둔 채 width만 1280으로 바꿨다(메모대로 width만 변경 — 문제 없음). ② 실행은 Chromium 하나, 오프라인 글꼴 대체 그대로라 실제 글꼴 폭은 spec-verify 스크린샷에서 본다. ③ 경계 근처(뷰포트 약 1370px)는 확인하지 않는다 — 메모대로 두 폭만.
  - 다음: Codex 태스크는 모두 끝났다(T1~T20). 통합과 위 T17 "다음"의 spec-verify로 넘어갈 준비가 됐다 — spec-verify의 test-pipeline 전체 e2e에서 `home.spec.ts`가 다시 통과하는지 함께 본다.
