# 029 계약

## API

변경 없음. `GET /timeline/{id}`는 [005 계약](../005-video-metadata/contract.md)의 `sourceUrl`을 그대로 쓴다
(백엔드 코드는 이미 이 필드를 돌려준다 — `src/setlister/api/routers/timeline.py`). `frontend/src/components/job-view.tsx`의
`Timeline` 타입과 `isTimeline` 가드에 `sourceUrl: string | null`만 추가해 처음으로 읽는다.

## 내부 인터페이스 — `frontend/src/lib/tracks.ts` (추가)

```ts
export function trackAtTime(tracks: Track[], time: number, durationSeconds: number | null): Track | null;
```
- 내부에서 `sortTracks(tracks)`로 정렬하므로 호출 쪽이 미리 정렬할 필요 없다.
- 시각 `time`이 속한 트랙을 돌려준다: 트랙의 구간은 `[startTime, endTime)`. `endTime`이 `null`이면 다음
  트랙(정렬 기준)의 `startTime` 전까지, 마지막 트랙이면 `durationSeconds` 전까지, `durationSeconds`도 `null`이면
  끝까지(무한) 그 트랙이 재생 중이다.
- 어떤 트랙에도 속하지 않으면(목록이 비었거나, `time`이 첫 트랙 시작 전이거나, 끝 시각이 있는 마지막 구간을
  지났으면) `null`.

## 내부 인터페이스 — `frontend/src/lib/youtube.ts` (새 파일)

```ts
export function videoIdFromUrl(url: string | null): string | null;
```
- `url`을 `URL`로 파싱한다(실패하면 `null`). 호스트가 `youtu.be`면 경로의 첫 세그먼트. 호스트가
  `youtube.com` 또는 `*.youtube.com`이면 `?v=` 쿼리값, 없으면 `/embed/<id>`·`/shorts/<id>` 경로에서 `<id>`. 그 밖엔 `null`. 빈
  문자열은 값이 없는 것으로 친다(`null`).

```ts
export interface YtPlayer {
  seekTo(seconds: number, allowSeekAhead: boolean): void;
  playVideo(): void;
  getCurrentTime(): number;
  destroy(): void;
}
export interface YtPlayerEvent {
  data: number;
}
export interface YtPlayerOptions {
  videoId: string;
  width: string;
  height: string;
  events: {
    onReady?: (event: { target: YtPlayer }) => void;
    onStateChange?: (event: YtPlayerEvent) => void;
  };
}
// window.YT는 실제 호출하는 메서드와 이벤트만 선언한다.
declare global {
  interface Window {
    YT?: {
      Player: new (elementId: string, options: YtPlayerOptions) => YtPlayer;
      PlayerState: { PLAYING: number };
    };
    onYouTubeIframeAPIReady?: () => void;
  }
}

export function loadYouTubeIframeApi(): Promise<void>;
```
- `loadYouTubeIframeApi`: `window.YT?.Player`가 이미 있으면 바로 resolve(스크립트를 다시 넣지 않음 — 테스트가
  `window.YT`를 미리 채워 넣으면 네트워크를 타지 않는다). 없으면 한 번만 `<script src="https://www.youtube.com/iframe_api">`를
  `document.head`에 넣고, 유튜브가 호출하는 전역 콜백 `window.onYouTubeIframeAPIReady`(기존 값이 있으면 먼저
  부른 뒤)에서 resolve한다. 모듈 스코프에 캐시된 프로미스 하나만 유지한다(여러 번 불러도 스크립트를
  한 번만 넣음).

## 화면 상태

| 상태 | 표시 |
|---|---|
| 결과 로딩 | 기존 JobView의 "불러오는 중". 결과 영역과 플레이어는 아직 없음 |
| 결과 API 오류 | 기존 JobView의 "작업 상태를 불러오지 못했어요" 등 오류 상태. 결과 영역과 플레이어 없음 |
| 트랙 없음 | 기존 빈 트랙 안내·추가 폼. youtube + 영상 id 조건이면 플레이어는 보이고 재생 중 표시는 없음 |
| iframe 준비 중 | 16:9 플레이어 영역. 마지막 트랙 클릭 요청을 준비 완료까지 보관 |
| 정상 | 플레이어·트랙 목록·현재 구간의 "재생 중" 배지와 오버레이 |
| 업로드·영상 id 없음 | 플레이어와 빈 공간 생략. 트랙 편집·내보내기는 기존대로 사용 |

## 컴포넌트

### `VideoPlayer` — `frontend/src/components/video-player.tsx` (client, 새 파일)
```ts
type Props = {
  videoId: string;
  seekRequest: { time: number; nonce: number } | null; // nonce가 바뀔 때만 다시 이동(같은 시각을 두 번 클릭해도 반응)
  nowPlayingLabel: string | null; // null이면 오버레이 없음. "미정"은 호출 쪽(`ResultArea`)이 채워 넣는다
  onTimeUpdate: (seconds: number) => void;
};
```
- 마운트 시 `loadYouTubeIframeApi()` 뒤 `new window.YT.Player(containerId, { videoId, width: "100%", height: "100%", events: { onReady, onStateChange } })`를
  만든다. `containerId`는 고정 문자열(`"youtube-player"`) — 결과 화면엔 플레이어가 한 번에 하나뿐이다.
