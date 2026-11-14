# 029 태스크

공통: 프론트엔드만 건드린다 (백엔드 변경 없음). `window.YT`는 `vi.stubGlobal("YT", { Player: vi.fn(() => stubPlayer), PlayerState: { PLAYING: 1 } })`로
목 처리한다 — 이미 `window.YT.Player`가 있으므로 `loadYouTubeIframeApi`가 실제 `<script>` 로드를 기다리지 않고 바로 resolve한다(실제
네트워크·jsdom의 스크립트 실행 여부에 기대지 않음). 타이머가 필요한 테스트는 `vi.useFakeTimers()` + `afterEach`에서 `vi.useRealTimers()`
(기존 job-view.test.tsx·job-list.test.tsx와 같은 패턴). `afterEach`에서 `vi.unstubAllGlobals()`도 함께.
VERIFY = `pnpm --dir frontend lint && pnpm --dir frontend typecheck && pnpm --dir frontend test` (100% 게이트). e2e 태스크(T10)는
`pnpm --dir frontend test:e2e`도 e2e 락을 잡고 실행한다.

## 수용 기준 → 태스크

| AC | 태스크 |
|---|---|
| AC-1 | T2, T9a |
| AC-2 | T1 |
| AC-3 | T8, T9, T9c |
| AC-4 | T8, T9, T9c |
| AC-5 | T7, T8, T9b |
| AC-6 | T7 |
| AC-7 | T4, T7 |
| AC-8 | T8 |
| AC-9 | T5, T8 |
| AC-10 | T5, T9b |
| AC-11 | T7 |
| AC-12 | T10 |
| AC-13 | T10 |

## 태스크

### T1 트랙 목록에서 특정 시각에 재생 중인 트랙을 찾는다
- AC: AC-2
- 테스트: unit — frontend/src/lib/tracks.test.ts ("finds the track playing at a given time": 끝 시각 있는 트랙 구간 내/경계, 끝 시각 없는 트랙 +
  다음 트랙, 끝 시각 없는 마지막 트랙 + 영상 길이/길이 없음, 트랙 없음, 시각이 첫 트랙 이전)
- 수정 파일: frontend/src/lib/tracks.ts
- 커밋: feat(ui): find the track playing at a given time
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T2 유튜브 링크에서 영상 id를 뽑아낸다
- AC: AC-1
- 테스트: unit — frontend/src/lib/youtube.test.ts ("extracts a YouTube video id from a URL": watch?v=, youtu.be/, m.youtube.com, /embed/, /shorts/,
  null, 파싱 안 되는 문자열, 유튜브가 아닌 호스트, v가 빈 문자열, embed·shorts도 아닌 경로)
- 수정 파일: frontend/src/lib/youtube.ts (새 파일)
- 커밋: feat(ui): parse a YouTube video id from its source url
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T3 유튜브 IFrame API 스크립트를 한 번만 불러온다
- AC: — (선행: T4의 `VideoPlayer`가 쓰는 로더·`window.YT` 타입. 직접적인 AC는 없음 — 로더 자체는 화면에 보이는 동작이 아니다)
- 테스트: unit — frontend/src/lib/youtube.test.ts ("loads the iframe API script once": `window.YT` 이미 있으면 스크립트를 넣지 않고 바로
  resolve, 없으면 `<script>`를 `document.head`에 한 번 넣고 `window.onYouTubeIframeAPIReady` 호출 시 resolve, 기존
  `onYouTubeIframeAPIReady`가 있었으면 그것도 먼저 호출)
- 수정 파일: frontend/src/lib/youtube.ts
- 커밋: feat(ui): load the YouTube iframe API script once
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T4 영상 플레이어 컨테이너와 NOW PLAYING 오버레이를 렌더한다
- AC: AC-7 (오버레이 부분)
- 테스트: unit — frontend/src/components/video-player.test.tsx ("renders the player region and overlay": `role="region"`
  `aria-label="영상 플레이어"`가 보임, `window.YT.Player`가 주어진 `videoId`로 생성됨, `nowPlayingLabel`이 있으면
  "NOW PLAYING — <label>"이 보이고 없으면(`null`) 안 보임)
