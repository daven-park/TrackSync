# 090 계약 — 결과 UX와 반응형 개선

> 2026-12-22 총괄 검토 결정(spec.md "결정 기록" D1~D8)을 반영한 확정안이다. C 쪽 선택 사항은 1.5에 "C 결정"으로 둔다.
> 값·문구·클래스는 구현에서 그대로 복사한다. 줄 번호는 HEAD `9d066fb` 기준.

## 1. 공유 재생 제어 계약 (B 정의, C 소비)

### 1.1 단위와 원칙

| 항목 | 정의 |
|---|---|
| 시각 단위 | **초**, `number`(실수), 영상 시작 = 0. 트랙 `startTime`·`endTime`, 구간 `startTime`·`endTime`, 음량 인덱스(1초 1칸)와 같은 축 |
| 시각 결측 | `null` = 아직 한 번도 상태 이벤트(unstarted 제외)를 받지 않음. 화면은 "재생 전"으로 취급(지금 재생 카드 안내, 타임라인 커서 없음) |
| 범위 | 플레이어가 보낸 값을 그대로 쓴다. 표시 쪽이 `[0, durationSeconds]`로 자른다(C의 `segment-timeline.tsx:35`와 같다) |
| 플레이어 수 | 결과 화면에 `VideoPlayer` **하나**. B·C 어느 컴포넌트도 오디오·영상 요소를 따로 만들지 않는다 |
| 상태 소유 | `ResultArea`(B)가 `Playback` 상태와 명령 발행을 소유한다. C는 props로 읽고 콜백으로 요청한다 |
| 권한 | 플레이어 제어는 화면 안 상태일 뿐 API·저장이 없다. 공유 화면(`shared-view.tsx`)은 플레이어가 없어 범위 밖 |

### 1.2 타입 — 새 파일 `frontend/src/lib/player.ts` (B 소유, C는 import만)

```ts
// YouTube IFrame API 상태 코드(-1·0·1·2·3·5)를 이름으로.
export type PlayerStatus = "unstarted" | "ended" | "playing" | "paused" | "buffering" | "cued";

// 결과 화면이 아는 재생 상태. status "loading" = API·플레이어 준비 전.
export type Playback = { status: PlayerStatus | "loading"; time: number | null };

export const INITIAL_PLAYBACK: Playback = { status: "loading", time: null };

// ResultArea → VideoPlayer. nonce가 바뀔 때만 한 번 실행한다(같은 객체 재렌더 무시).
export type PlayerCommand =
  | { kind: "seek"; seconds: number; nonce: number } // seekTo(seconds, true) → playVideo()
  | { kind: "resume"; nonce: number }
  | { kind: "pause"; nonce: number };

// 트랙을 눌렀을 때 할 일.
export type TrackPressAction = "start" | "pause" | "resume";

export function playerStatusFromYt(code: number): PlayerStatus | null;
export function trackPressAction(
  trackId: number,
  activeTrackId: number | null,
  status: Playback["status"],
): TrackPressAction;
```

`playerStatusFromYt`: `-1→"unstarted"`, `0→"ended"`, `1→"playing"`, `2→"paused"`, `3→"buffering"`, `5→"cued"`, 그 밖 → `null`(무시).

`trackPressAction` 표:

| 누른 트랙 | `status` | 결과 |
|---|---|---|
| `trackId !== activeTrackId` (null 포함) | 무엇이든 | `"start"` |
| 같은 트랙 | `playing`, `buffering` | `"pause"` |
| 같은 트랙 | `paused` | `"resume"` |
| 같은 트랙 | `ended`, `cued`, `unstarted`, `loading` | `"start"` |

`activeTrackId` = `playback.time === null ? null : trackAtTime(tracks, playback.time, durationSeconds)?.id ?? null`
(`lib/tracks.ts`의 기존 `trackAtTime`, 구간 `[start, end)`). 즉 "같은 트랙"은 **마지막으로 누른 트랙이 아니라 지금 재생 위치의 트랙**이다.
그래서 YouTube 안에서 다른 구간으로 탐색한 뒤 그 트랙을 누르면 일시정지/이어 재생이 맞게 동작한다(AC-11).

