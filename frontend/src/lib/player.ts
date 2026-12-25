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

export function playerStatusFromYt(code: number): PlayerStatus | null {
  switch (code) {
    case -1:
      return "unstarted";
    case 0:
      return "ended";
    case 1:
      return "playing";
    case 2:
      return "paused";
    case 3:
      return "buffering";
    case 5:
      return "cued";
    default:
      return null;
  }
}

export function trackPressAction(
  trackId: number,
  activeTrackId: number | null,
  status: Playback["status"],
): TrackPressAction {
  if (trackId !== activeTrackId) return "start";
  if (status === "playing" || status === "buffering") return "pause";
  if (status === "paused") return "resume";
  return "start";
}