- 수정 파일: frontend/src/components/video-player.tsx (새 파일)
- 커밋: feat(ui): render the YouTube player and its now-playing overlay
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T5 재생 중일 때만 500ms마다 현재 시각을 올리고, 언마운트 시 정리한다
- AC: AC-10 (선행: AC-9가 쓰는 "멈추면 더 안 읽는다")
- 테스트: unit — video-player.test.tsx ("polls the current time only while playing": `onStateChange(PLAYING)` 후
  `vi.advanceTimersByTime(500)` 두 번 → `onTimeUpdate` 두 번 호출; `onStateChange`로 다른 상태로 바뀌면 그 뒤
  시간을 흘려도 더 호출되지 않음; 언마운트 후 시간을 흘리면 호출되지 않음) — `vi.useFakeTimers()`
- 수정 파일: frontend/src/components/video-player.tsx
- 커밋: feat(ui): poll the player's time only while it is playing
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T6 seekRequest가 바뀌면 그 시각으로 이동해 재생한다
- AC: — (선행: AC-5가 최종적으로 거치는 `VideoPlayer`의 반응. `ResultArea`가 이 prop을 바꾸는 쪼은 T8)
- 테스트: unit — video-player.test.tsx ("seeks and plays when the seek request's nonce changes": `nonce`가 바뀐 리렌더에서
  `seekTo(time, true)`·`playVideo()` 호출, 같은 `nonce`로 다시 리렌더하면 더 호출되지 않음)