### 1.3 세 동작의 차이

| 동작 | 누가 부르나 | 플레이어 호출 | 재생 위치 | 결과 상태 |
|---|---|---|---|---|
| **트랙 시작** (`start`) | B 트랙 행 | `seekTo(track.startTime, true)` → `playVideo()` | 트랙 시작점 | playing |
| **특정 시각 탐색** (`seek`) | C 타임라인·마커 클릭 (`onSeek(seconds)`) | `seekTo(seconds, true)` → `playVideo()` (지금 동작 유지) | 임의 시각 | playing |
| **일시정지** (`pause`) | B 같은 트랙 재클릭 | `pauseVideo()`만 | 그대로 | paused (ended면 변화 없음, YT 규칙) |
| **이어 재생** (`resume`) | B 같은 트랙 재클릭 | `playVideo()`만 — **seekTo 없음** | 멈춘 위치 | playing |
| 드래그 탐색 (C) | C 타임라인 드래그 | 포인터 이동 중 **호출 없음**(C 내부 미리보기 위치만 이동). 드래그 확정 때 `[0, durationSeconds]`로 자른 유효 시각으로 `onSeek(seconds)` 1회 = 위 "특정 시각 탐색" | 확정 시각 | playing |

명령을 보내는 순간 `ResultArea`는 `seek`이면 `playback.time`을 목표 초로 **먼저** 바꾼다(낙관적 갱신). 다음 폴링 전 빠른 재클릭이 옛 트랙을
"같은 트랙"으로 잘못 보지 않게 하려는 것이다. `status`는 YouTube 이벤트로만 바뀐다.

### 1.4 실제 YouTube 상태 구독 — `VideoPlayer`

```ts
type Props = {
  videoId: string;
  command: PlayerCommand | null;
  onPlaybackChange: (playback: Playback) => void; // 안정된 함수(useState setter 또는 useCallback)여야 한다
};
```

- `onStateChange(event)`: `playerStatusFromYt(event.data)`가 null이면 무시. 아니면 `onPlaybackChange({ status, time: player.getCurrentTime() })`.
  단 `unstarted`·`cued`이면서 아직 한 번도 시각을 보낸 적 없으면 `time: null`.
- 폴링: `playing`·`buffering` 동안만 `POLL_MS = 500`마다 `{ status: 현재, time: getCurrentTime() }`. 다른 상태로 바뀌면 즉시 멈춘다(지금 `:49-53`의 확장).
- 이 두 경로로 YouTube 안의 직접 재생·일시정지·탐색·종료가 B·C 화면에 반영된다(R6). 일시정지 중 YouTube 안에서 탐색하면 YT가 보내는 상태 이벤트(버퍼링 → 일시정지)에서 새 시각을 받는다.
- 명령 실행: 1.3 표. `lastNonce`로 같은 명령을 한 번만. 플레이어 준비 전에 온 명령은 **마지막 하나만** 보관했다 `onReady`에서 실행(지금 `pendingSeek` 규칙과 같다).
- 언마운트·`videoId` 변경 시 폴링 해제·`destroy()`·보관 명령 삭제(지금과 같다).
- `lib/youtube.ts` `YtPlayer`에 `pauseVideo(): void`를 더한다. `PlayerState` 선언은 숫자 코드를 직접 해석하므로 넓히지 않는다(e2e 스텁 `{ PLAYING: 1 }` 호환).

### 1.5 C에 주는 것 (지금 props 유지 + 제안)

