import { render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import * as youtubeLib from "@/lib/youtube";
import type { YtPlayerOptions } from "@/lib/youtube";
import { VideoPlayer } from "./video-player";

function stubYt() {
  const player = { seekTo: vi.fn(), playVideo: vi.fn(), getCurrentTime: vi.fn(() => 0) };
  let lastOptions: YtPlayerOptions | undefined;
  const PlayerCtor = vi.fn(function Player(elementId: string, options: YtPlayerOptions) {
    expect(elementId).toBe("youtube-player");
    lastOptions = options;
    return player;
  });
  vi.stubGlobal("YT", { Player: PlayerCtor, PlayerState: { PLAYING: 1 } });
  return { player, PlayerCtor, getLastOptions: () => lastOptions };
}

describe("VideoPlayer", () => {
  afterEach(() => vi.unstubAllGlobals());

  it("renders the player region and builds the player with the given video id", async () => {
    const { PlayerCtor } = stubYt();
    render(<VideoPlayer videoId="abc123" seekRequest={null} nowPlayingLabel={null} onTimeUpdate={() => {}} />);

    expect(screen.getByRole("region", { name: "영상 플레이어" })).toBeInTheDocument();
    await waitFor(() =>
      expect(PlayerCtor).toHaveBeenCalledWith("youtube-player", expect.objectContaining({ videoId: "abc123" })),
    );
  });

  it("shows the now-playing overlay only when given a label", () => {
    stubYt();
    const { rerender } = render(
      <VideoPlayer videoId="abc123" seekRequest={null} nowPlayingLabel={null} onTimeUpdate={() => {}} />,
    );
    expect(screen.queryByText(/NOW PLAYING/)).not.toBeInTheDocument();

    rerender(<VideoPlayer videoId="abc123" seekRequest={null} nowPlayingLabel="사건의 지평선" onTimeUpdate={() => {}} />);
    expect(screen.getByText("NOW PLAYING — 사건의 지평선")).toBeInTheDocument();
  });

  it("polls the current time only while playing, and stops on unmount", async () => {
    const { player, PlayerCtor, getLastOptions } = stubYt();
    const onTimeUpdate = vi.fn();
    vi.useFakeTimers();

    const { unmount } = render(
      <VideoPlayer videoId="abc123" seekRequest={null} nowPlayingLabel={null} onTimeUpdate={onTimeUpdate} />,
    );
    await vi.waitFor(() => expect(PlayerCtor).toHaveBeenCalledTimes(1));
    const onStateChange = getLastOptions()?.events.onStateChange;

    // not playing yet: no polling
    vi.advanceTimersByTime(2000);
    expect(onTimeUpdate).not.toHaveBeenCalled();

    player.getCurrentTime.mockReturnValue(12);
    onStateChange?.({ data: 1 }); // PlayerState.PLAYING
    vi.advanceTimersByTime(500);
    vi.advanceTimersByTime(500);
    expect(onTimeUpdate).toHaveBeenCalledTimes(2);
    expect(onTimeUpdate).toHaveBeenLastCalledWith(12);

    onStateChange?.({ data: 2 }); // PlayerState.PAUSED (or any non-playing state)
    vi.advanceTimersByTime(2000);
    expect(onTimeUpdate).toHaveBeenCalledTimes(2); // no more calls once stopped

    onStateChange?.({ data: 1 }); // playing again
    vi.advanceTimersByTime(500);
    expect(onTimeUpdate).toHaveBeenCalledTimes(3);

    unmount();
    vi.advanceTimersByTime(2000);
    expect(onTimeUpdate).toHaveBeenCalledTimes(3); // cleaned up, no further polling

    vi.useRealTimers();
  });

  it("seeks and plays when the seek request's nonce changes", async () => {
    const { player, PlayerCtor } = stubYt();
    const { rerender } = render(
      <VideoPlayer videoId="abc123" seekRequest={null} nowPlayingLabel={null} onTimeUpdate={() => {}} />,
    );
    await waitFor(() => expect(PlayerCtor).toHaveBeenCalledTimes(1));
    expect(player.seekTo).not.toHaveBeenCalled();

    const first = { time: 90, nonce: 1 };
    rerender(<VideoPlayer videoId="abc123" seekRequest={first} nowPlayingLabel={null} onTimeUpdate={() => {}} />);
    expect(player.seekTo).toHaveBeenCalledWith(90, true);
    expect(player.playVideo).toHaveBeenCalledOnce();

    // the same seek request object (same nonce) rerendered: no additional seek
    rerender(<VideoPlayer videoId="abc123" seekRequest={first} nowPlayingLabel="x" onTimeUpdate={() => {}} />);
    expect(player.seekTo).toHaveBeenCalledOnce();
  });

  it("does nothing if the API resolves without window.YT becoming available", async () => {
    // Defensive: loadYouTubeIframeApi's own contract guarantees window.YT by the time it resolves, but this
    // guards against that contract ever being violated instead of crashing on `new undefined.Player(...)`.
    const spy = vi.spyOn(youtubeLib, "loadYouTubeIframeApi").mockResolvedValue(undefined);
    render(<VideoPlayer videoId="abc123" seekRequest={null} nowPlayingLabel={null} onTimeUpdate={() => {}} />);

    await waitFor(() => expect(spy).toHaveBeenCalled());
    expect(screen.getByRole("region", { name: "영상 플레이어" })).toBeInTheDocument();
  });
});