- `onStateChange`에서 `event.data === window.YT.PlayerState.PLAYING`이면 500ms `setInterval`로
  `getCurrentTime()`을 읽어 `onTimeUpdate`로 올린다. 그 밖의 상태면 그 interval을 지운다(마지막 값은 부모가
  들고 있으므로 그대로 유지됨 — R6).
- `seekRequest`의 `nonce`가 바뀌면 `seekTo(seekRequest.time, true)` 후 `playVideo()`. 개별 iframe의 `onReady` 전이면
  마지막 요청만 보관했다가 준비 완료 후 실행한다. 동일 nonce를 가진 새 객체의 리렌더는 재실행하지 않는다.
- 언마운트 시 interval을 지우고 `destroy()`로 iframe을 정리한다(R7). 늦게 도착한 준비·상태 이벤트는 무시한다.
- React가 관리하는 호스트 div 안에 API가 교체할 div를 생성한다. effect 재시작(Strict Mode 포함) 때도 새 div를 만들 수 있다.
- 마크업: `<div role="region" aria-label="영상 플레이어" className="relative aspect-video w-full max-w-2xl …">` 안에
  `<div id="youtube-player">`(유튜브 IFrame이 여기 들어감) + `nowPlayingLabel`이 있으면 좌하단 오버레이
  `"NOW PLAYING — " + nowPlayingLabel`. `aria-label="영상 플레이어"`로 e2e·테스트가 플레이어 유무를 가린다
  (이 프로젝트는 `data-testid`를 쓰지 않고 ARIA 역할·이름으로 찾는다 — 013·011 등 기존 컴포넌트와 같은 방식).

### `ResultArea` (011·013) 확장 — `frontend/src/components/result-area.tsx`
```ts
type Props = { …기존, videoId: string | null };
```
- `videoId === null`이면 `VideoPlayer`도 그 자리도 없다(R2).
- `videoId`가 있으면 상태 `currentTime: number | null`(초기 `null` — 재생 전엔 아무 트랙도 재생 중이 아님,
  R5)과 `seekRequest`(초기 `null`)를 들고 있다.
- `nowPlaying = currentTime === null ? null : trackAtTime(tracks, currentTime, durationSeconds)`.
- `<VideoPlayer videoId={videoId} seekRequest={seekRequest} nowPlayingLabel={nowPlaying && (nowPlaying.title ?? "미정")} onTimeUpdate={setCurrentTime} />`를
  `<h2>트랙</h2>` 바로 아래, `TrackForm`·`TrackList` 위에 둔다(결정 8).
- `TrackList`에 `onPlay={videoId === null ? undefined : (track) => setSeekRequest((prev) => ({ time: track.startTime, nonce: (prev?.nonce ?? 0) + 1 }))}`와
  `nowPlayingTrackId={nowPlaying?.id ?? null}`을 넘긴다.

### `TrackList` (013) 확장 — `frontend/src/components/track-list.tsx`
```ts
type Props = { …기존, onPlay?: (track: Track) => void; nowPlayingTrackId?: number | null };
```
- 보기 모드 행(편집·삭제 확인 중이 아닐 때)에 `onPlay`가 있으면 행의 **텍스트 블록**(시각·길이·곡명·아티스트가
  있는 쪽, "수정"·"삭제" 버튼이 있는 쪽이 아님)이 클릭·키보드(Enter·Space) 대상이 된다(`role="button"
  tabIndex={0}`, `aria-label="<곡명> 재생"`). 구현 중 발견: 행 전체(버튼들을 포함해서)에 `role="button"`을 주면
  중첩된 인터랙티브 엘리먼트가 돼 테스트 라이브러리의 접근성 트리에서 "수정"·"삭제" 버튼을 찾을 수 없게
  된다(실제 스크린리더에서도 같은 문제) — 그래서 텍스트 블록과 버튼 블록을 **형제**로 두고 텍스트 블록에만
  `role="button"`을 준다. 버튼들은 형제라서 `stopPropagation` 없이도 행의 클릭과 자연히 분리된다. `onPlay`가
  없으면(플레이어 없음) 그 블록은 평소대로 — 클릭해도 아무 일 없다(R3 AC-6).
- `nowPlayingTrackId === track.id`인 행에는 시각적 강조(`ring-2 ring-primary`)와 "재생 중" 글자 배지(곡명 옆,
  `text-primary`)가 보인다 — 색만으로 구분하지 않는다(NFR-08).

### `JobView` (011) 확장 — `frontend/src/components/job-view.tsx`
- `Timeline` 타입·`isTimeline` 가드에 `sourceUrl: string | null`을 추가한다.
- `videoId = content.timeline.platform === "youtube" ? videoIdFromUrl(content.timeline.sourceUrl) : null`을
  계산해 `ResultArea`에 넘긴다.