| 지금 (`segment-timeline.tsx:14-23`) | 090 이후 B가 넘기는 값 | 비고 |
|---|---|---|
| `currentTime: number \| null` | `playback.time` | 의미 동일(초, null=재생 전) |
| `onSeek?: (seconds: number) => void` | `(seconds) => send({ kind: "seek", seconds })` | 의미 동일. 드래그는 확정 때 1회(1.3) |
| — | C 결정: `playback?: Playback` | C가 재생/일시정지에 따라 커서 모양을 바꾸고 싶을 때만. C 소유 파일이라 C가 추가하고, B는 `ResultArea`에서 넘기는 한 줄을 C 요청 시 별도 태스크로 더한다 |
| — | (없음) | 재생하지 않는 탐색·`allowSeekAhead=false` 옵션은 두지 않는다(결정 D4: 드래그 중 플레이어 호출 없음) |

## 2. 작업 목록 — `frontend/src/components/job-list.tsx`

카드 감싸개(`:180`, `${CARD} overflow-hidden`)에 `@container`를 더하고, 모든 배치 접두사를 뷰포트 `md:`에서 **컨테이너** 접두사로 바꾼다.
Tailwind v4 기본 컨테이너 크기: `@sm` = 24rem(384px), `@5xl` = 64rem(1024px).

| 컨테이너 너비 | 이름 | 배치 |
|---|---|---|
| < 24rem | 카드형 | 행 `flex flex-col gap-3`: 썸네일(전체 폭 16:9, `fluid`) → 제목·날짜 → 메타 줄(플랫폼·상태·길이, `flex flex-wrap gap-x-4 gap-y-1`) |
| 24rem ~ < 64rem | 행형 | 행 `@sm:flex-row @sm:items-start`: 썸네일 래퍼 `@sm:w-28`(112px, 16:9) + 오른쪽 `flex-1 min-w-0`(제목 → 메타 줄) |
| ≥ 64rem | 표형 | 행 `@5xl:grid @5xl:grid-cols-[7rem_minmax(0,1fr)_6rem_11rem_8rem_6rem] @5xl:items-center @5xl:gap-4`, 내용 감싸개는 `@5xl:contents`(지금 `md:contents` 자리), "결과 보기 →" `hidden @5xl:inline`, 열 머리 `hidden @5xl:grid …`(같은 열) |

- 썸네일 래퍼: `relative w-full shrink-0 @sm:w-28`. 안의 `Thumbnail`은 `fluid`(2.1절). 길이 배지 위치는 그대로(`absolute right-1 bottom-1`).
- 제목 `<p>`: `line-clamp-2 font-semibold [overflow-wrap:anywhere] text-on-surface`, `title={job.title ?? "제목 없음"}`. `break-words`는 뺀다(anywhere가 대신).
- 행(role=link)은 지금처럼 내용에서 이름을 얻는다 → 잘린 제목도 전체 문자열이 접근성 이름에 들어간다(`line-clamp`는 시각적 자르기).
- 뷰포트 `md:` 클래스는 이 파일의 배치에 남기지 않는다(`hidden md:grid`, `md:items-center`, `md:grid`, `md:grid-cols-…`, `md:contents`, `md:inline` 모두 교체).
- 문구·상태·폴링·페이지 이동·키보드(Enter) 동작은 바꾸지 않는다.

### 2.1 썸네일 — `frontend/src/components/thumbnail.tsx`

`Props`에 `fluid?: boolean`(기본 false) 추가.

| | `fluid` 없음 (지금) | `fluid` |
|---|---|---|
| `img` | `style={{width,height}}`, `shrink-0 rounded-md object-cover` | style 없음, `aspect-video h-auto w-full rounded-md object-cover`. `width`·`height` HTML 속성은 유지(레이아웃 이동 방지). `h-auto`는 `height` 속성의 표현 힌트가 16:9를 덮지 않게 한다 |
| 자리 표시 | `style={{width,height}}`, `shrink-0 rounded-md bg-surface-container-highest` | style 없음, `aspect-video w-full rounded-md bg-surface-container-highest` |

`isHttpsUrl` 신뢰 경계는 그대로.

