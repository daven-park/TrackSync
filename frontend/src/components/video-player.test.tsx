import { render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import * as youtubeLib from "@/lib/youtube";
import { VideoPlayer } from "./video-player";

function stubYt() {
  const player = { seekTo: vi.fn(), playVideo: vi.fn(), getCurrentTime: vi.fn(() => 0) };
  const PlayerCtor = vi.fn(function Player() {
    return player;
  });
  vi.stubGlobal("YT", { Player: PlayerCtor, PlayerState: { PLAYING: 1 } });
  return { player, PlayerCtor };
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

  it("does nothing if the API resolves without window.YT becoming available", async () => {
    // Defensive: loadYouTubeIframeApi's own contract guarantees window.YT by the time it resolves, but this
    // guards against that contract ever being violated instead of crashing on `new undefined.Player(...)`.
    const spy = vi.spyOn(youtubeLib, "loadYouTubeIframeApi").mockResolvedValue(undefined);
    render(<VideoPlayer videoId="abc123" seekRequest={null} nowPlayingLabel={null} onTimeUpdate={() => {}} />);

    await waitFor(() => expect(spy).toHaveBeenCalled());
    expect(screen.getByRole("region", { name: "영상 플레이어" })).toBeInTheDocument();
  });
});
