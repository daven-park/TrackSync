import { render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import type { PlayerCommand } from "@/lib/player";
import * as youtubeLib from "@/lib/youtube";
import type { YtPlayerOptions } from "@/lib/youtube";
import { VideoPlayer } from "./video-player";

function stubYt(autoReady = true) {
  const player = { seekTo: vi.fn(), playVideo: vi.fn(), pauseVideo: vi.fn(), getCurrentTime: vi.fn(() => 0), destroy: vi.fn() };
  let lastOptions: YtPlayerOptions | undefined;
  const PlayerCtor = vi.fn(function Player(elementId: string, options: YtPlayerOptions) {
    expect(elementId).toBe("youtube-player");
    lastOptions = options;
    if (autoReady) void Promise.resolve().then(() => options.events.onReady?.({ target: player }));
    return player;
  });
  vi.stubGlobal("YT", { Player: PlayerCtor, PlayerState: { PLAYING: 1 } });
  return { player, PlayerCtor, getLastOptions: () => lastOptions };
}

describe("VideoPlayer", () => {
  afterEach(() => {
    vi.useRealTimers();
    vi.unstubAllGlobals();
    vi.restoreAllMocks();
  });

  it("renders the player region and builds the player with the given video id", async () => {
    const { PlayerCtor } = stubYt();
    render(<VideoPlayer videoId="abc123" command={null} onPlaybackChange={() => {}} />);

    expect(screen.getByRole("region", { name: "영상 플레이어" })).toBeInTheDocument();
    await waitFor(() =>
      expect(PlayerCtor).toHaveBeenCalledWith("youtube-player", expect.objectContaining({ videoId: "abc123", width: "100%", height: "100%" })),
    );
  });

  it("has no overlay and no width cap", () => {
    stubYt();
    render(<VideoPlayer videoId="abc123" command={null} onPlaybackChange={() => {}} />);

    const region = screen.getByRole("region", { name: "영상 플레이어" });
    expect(region).not.toHaveTextContent("NOW PLAYING");
    expect(region).toHaveClass("relative", "aspect-video", "w-full", "overflow-hidden", "rounded-2xl", "bg-surface-container");
    expect(region).not.toHaveClass("max-w-2xl");
  });

  it("reports each state change with the current time and polls only while playing or buffering", async () => {
    const { player, PlayerCtor, getLastOptions } = stubYt();
    const onPlaybackChange = vi.fn();
    vi.useFakeTimers();

    const { unmount } = render(
      <VideoPlayer videoId="abc123" command={null} onPlaybackChange={onPlaybackChange} />,
    );
    await vi.waitFor(() => expect(PlayerCtor).toHaveBeenCalledTimes(1));
    const onStateChange = getLastOptions()?.events.onStateChange;

    // not playing yet: no polling
    vi.advanceTimersByTime(2000);
    expect(onPlaybackChange).not.toHaveBeenCalled();

    const change = (data: number) => onStateChange?.({ data });
    change(-1);
    expect(onPlaybackChange).toHaveBeenLastCalledWith({ status: "unstarted", time: null });
    change(5);
    expect(onPlaybackChange).toHaveBeenLastCalledWith({ status: "cued", time: null });
    expect(player.getCurrentTime).not.toHaveBeenCalled();

    player.getCurrentTime.mockReturnValue(12);
    change(1);
    expect(onPlaybackChange).toHaveBeenLastCalledWith({ status: "playing", time: 12 });
    player.getCurrentTime.mockReturnValue(13);
    vi.advanceTimersByTime(499);
    change(99);
    expect(onPlaybackChange).toHaveBeenCalledTimes(3);
    vi.advanceTimersByTime(1);
    expect(onPlaybackChange).toHaveBeenLastCalledWith({ status: "playing", time: 13 });

    player.getCurrentTime.mockReturnValue(40);
    change(3);
    expect(onPlaybackChange).toHaveBeenLastCalledWith({ status: "buffering", time: 40 });
    player.getCurrentTime.mockReturnValue(41);
    vi.advanceTimersByTime(500);
    expect(onPlaybackChange).toHaveBeenLastCalledWith({ status: "buffering", time: 41 });
    player.getCurrentTime.mockReturnValue(42);
    change(2);
    expect(onPlaybackChange).toHaveBeenLastCalledWith({ status: "paused", time: 42 });
    vi.advanceTimersByTime(2000);
    expect(onPlaybackChange).toHaveBeenCalledTimes(7);

    change(1);
    player.getCurrentTime.mockReturnValue(60);
    change(0);
    expect(onPlaybackChange).toHaveBeenLastCalledWith({ status: "ended", time: 60 });
    vi.advanceTimersByTime(2000);
    expect(onPlaybackChange).toHaveBeenCalledTimes(9);
    player.getCurrentTime.mockReturnValue(0);
    change(5);
    expect(onPlaybackChange).toHaveBeenLastCalledWith({ status: "cued", time: 0 });
    change(1);
    unmount();
    vi.advanceTimersByTime(2000);
    expect(onPlaybackChange).toHaveBeenCalledTimes(11);
  });

  it("seeks and plays when the seek request's nonce changes", async () => {
    const { player, PlayerCtor } = stubYt();
    const onPlaybackChange = vi.fn();
    const { rerender } = render(
      <VideoPlayer videoId="abc123" command={null} onPlaybackChange={onPlaybackChange} />,
    );
    await waitFor(() => expect(PlayerCtor).toHaveBeenCalledTimes(1));
    expect(player.seekTo).not.toHaveBeenCalled();

    const first: PlayerCommand = { kind: "seek", seconds: 90, nonce: 1 };
    rerender(<VideoPlayer videoId="abc123" command={first} onPlaybackChange={onPlaybackChange} />);
    expect(player.seekTo).toHaveBeenCalledWith(90, true);
    expect(player.playVideo).toHaveBeenCalledOnce();

    // the same seek request object (same nonce) rerendered: no additional seek
    rerender(<VideoPlayer videoId="abc123" command={first} onPlaybackChange={onPlaybackChange} />);
    expect(player.seekTo).toHaveBeenCalledOnce();
  });

  it("keeps only the latest seek until the player is ready and ignores a repeated nonce", async () => {
    const { player, PlayerCtor, getLastOptions } = stubYt(false);
    const onPlaybackChange = vi.fn();
    const { rerender } = render(<VideoPlayer videoId="abc123" command={{ kind: "seek", seconds: 10, nonce: 1 }} onPlaybackChange={onPlaybackChange} />);
    await waitFor(() => expect(PlayerCtor).toHaveBeenCalledOnce());
    expect(player.seekTo).not.toHaveBeenCalled();
    rerender(<VideoPlayer videoId="abc123" command={{ kind: "seek", seconds: 90, nonce: 2 }} onPlaybackChange={onPlaybackChange} />);
    expect(player.seekTo).not.toHaveBeenCalled();
    getLastOptions()?.events.onReady?.({ target: player });
    expect(player.seekTo).toHaveBeenCalledExactlyOnceWith(90, true);
    expect(player.playVideo).toHaveBeenCalledOnce();
    rerender(<VideoPlayer videoId="abc123" command={{ kind: "seek", seconds: 90, nonce: 2 }} onPlaybackChange={onPlaybackChange} />);
    getLastOptions()?.events.onReady?.({ target: player });
    expect(player.seekTo).toHaveBeenCalledOnce();
  });

  it("destroys an unmounted player and ignores late ready and state events", async () => {
    const { player, PlayerCtor, getLastOptions } = stubYt(false);
    const onPlaybackChange = vi.fn();
    const { unmount } = render(<VideoPlayer videoId="abc123" command={{ kind: "seek", seconds: 10, nonce: 1 }} onPlaybackChange={onPlaybackChange} />);
    await waitFor(() => expect(PlayerCtor).toHaveBeenCalledOnce());
    const events = getLastOptions()?.events;
    vi.useFakeTimers();
    unmount();
    expect(player.destroy).toHaveBeenCalledOnce();
    events?.onReady?.({ target: player });
    events?.onStateChange?.({ data: 1 });
    vi.advanceTimersByTime(1000);
    expect(player.playVideo).not.toHaveBeenCalled();
    expect(player.getCurrentTime).not.toHaveBeenCalled();
    expect(onPlaybackChange).not.toHaveBeenCalled();
  });

  it("does nothing if the API resolves without window.YT becoming available", async () => {
    // Defensive: loadYouTubeIframeApi's own contract guarantees window.YT by the time it resolves, but this
    // guards against that contract ever being violated instead of crashing on `new undefined.Player(...)`.
    const spy = vi.spyOn(youtubeLib, "loadYouTubeIframeApi").mockResolvedValue(undefined);
    render(<VideoPlayer videoId="abc123" command={null} onPlaybackChange={() => {}} />);

    await waitFor(() => expect(spy).toHaveBeenCalled());
    expect(screen.getByRole("region", { name: "영상 플레이어" })).toBeInTheDocument();
  });
});