### 2.2 결과 헤더 제목 — `frontend/src/components/result-header.tsx:62`

`h1`의 `line-clamp-2`를 빼고 `[overflow-wrap:anywhere]`를 더한다(터치에서 툴팁 없이 전체 제목을 읽는 곳). 나머지 그대로.

### 2.3 상단바 md~lg 구간 — `frontend/src/components/topbar.tsx` (D7, T18)

근거: spec.md 배경 5와 `.agent-reports/090-T4-diag/`(HEAD `8fbf45e`·`9d066fb` 같은 수치). 바꾸는 것은 반응형 접두사 두 개뿐이다.

| 요소 | 지금 | 바꾼 뒤 |
|---|---|---|
| 서버 상태 배지 `<p data-testid="server-status">` | `hidden md:inline-flex …` | `hidden lg:inline-flex …` |
| 이메일·플랜 블록(아바타 옆 `<div>`) | `hidden md:flex flex-col leading-tight` | `hidden lg:flex flex-col leading-tight` |

- 그 밖의 클래스·문구·순서·동작은 그대로다: 배지의 나머지 클래스, PRO 문구 `hidden sm:inline`, 아바타 `hidden sm:grid`, 로그아웃 문구 `hidden sm:inline`·버튼 `px-2 sm:px-3`, 동작 묶음 `flex items-center gap-2 md:gap-3`, header 클래스.
- 결과 화면 폭: <640 아이콘만(지금과 같음), 640~1023 PRO·로그아웃 문구 + 아이콘 + 아바타, ≥1024 서버 배지와 이메일·플랜까지(지금 ≥1024와 같음). 진단 실험에서 768·800·850·900·950·1000·1023px 모두 문서 넘침 0, 모든 문구 한 줄.
- **금지:** `overflow-hidden`·`overflow-x-clip`·`truncate`·`whitespace-nowrap`·`min-w-0`로 넘침을 가리거나 문구를 자르는 방법, header·app-shell·sidebar 변경. 768~1023px에서 서버 상태를 다른 곳으로 옮기지 않는다(홈 화면은 `home-header`의 상태 배지가 이미 있다).
- 기존 e2e `frontend/e2e/shell.spec.ts:34`(375px 이메일 숨김)·`:52`(1280px 이메일 보임)는 그대로 통과해야 한다.
- 정렬은 이 절이 다루지 않았다. 768~1023px 동작 묶음이 왼쪽에 붙는 문제는 2.4(T19)에서 동작 묶음에 `ms-auto` 하나를 더해 고친다. 이 절의 다른 내용은 그대로다.

### 2.4 상단바 동작 묶음 끝 정렬 — `frontend/src/components/topbar.tsx` (D8, T19)

근거: spec.md 배경 6, `.agent-reports/090-T18-browser/after/topbar.json`. 바꾸는 것은 클래스 **하나를 더하는 것**뿐이다.

| 요소 | 지금(T18 뒤) | 바꾼 뒤 |
|---|---|---|
| 동작 묶음 `<div>`(header의 두 번째 자식, `ServerStatusBadge` 다음) | `flex items-center gap-2 md:gap-3` | `ms-auto flex items-center gap-2 md:gap-3` |

- `ms-auto` = `margin-inline-start: auto`(Tailwind 4 논리 유틸리티). 문서는 `lang="ko"`이고 `dir`이 없어 LTR이므로 `ml-auto`와 같은 결과다. 논리 속성을 고른 이유는 방향이 바뀌어도 "끝 정렬" 뜻이 남기 때문이다. 저장소에 `ml-auto`·`ms-auto` 사용처는 아직 없다.
- 폭별로 기대하는 결과(flex 규칙상 auto 여백이 남는 공간을 먼저 가져간다):
  - 768~1023px: 배지가 `display:none`이라 남는 공간이 모두 묶음 앞 여백이 된다. 묶음이 header 내용 끝에 붙는다.
  - 1024px 이상: 배지가 보이면 `justify-between`이 배지를 앞, 묶음을 끝에 둔다. auto 여백이 같은 공간을 가져가 위치는 T18과 같다.
  - 768px 미만: 내용 열(`grid-cols-[minmax(0,1fr)_auto]`의 `auto`)이 묶음 폭만큼만 잡혀 남는 공간이 0이다. 위치는 T18과 같다.
