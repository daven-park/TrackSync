import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import type { Track } from "@/lib/tracks";
import type { YtPlayerOptions } from "@/lib/youtube";
import { ResultArea } from "./result-area";
import { CARD } from "./ui";

function track(overrides: Partial<Track> = {}): Track {
  return {
    id: 1,
    startTime: 100,
    endTime: 200,
    title: "사건의 지평선",
    artist: "윤하",
    note: null,
    confidence: null,
    kind: "song",
    method: "manual",
    ...overrides,
  };
}

function stubYt() {
  const player = { seekTo: vi.fn(), playVideo: vi.fn(), getCurrentTime: vi.fn(() => 0), destroy: vi.fn() };
  let lastOptions: YtPlayerOptions | undefined;
  const PlayerCtor = vi.fn(function Player(elementId: string, options: YtPlayerOptions) {
    lastOptions = options;
    void Promise.resolve().then(() => options.events.onReady?.({ target: player }));
    return player;
  });
  vi.stubGlobal("YT", { Player: PlayerCtor, PlayerState: { PLAYING: 1 } });
  return { player, PlayerCtor, getLastOptions: () => lastOptions };
}

function stubFetch() {
  // ExportButtons/CommentPreview do not fetch; keep this just in case a future change needs it.
  vi.stubGlobal("fetch", vi.fn());
}

describe("ResultArea", () => {
  afterEach(() => {
    vi.useRealTimers();
    vi.unstubAllGlobals();
  });

  it("draws the result area as a card", () => {
    stubFetch();
    render(<ResultArea jobId={1} tracks={[]} durationSeconds={300} sourceTitle="제목" videoId={null} onChange={vi.fn()} />);

    expect(screen.getByRole("region", { name: "분석 결과" })).toHaveClass(...CARD.split(" "), "p-4", "md:p-6");
    expect(screen.getByRole("heading", { level: 2, name: "트랙" })).toHaveClass("text-lg", "font-semibold");
  });

  it("shows the player when a video id is given", async () => {
    stubYt();
    stubFetch();
    render(
      <ResultArea jobId={1} tracks={[]} durationSeconds={300} sourceTitle="제목" videoId="abc123" onChange={vi.fn()} />,
    );
    expect(screen.getByRole("region", { name: "영상 플레이어" })).toBeInTheDocument();
  });

  it("shows nothing in its place when there is no video id", () => {
    stubFetch();
    render(
      <ResultArea jobId={1} tracks={[]} durationSeconds={300} sourceTitle="제목" videoId={null} onChange={vi.fn()} />,
    );
    expect(screen.queryByRole("region", { name: "영상 플레이어" })).not.toBeInTheDocument();
  });

  it("marks no track as playing before playback starts", () => {
    stubYt();
    stubFetch();
    render(
      <ResultArea
        jobId={1}
        tracks={[track()]}
        durationSeconds={300}
        sourceTitle="제목"
        videoId="abc123"
        onChange={vi.fn()}
      />,
    );
    expect(screen.queryByText("재생 중")).not.toBeInTheDocument();
    expect(screen.queryByText(/NOW PLAYING/)).not.toBeInTheDocument();
  });

  it("seeks the stubbed player on a track click, highlights it while playing, and keeps the highlight when paused", async () => {
    const { player, PlayerCtor, getLastOptions } = stubYt();
    stubFetch();
    const tracks = [track({ id: 1, startTime: 100, endTime: 200, title: "사건의 지평선" })];
    render(
      <ResultArea
        jobId={1}
        tracks={tracks}
        durationSeconds={300}
        sourceTitle="제목"
        videoId="abc123"
        onChange={vi.fn()}
      />,
    );
    await waitFor(() => expect(PlayerCtor).toHaveBeenCalledTimes(1));

    fireEvent.click(screen.getByRole("button", { name: "사건의 지평선 재생" }));
    expect(player.seekTo).toHaveBeenCalledWith(100, true);
    expect(player.playVideo).toHaveBeenCalledOnce();

    player.getCurrentTime.mockReturnValue(150);
    fireEvent.click(screen.getByRole("button", { name: "사건의 지평선 재생" }));
    expect(player.playVideo).toHaveBeenCalledTimes(2);

    vi.useFakeTimers();
    const onStateChange = getLastOptions()?.events.onStateChange;
    onStateChange?.({ data: 1 }); // PLAYING: ResultArea's onTimeUpdate receives 150 via the first poll tick
    act(() => vi.advanceTimersByTime(500));
    expect(screen.getByText("NOW PLAYING — 사건의 지평선")).toBeInTheDocument();

    onStateChange?.({ data: 2 }); // stops polling; the highlight is the last known value, kept as-is
    act(() => vi.advanceTimersByTime(1500));
    expect(player.getCurrentTime).toHaveBeenCalledOnce();
    expect(screen.getByText("재생 중")).toBeInTheDocument();
    expect(screen.getByText("NOW PLAYING — 사건의 지평선")).toBeInTheDocument();
  });

  it("shows the untitled fallback and clears the indicator outside any track", async () => {
    const { player, PlayerCtor, getLastOptions } = stubYt();
    render(
      <ResultArea jobId={1} tracks={[track({ title: null })]} durationSeconds={300} sourceTitle={null} videoId="abc123" onChange={vi.fn()} />,
    );
    await waitFor(() => expect(PlayerCtor).toHaveBeenCalledOnce());
    vi.useFakeTimers();
    player.getCurrentTime.mockReturnValue(150);
    getLastOptions()?.events.onStateChange?.({ data: 1 });
    act(() => vi.advanceTimersByTime(500));
    expect(screen.getByText("NOW PLAYING — 미정")).toBeInTheDocument();
    player.getCurrentTime.mockReturnValue(250);
    act(() => vi.advanceTimersByTime(500));
    expect(screen.queryByText("재생 중")).not.toBeInTheDocument();
    expect(screen.queryByText(/NOW PLAYING/)).not.toBeInTheDocument();
  });
});