- 수정 파일: frontend/src/components/video-player.tsx
- 커밋: feat(ui): seek the player when a new seek request arrives
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T7 트랙 행 클릭·키보드로 재생을 요청하고 재생 중 트랙을 표시한다
- AC: AC-5 (클릭 부분), AC-6, AC-7 (목록 표시 부분), AC-11
- 테스트: unit — frontend/src/components/track-list.test.tsx ("plays a track when its row is clicked, but not through the edit/delete buttons": `onPlay`가 그 트랙으로 호출됨,
  "수정"·"삭제" 버튼 클릭은 `onPlay`를 부르지 않음(재생 텍스트 블록과 형제 요소); "plays a track row with the keyboard"(Enter·Space도 같은 동작);
  "does nothing when there is no player"(`onPlay` 없으면 행 클릭이 아무 효과 없음, AC-6); "marks the now-playing track"(`nowPlayingTrackId`가
  일치하는 행에 "재생 중" 글자 표시)
- 수정 파일: frontend/src/components/track-list.tsx
- 커밋: feat(ui): play a track from its row and mark it as now playing
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T8 결과 영역이 재생 상태를 갖고 플레이어와 트랙 목록을 연결한다
- AC: AC-3, AC-4, AC-5, AC-8, AC-9
- 테스트: unit — frontend/src/components/result-area.test.tsx (새 파일) — `window.YT` 스텁 사용:
  "shows the player when a video id is given"(AC-3), "shows nothing in its place when there is no video id"(AC-4, 빈 공간 없음도 snapshot
  마크업으로 확인), "marks no track as playing before playback starts"(AC-8), "seeks the stubbed player on a track click, highlights it while playing, and keeps the highlight when paused"(AC-5·AC-9 — 행 클릭 → 스텁 `seekTo` 호출 확인 → `onStateChange(PLAYING)` + 시간 흘려 `getCurrentTime`이 그 트랙
  구간의 값을 돌려주게 해 "재생 중" 표시 → `onStateChange`로 멈춤 → 표시가 그대로인지 확인)
- 수정 파일: frontend/src/components/result-area.tsx, frontend/src/components/job-view.tsx
- 메모: 새 필수 prop의 타입 검증을 유지하도록 JobView에 `videoId={null}` 연결을 먼저 추가한다. 실제 URL 연결은 T9에서 구현한다.
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT
- 커밋: feat(ui): wire the video player's seek and now-playing state into the result area

### T9 결과 화면이 타임라인의 sourceUrl로 영상 id를 계산해 넘긴다
- 커밋: feat(ui): derive the result video id from the timeline source url
- AC: AC-3, AC-4 (JobView를 통한 확인)
- 테스트: unit — frontend/src/components/job-view.test.tsx ("shows the video player for a youtube job with a parseable source url",
  "shows no player for an upload job", "shows no player when the source url cannot be parsed")
- 수정 파일: frontend/src/components/job-view.tsx
- 메모: 기존 테스트 변경 — `timelineBody()`의 기본 `sourceUrl`을 `"https://www.youtube.com/watch?v=abc"`에서 `null`로 바꾼다
  (`platform: "youtube"`는 그대로 둬 기존 플랫폼 배지 단언엔 영향 없음). 그래야 이 태스크 전의 다른 테스트들이 갑자기
  플레이어를 렌더하지 않는다 — 새 테스트 3개만 `timelineBody({ sourceUrl: … })`로 명시적으로 override한다.
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T9a 유튜브 호스트와 짧은 링크의 첫 경로를 정확히 판별한다
- AC: AC-1
- 테스트: unit — frontend/src/lib/youtube.test.ts, youtube.com 루트·서브도메인 허용, notyoutube.com·youtube.com.example 거부, youtu.be 첫 세그먼트만 반환
- 수정 파일: frontend/src/lib/youtube.ts
- 커밋: fix(ui): parse only YouTube hosts and the first short-link segment
- 메모: 계약 대조 중 기존 suffix 검사와 짧은 링크 전체 경로 반환이 계약과 다른 것을 발견해 T10 전에 추가했다.
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T9b 준비 완료된 플레이어에 마지막 재생 요청을 전달한다
- AC: AC-5, AC-10
- 테스트: unit — video-player.test.tsx 준비 전 최신 요청 보관, 같은 nonce 중복 방지, 언마운트 destroy·늦은 이벤트 무시; ResultArea·JobView의 YT 스텁도 onReady를 모방한다
- 수정 파일: frontend/src/components/video-player.tsx, frontend/src/lib/youtube.ts
- 커밋: fix(ui): wait for player readiness and dispose its lifecycle
- 메모: 공식 API의 script ready와 player ready는 별개이므로 T10 스텁도 이를 반영한다.
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T9c 생성된 iframe이 16:9 부모 크기를 따른다
- AC: AC-3, AC-4
- 테스트: unit — video-player.test.tsx 생성 옵션 width·height 100%; e2e UI 확인에서 iframe 치수·375px overflow 검사
- 수정 파일: frontend/src/components/video-player.tsx, frontend/src/lib/youtube.ts
- 커밋: fix(ui): size the YouTube iframe to its responsive container
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T10 (e2e) 유튜브 작업에만 플레이어가 보이고, 트랙 클릭이 스텁 플레이어를 이동시킨다
- 유형: 확인 테스트 — T8·T9 이후 이미 구현된 화면 연결을 실제 서버에서 확인한다. RED는 N/A.
- AC: AC-12, AC-13
- 테스트: e2e — frontend/e2e/video-player.spec.ts (새 파일): `page.addInitScript`로 `window.YT` 스텁(생성된 `Player` 인스턴스의
  `seekTo`·`playVideo`·`getCurrentTime` 호출을 `window.__ytCalls`에 기록) 주입 → `finishedJob`(업로드)으로 실제 끝난 작업을 만들고
  `addTrack`으로 트랙 하나 추가 → `page.route`로 그 작업의 `GET /timeline/{jobId}` 응답만 `platform: "youtube"`·
  `sourceUrl: "https://www.youtube.com/watch?v=stubbed"`로 바꿔 `page.reload()` → "영상 플레이어" region이 보임(AC-12) →
  트랙 행 클릭 → `window.__ytCalls`에 `seekTo` 호출이 기록됐는지 확인(AC-13). 두 번째 테스트: 같은 `finishedJob`을 응답을
  바꾸지 않고 그대로 두면 "영상 플레이어" region이 없음(AC-12, 업로드 쪽)
- 수정 파일: frontend/e2e/video-player.spec.ts (새 파일, 테스트 파일이지만 새 e2e 스펙이라 "수정 파일"에 적음 — 소스 변경 없음)
- 커밋: test(e2e): pin the video player for a youtube job and its absence for uploads
- [x] RED N/A (T8·T9에서 구현)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

- T10 화면 증거: `/tmp/setlister-029/`에 라이트·다크·375px 각 테마와 업로드 모바일 스크린샷. iframe 치수·16:9·가로 넘침·콘솔 오류도 검사한다.