- 로그인 응답 전(`me` 미정, 빈 묶음)과 로그아웃 상태(`로그인` 링크 하나)도 같은 `<div>`라 끝에 붙는다.
- **바꾸지 않는 것:** header 클래스(`justify-between` 포함), 2.3의 두 lg 접두사, PRO·아바타·로그아웃 문구 클래스, 버튼 클래스, 자식 순서, `app-shell.tsx`·`sidebar.tsx`·`ui.ts`, T4 `job-list-layout.spec.ts`의 단언.
- **금지:** `overflow-hidden`·`overflow-x-clip`·`truncate`·`whitespace-nowrap`·`min-w-0`, `justify-end`(1024px 이상에서 배지까지 끝으로 몰린다), 빈 자리 표시 요소 추가, 배지를 `invisible`로 바꿔 자리를 차지하게 하는 방법.
- 기하 기준(브라우저 회귀, Codex 단위 테스트 밖): 진단 14개 폭(640·700·767·768·800·850·900·950·1000·1023·1024·1100·1280·1440)에서 `|동작 묶음 right − (header right − padding-right)| ≤ 1px`, `|로그아웃 버튼 right − 같은 값| ≤ 1px`, 문서 넘침 0. 640~767px과 1024px 이상에서는 로그아웃 right가 T18 값과 ±1px 안에서 같다(628·688·755·1000·1076·1256·1416). 1024px 이상에서 배지 left는 header 내용 시작(left + padding-left)과 ±1px.

## 3. 문구 — 곡명 미확인

| 위치 | 지금 | 090 |
|---|---|---|
| 트랙 행 배지 `track-list.tsx:268-270` | "곡명 입력 필요" | **"곡명 미확인"** (클래스 그대로: `w-fit rounded-full border border-secondary px-2 py-0.5 text-xs font-semibold break-keep text-secondary`) |
| 헤더 `result-header.tsx:65` | "곡명 미정 {n}개" | **"곡명 미확인 {n}개"** |
| 지금 재생 카드 `now-playing-card.tsx:16` | "곡명 미정" | **"곡명 미확인"** |
| 버튼·폼 이름 `track-list.tsx:132` | "제목 없음" (aria) | 그대로 — "제목 없음 재생/수정/삭제" 이름 유지 |

## 4. 후보 안내 — 새 컴포넌트 `frontend/src/components/candidate-summary.tsx`

```ts
export function CandidateSummary(props: { tracks: Track[]; recognitionEnabled: boolean | null }): JSX.Element | null;
```

- 셈: `candidates = tracks.filter(t => t.kind === "song" && t.method === "segment").length`,
  `untitled = tracks.filter(t => t.kind === "song" && t.title === null).length`. 둘 다 0이면 `null`(아무것도 안 그림).
- 자리: `ResultArea` 트랙 카드 안, 제목 줄(`트랙 N개`) 바로 아래·검색창 위. `section aria-label="후보 안내"`,
  클래스 `rounded-lg border border-outline-variant bg-surface-container-low p-3 text-sm text-on-surface-variant flex flex-col gap-1.5`.
- 줄(순서 고정, 각 줄 `<p>`):

| 줄 | 조건 | 문구 |
|---|---|---|
| 1 요약 | 항상 | `<strong class="text-on-surface">가창 후보 {candidates}개 · 곡명 미확인 {untitled}개</strong>` |
| 2 식별 | `recognitionEnabled === true` | "자동 곡명 식별이 켜져 있어요. 추천 곡이 있으면 트랙에서 골라 확정할 수 있어요." |
| 2 식별 | `recognitionEnabled === false` | "자동 곡명 식별은 지금 꺼져 있어요." |
| 2 식별 | `null` | "자동 식별 여부 미기록" |
| 3 입력 | `untitled > 0` | "곡명은 트랙의 수정 버튼(연필)을 눌러 직접 입력해요." |
| 4 내보내기 | `untitled > 0` | "곡명이 없는 트랙은 댓글 복사와 TXT에서 빠져요. CSV에는 모두 들어가요." |

- 값의 뜻: 그 분석이 **실행될 당시** 자동 식별이 돌았는지(결정 D3). 과거 값이 없으면 `null`. 전역 설정이나 추천 유무로 추정하지 않는다.
- `ResultArea` props에 `recognitionEnabled?: boolean | null`(기본 `null`) 추가. 실제 값의 출처(A/E 기록 스키마·API)는 조율 항목이라 090에서 `job-view.tsx`는 넘기지 않는다 → 지금 화면은 "자동 식별 여부 미기록".

## 5. 가창 감지 — `track-list.tsx:259-263`

- 조건: `track.method === "segment" && track.kind === "song"` (지금 `confidence` 0~1 조건 대신 — 추천 확정 뒤 `confidence=None`이 돼도 "분류기가 감지한 구간"이라는 사실은 남는다).
- 표시: `<span className="rounded-md border border-outline-variant px-1.5 py-0.5 text-xs font-semibold text-tertiary">가창 감지</span>` (`tabular-nums` 뺌).
- `confidence` 숫자는 화면 어디에도 퍼센트로 보이지 않는다. 툴팁·aria에도 넣지 않는다(근거 없는 등급 금지).
- API·`Track` 타입·`export.ts` CSV(`confidence` 열 포함)·정정 기록·공유 화면은 바꾸지 않는다(결정 D2).

## 6. 트랙 재생 표시와 토글

### 6.1 `ResultArea` 연결 — `result-area.tsx`

- 상태: `const [playback, setPlayback] = useState<Playback>(INITIAL_PLAYBACK)`, `const [command, setCommand] = useState<PlayerCommand | null>(null)`.
  `send(c)`는 nonce를 이전 +1로 채운다. `seek`이면 `setPlayback(p => ({ ...p, time: c.seconds }))`도 한다(1.3 낙관적 갱신).
- `nowPlaying = playback.time === null ? null : trackAtTime(tracks, playback.time, durationSeconds)`(지금 `currentTime` 자리).
- 트랙 누름 `onPlay(track)`: `trackPressAction(track.id, nowPlaying?.id ?? null, playback.status)` →
  `start` → `send({kind:"seek", seconds: track.startTime})`, `pause` → `send({kind:"pause"})`, `resume` → `send({kind:"resume"})`.
- `TrackList`에 `playbackStatus={playback.status}` 추가 전달(`nowPlayingTrackId`는 그대로).
- C 타임라인: `currentTime={playback.time}`, `onSeek={(s) => send({ kind: "seek", seconds: s })}`.
- `NowPlayingCard`는 그대로 `nowPlaying` 기준.

### 6.2 재생 타일 — 새 컴포넌트 `frontend/src/components/track-play-indicator.tsx`

```ts
export function TrackPlayIndicator(props: { state: "idle" | "playing" | "buffering" | "paused" }): JSX.Element;
```

- 상자: 지금 타일과 같음 `grid size-10 shrink-0 place-items-center rounded-lg`, `aria-hidden="true"`, `data-state={state}`.
  색: `idle` → `bg-surface-container text-on-surface-variant`, 나머지 → `bg-primary-container text-on-primary-container`.
- `idle`·`paused`: `Play` 아이콘(`ICON`).
- `playing`·`buffering`: 두 겹.
  - 이퀄라이저 `<span data-testid="equalizer" className="flex h-4 items-end gap-0.5 group-hover:hidden group-focus-visible:hidden [@media(hover:none)]:hidden">` 안에 막대 3개
    `<span className="w-1 rounded-sm bg-current animate-equalizer motion-reduce:animate-none" style={{ animationDelay: "0ms|150ms|300ms", height: "40%|100%|65%" }} />`.
    `buffering`이면 막대에 `[animation-play-state:paused]`를 더한다.
  - 일시정지 아이콘 `Pause`(`ICON`) `hidden group-hover:block group-focus-visible:block [@media(hover:none)]:block`.
  - `group`은 부모 재생 블록(`track-list.tsx`의 role=button div)에 둔다.
- `@keyframes equalizer`와 `--animate-equalizer`는 `frontend/src/app/globals.css`의 `@theme` 블록에 둔다(결정 D1, 이 애니메이션만):

```css
@theme {
  --animate-equalizer: equalizer 0.9s ease-in-out infinite;
  @keyframes equalizer {
    0%, 100% { transform: scaleY(0.35); }
    50% { transform: scaleY(1); }
  }
}
```

  막대는 `origin-bottom`. 모션 감소면 `animate-none`으로 막대가 서로 다른 고정 높이(40%·100%·65%)로 멈춘 모양이다.

### 6.3 트랙 행 — `track-list.tsx`

- `Props`에 `playbackStatus?: Playback["status"]`(기본 `"loading"`) 추가, `TrackRow`에 전달.
- 행 상태: `nowPlaying`이 아니면 `idle`; `nowPlaying`이면 `playing`·`buffering`·`paused`는 그대로, 그 밖(`ended`·`cued`·`unstarted`·`loading`)은 `idle`.
- 재생 블록(`:224-236`): `className`에 `group` 추가, `aria-label`:

| 행 상태 | `aria-label` | 배지(`:264` 자리) |
|---|---|---|
| `playing`, `buffering` | `{name} 일시정지` | "재생 중" (지금 클래스) |
| `paused` | `{name} 이어서 재생` | "일시정지됨" (`text-sm font-semibold text-on-surface-variant`) |
| `idle` | `{name} 재생` | 없음 |

- 타일(`:246-249`)은 `<TrackPlayIndicator state={행 상태} />`. 키보드(Enter·Space, `preventDefault`)는 지금 그대로 `onPlay(track)`.
- 행 강조(`<li>` 클래스, `:364-366`)는 지금처럼 `nowPlayingTrackId` 기준.

## 7. 공용 계약 정리 (총괄 결정 반영, 090은 API·DB 편집 없음)

| 항목 | 정의 | 단위·분모·결측·권한 | 소유 |
|---|---|---|---|
| 자동 식별 여부 | 분석 당시 실행 상태. 화면 입력 `recognitionEnabled: boolean \| null` | 불리언, 분모 없음. 결측(과거 분석·미기록) = `null` → "자동 식별 여부 미기록". 추천 모드·자동 확정과 구분, 추정 대입 금지. 노출 시 권한은 timeline과 동일(남의 작업 404, 비인증 401) | 기록·API: A/E 합의(조율 항목). 표시: B |
| 가창 후보 수 | 프론트 계산 `method=segment && kind=song`(현재 트랙) | 개수, 분모 없음. 사용자가 지운 후보는 빠지므로 A의 분석 시점 "최종 후보 수"와 다를 수 있다 | B 표시 / A 기록 |
| 가창 점수 | 화면은 "가창 감지"만. `confidence` 원값(0~1)은 API·CSV·DB 보존 | 0~1 실수, 결측 `null`(수동·챕터·추천 확정) | A(기록)·D(정의) |
| 재생 시각 | 1절 — 초(실수), `null`=재생 전 | — | B 정의·C 소비 |
| 공용 파일 | `globals.css`(이퀄라이저만), `thumbnail.tsx`, `result-header.tsx`, `now-playing-card.tsx` | — | B 편집 승인(D1) |
