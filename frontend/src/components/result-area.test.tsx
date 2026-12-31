import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { JSX } from "react";

vi.mock("./share-card", () => ({ ShareCard: vi.fn((): JSX.Element | null => null) }));

import type { Track } from "@/lib/tracks";
import type { Segment } from "@/lib/segments";
import type { YtPlayerOptions } from "@/lib/youtube";
import { ResultArea } from "./result-area";
import * as segmentTimeline from "./segment-timeline";
import { ShareCard } from "./share-card";
import { CARD, INPUT } from "./ui";

const SEGMENTS: Segment[] = [
  { startTime: 0, endTime: 600, label: "singing", confidence: null },
  { startTime: 600, endTime: 1200, label: "talk", confidence: null },
];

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
  const player = { seekTo: vi.fn(), playVideo: vi.fn(), pauseVideo: vi.fn(), getCurrentTime: vi.fn(() => 0), destroy: vi.fn() };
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
    vi.restoreAllMocks();
  });

  it("includes confident suggestions in the preview until the box is unchecked", () => {
    const candidate = track({ title: null, artist: null, suggestions: [{ id: "a", title: "별빛", artist: "가수 A", score: 0.91, lowConfidence: false }] });
    render(<ResultArea segments={[]} jobId={1} tracks={[candidate]} durationSeconds={300} sourceTitle="제목" videoId={null} onChange={vi.fn()} />);

    const checkbox = screen.getByRole("checkbox", { name: "추천 곡 포함" });
    const preview = screen.getByLabelText("댓글 미리보기");
    const download = screen.getByRole("button", { name: "TXT 받기" });
    expect(checkbox).toBeChecked();
    expect(preview).toHaveTextContent("01:40 가수 A - 별빛");
    expect(download).toBeEnabled();

    fireEvent.click(checkbox);
    expect(checkbox).not.toBeChecked();
    expect(screen.queryByLabelText("댓글 미리보기")).not.toBeInTheDocument();
    expect(download).toBeDisabled();

    fireEvent.click(checkbox);
    expect(checkbox).toBeChecked();
    expect(screen.getByLabelText("댓글 미리보기")).toHaveTextContent("01:40 가수 A - 별빛");
    expect(download).toBeEnabled();
  });

  it("hands loudness and tracks to the segment timeline", async () => {
    const timeline = vi.spyOn(segmentTimeline, "SegmentTimeline").mockReturnValue(null);
    const tracks = [track()];
    const loudness = [10, 20];
    const props = { segments: SEGMENTS, jobId: 1, tracks, durationSeconds: 1200, sourceTitle: "제목", onChange: vi.fn() };
    const { rerender } = render(<ResultArea {...props} videoId={null} loudness={loudness} />);
    expect(timeline.mock.calls.at(-1)?.[0]).toEqual(expect.objectContaining({ loudness, tracks }));

    const { PlayerCtor } = stubYt();
    rerender(<ResultArea {...props} videoId="abc123" loudness={loudness} />);
    await waitFor(() => expect(PlayerCtor).toHaveBeenCalledOnce());
    expect(timeline.mock.calls.at(-1)?.[0]).toEqual(expect.objectContaining({ loudness, tracks }));

    rerender(<ResultArea {...props} videoId={null} />);
    expect(timeline.mock.calls.at(-1)?.[0]).toEqual(expect.objectContaining({ loudness: null, tracks }));
  });

  it("puts sharing beside downloads inside the copy card", () => {
    vi.mocked(ShareCard).mockReturnValueOnce(<section aria-label="공유 링크" />);
    render(<ResultArea segments={[]} jobId={7} tracks={[]} durationSeconds={300} sourceTitle="제목" videoId={null} onChange={vi.fn()} />);

    const copy = screen.getByRole("region", { name: "유튜브 댓글용 타임스탬프" });
    const share = screen.getByRole("region", { name: "공유 링크" });
    const trackCard = screen.getByRole("heading", { name: "트랙 0개" }).parentElement;
    expect(copy).toContainElement(share);
    expect(copy.nextElementSibling).toBe(trackCard);
    expect(within(copy).getByRole("button", { name: "CSV 받기" }).parentElement?.nextElementSibling).toBe(share);
    expect(vi.mocked(ShareCard).mock.calls.at(-1)?.[0]).toEqual({ jobId: 7 });
  });

  it("places the candidate summary between the track heading and the search box", () => {
    const tracks = [track({ method: "segment", title: null })];
    render(<ResultArea segments={[]} jobId={1} tracks={tracks} durationSeconds={300} sourceTitle="제목" videoId={null} onChange={vi.fn()} />);

    const heading = screen.getByRole("heading", { name: "트랙 1개" });
    const summary = screen.getByRole("region", { name: "후보 안내" });
    const search = screen.getByRole("searchbox", { name: "트랙 검색" });
    expect(heading.nextElementSibling).toBe(summary);
    expect(summary.nextElementSibling).toBe(search.parentElement);
    expect(summary.textContent).toBe("가창 후보 1개 · 곡명 미확인 1개");
  });

  it("filters the track cards with the search box", async () => {
    const writeText = vi.fn().mockResolvedValue(undefined);
    vi.stubGlobal("navigator", { clipboard: { writeText } });
    const tracks = [track(), track({ id: 2, startTime: 300, endTime: null, title: "Sparks", artist: null })];
    render(<ResultArea segments={[]} jobId={1} tracks={tracks} durationSeconds={1200} sourceTitle="제목" videoId={null} onChange={vi.fn()} />);

    const search = screen.getByRole("searchbox", { name: "트랙 검색" });
    expect(search).toHaveValue("");
    expect(search).toHaveAttribute("placeholder", "곡명, 아티스트 검색");
    expect(search).toHaveClass(...INPUT.split(" "), "pl-9");
    expect(search.parentElement).toHaveClass("relative");
    expect(search.parentElement?.previousElementSibling).toBe(screen.getByRole("heading", { name: "트랙 2개" }));
    const icon = search.parentElement?.querySelector('svg[aria-hidden="true"]');
    expect(search.previousElementSibling).toBe(icon);
    expect(icon).toHaveClass("lucide-search", "pointer-events-none", "absolute", "top-1/2", "left-3", "size-4", "-translate-y-1/2", "text-on-surface-variant");
    const list = within(screen.getByRole("region", { name: "트랙 목록" }));
    const preview = screen.getByLabelText("댓글 미리보기");
    const comment = "01:40 윤하 - 사건의 지평선\n05:00 Sparks";
    expect(list.getAllByRole("listitem")).toHaveLength(2);
    expect(preview.textContent).toBe(comment);

    fireEvent.change(search, { target: { value: "sparks" } });
    expect(search).toHaveValue("sparks");
    expect(list.getAllByRole("listitem")).toHaveLength(1);
    expect(list.getByText("Sparks")).toBeVisible();
    expect(list.queryByText("사건의 지평선")).not.toBeInTheDocument();
    expect(preview.textContent).toBe(comment);
    await act(async () => fireEvent.click(screen.getByRole("button", { name: "전체 복사" })));
    expect(writeText).toHaveBeenCalledWith(comment);

    fireEvent.change(search, { target: { value: "" } });
    expect(list.getAllByRole("listitem")).toHaveLength(2);
  });

  it("applies the chosen format to the preview and copy", async () => {
    const writeText = vi.fn().mockResolvedValue(undefined);
    vi.stubGlobal("navigator", { clipboard: { writeText } });
    render(<ResultArea segments={[]} jobId={1} tracks={[track({ startTime: 872 })]} durationSeconds={15158} sourceTitle="제목" videoId={null} onChange={vi.fn()} />);

    const preview = screen.getByLabelText("댓글 미리보기");
    expect(preview.tagName).toBe("PRE");
    expect(preview.textContent).toBe("00:14:32 윤하 - 사건의 지평선");
    const select = screen.getByRole("combobox", { name: "댓글 형식" });
    fireEvent.change(select, { target: { value: "title-first" } });
    expect(select).toHaveValue("title-first");
    expect(preview.textContent).toBe("00:14:32 사건의 지평선 / 윤하");
    await act(async () => fireEvent.click(screen.getByRole("button", { name: "전체 복사" })));
    expect(writeText).toHaveBeenCalledWith("00:14:32 사건의 지평선 / 윤하");

    const blobs: Blob[] = [];
    vi.stubGlobal("URL", {
      createObjectURL: vi.fn((blob: Blob) => { blobs.push(blob); return "blob:format-test"; }),
      revokeObjectURL: vi.fn(),
    });
    vi.spyOn(HTMLAnchorElement.prototype, "click").mockImplementation(() => {});
    fireEvent.click(screen.getByRole("button", { name: "TXT 받기" }));
    expect(await blobs[0].text()).toBe("00:14:32 사건의 지평선 / 윤하");
  });

  it("puts the segment timeline under the player and seeks the player", async () => {
    const { player, PlayerCtor, getLastOptions } = stubYt();
    render(<ResultArea segments={SEGMENTS} jobId={1} tracks={[track()]} durationSeconds={1200} sourceTitle="제목" videoId="abc123" onChange={vi.fn()} />);

    const playerColumn = screen.getByRole("region", { name: "영상 플레이어" }).parentElement;
    const timeline = screen.getByRole("region", { name: "감지 구간" });
    expect(timeline.parentElement).toBe(playerColumn);
    expect(Array.from(playerColumn?.children ?? [], (child) => child.getAttribute("aria-label"))).toEqual([
      "영상 플레이어", "지금 재생 중", "감지 구간",
    ]);
    expect(screen.queryByTestId("segment-cursor")).not.toBeInTheDocument();
    await waitFor(() => expect(PlayerCtor).toHaveBeenCalledOnce());
    const bar = within(timeline).getByTestId("segment-bar");
    vi.spyOn(bar, "getBoundingClientRect").mockReturnValue(new DOMRect(0, 0, 400, 40));
    fireEvent.click(bar, { clientX: 100 });
    expect(player.seekTo).toHaveBeenLastCalledWith(300, true);
    fireEvent.click(bar, { clientX: 100 });
    expect(player.seekTo).toHaveBeenCalledTimes(2);
    expect(player.playVideo).toHaveBeenCalledTimes(2);
    fireEvent.click(screen.getByRole("button", { name: "사건의 지평선 재생" }));
    expect(player.seekTo).toHaveBeenLastCalledWith(100, true);

    vi.useFakeTimers();
    player.getCurrentTime.mockReturnValue(300);
    act(() => getLastOptions()?.events.onStateChange?.({ data: 1 }));
    act(() => vi.advanceTimersByTime(500));
    expect(within(timeline).getByTestId("segment-cursor").style.left).toBe("25%");
  });

  it("puts the segment timeline first for uploads", () => {
    render(<ResultArea segments={SEGMENTS} jobId={1} tracks={[]} durationSeconds={1200} sourceTitle="제목" videoId={null} onChange={vi.fn()} />);

    const area = screen.getByRole("region", { name: "분석 결과" });
    const timeline = screen.getByRole("region", { name: "감지 구간" });
    expect(area.firstElementChild).toBe(timeline);
    expect(timeline.nextElementSibling?.firstElementChild).toBe(screen.getByRole("region", { name: "유튜브 댓글용 타임스탬프" }));
    expect(within(timeline).queryByText("막대를 누르면 그 시각으로 이동해요")).not.toBeInTheDocument();
    expect(within(timeline).getByTestId("segment-bar")).not.toHaveClass("cursor-pointer");
    expect(within(timeline).queryByTestId("segment-cursor")).not.toBeInTheDocument();
    expect(screen.queryByRole("region", { name: "영상 플레이어" })).not.toBeInTheDocument();
  });

  it("lays out a player column and an actions column for youtube jobs", async () => {
    const { player, PlayerCtor, getLastOptions } = stubYt();
    const tracks = [track({ id: 1, startTime: 0, endTime: 40 }), track({ id: 2, startTime: 40, endTime: 100 }), track({ id: 3 })];
    render(<ResultArea segments={[]} jobId={1} tracks={tracks} durationSeconds={300} sourceTitle="제목" videoId="abc123" onChange={vi.fn()} />);

    const area = screen.getByRole("region", { name: "분석 결과" });
    expect(area).toHaveClass("grid", "gap-6", "lg:grid-cols-[minmax(0,3fr)_minmax(0,2fr)]", "lg:items-start");
    expect(area).not.toHaveClass("border");
    const [playerColumn, actionsColumn] = Array.from(area.children);
    expect(playerColumn).toHaveClass("flex", "flex-col", "gap-4");
    expect(playerColumn).not.toHaveClass("lg:sticky");
    expect(screen.getByRole("region", { name: "영상 플레이어" }).parentElement).toBe(playerColumn);
    const nowPlaying = screen.getByRole("region", { name: "지금 재생 중" });
    expect(nowPlaying.parentElement).toBe(playerColumn);
    expect(within(nowPlaying).getByText("트랙을 누르면 그 시각부터 재생돼요")).toBeInTheDocument();
    expect(actionsColumn).toHaveClass("lg:overflow-y-auto", "lg:overscroll-y-contain", "lg:max-h-[calc(100dvh-3rem)]");
    expect(actionsColumn).toHaveClass("flex", "min-w-0", "flex-col", "gap-6");
    const [copyCard, trackCard] = Array.from(actionsColumn.children);
    expect(copyCard).toBe(screen.getByRole("region", { name: "유튜브 댓글용 타임스탬프" }));
    expect(trackCard).toHaveClass(...CARD.split(" "), "flex", "flex-col", "gap-4", "p-4", "md:p-6");
    const heading = screen.getByRole("heading", { level: 2, name: "트랙 3개" });
    expect(heading.parentElement).toBe(trackCard);
    expect(heading).toHaveClass("flex", "items-center", "gap-2", "text-lg", "font-semibold", "text-on-surface");
    expect(heading.querySelector('svg[aria-hidden="true"]')).toHaveClass("lucide-list-music", "size-5", "shrink-0", "text-secondary");
    expect(within(heading).getByText("3개")).toHaveClass("text-sm", "font-normal", "text-on-surface-variant");
    expect(screen.getByRole("region", { name: "트랙 목록" }).parentElement).toBe(trackCard);
    expect(screen.getByRole("form", { name: "트랙 추가" }).parentElement?.parentElement).toBe(trackCard);
    expect(actionsColumn.children).toHaveLength(2);
    const controls = within(screen.getByRole("region", { name: "유튜브 댓글용 타임스탬프" }));
    const preview = controls.getByLabelText("댓글 미리보기");
    expect(preview.nextElementSibling).toContainElement(controls.getByRole("button", { name: "전체 복사" }));
    expect(screen.getAllByRole("button", { name: "전체 복사" })).toHaveLength(1);

    await waitFor(() => expect(PlayerCtor).toHaveBeenCalledOnce());
    vi.useFakeTimers();
    player.getCurrentTime.mockReturnValue(150);
    act(() => getLastOptions()?.events.onStateChange?.({ data: 1 }));
    act(() => vi.advanceTimersByTime(500));
    expect(within(nowPlaying).getByText("#3 NOW PLAYING")).toBeInTheDocument();
    expect(within(nowPlaying).getByText("사건의 지평선")).toBeInTheDocument();
    expect(within(nowPlaying).getByText("윤하")).toBeInTheDocument();
  });

  it("stacks one column for uploads and focuses the add form", () => {
    stubFetch();
    const scrollIntoView = vi.fn();
    Element.prototype.scrollIntoView = scrollIntoView;
    render(<ResultArea segments={[]} jobId={1} tracks={[]} durationSeconds={300} sourceTitle="제목" videoId={null} onChange={vi.fn()} />);

    const area = screen.getByRole("region", { name: "분석 결과" });
    expect(area).toHaveClass("flex", "flex-col", "gap-6");
    expect(area.className).not.toContain("grid");
    expect(area.lastElementChild).not.toHaveClass("lg:overflow-y-auto");
    expect(screen.queryByRole("region", { name: "영상 플레이어" })).not.toBeInTheDocument();
    expect(screen.queryByRole("region", { name: "지금 재생 중" })).not.toBeInTheDocument();
    expect(area.firstElementChild?.firstElementChild).toBe(screen.getByRole("region", { name: "유튜브 댓글용 타임스탬프" }));
    const start = screen.getByLabelText("시작 시각");
    fireEvent.click(screen.getByRole("button", { name: "직접 곡 추가" }));
    expect(scrollIntoView).toHaveBeenCalledWith({ block: "center" });
    expect(scrollIntoView.mock.contexts[0]).toBe(start);
    expect(start).toHaveFocus();

    scrollIntoView.mockClear();
    vi.spyOn(document, "getElementById").mockReturnValueOnce(null);
    fireEvent.click(screen.getByRole("button", { name: "직접 곡 추가" }));
    expect(scrollIntoView).not.toHaveBeenCalled();
  });

  it("shows the player when a video id is given", async () => {
    stubYt();
    stubFetch();
    render(
      <ResultArea segments={[]} jobId={1} tracks={[]} durationSeconds={300} sourceTitle="제목" videoId="abc123" onChange={vi.fn()} />,
    );
    expect(screen.getByRole("region", { name: "영상 플레이어" })).toBeInTheDocument();
  });

  it("shows nothing in its place when there is no video id", () => {
    stubFetch();
    render(
      <ResultArea segments={[]} jobId={1} tracks={[]} durationSeconds={300} sourceTitle="제목" videoId={null} onChange={vi.fn()} />,
    );
    expect(screen.queryByRole("region", { name: "영상 플레이어" })).not.toBeInTheDocument();
  });

  it("marks no track as playing before playback starts", () => {
    stubYt();
    stubFetch();
    render(
      <ResultArea segments={[]}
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
      <ResultArea segments={[]}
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
    act(() => onStateChange?.({ data: 1 })); // PLAYING: ResultArea's onTimeUpdate receives 150 via the first poll tick
    act(() => vi.advanceTimersByTime(500));

    act(() => onStateChange?.({ data: 2 })); // stops polling; the highlight is the last known value, kept as-is
    act(() => vi.advanceTimersByTime(1500));
    expect(player.getCurrentTime).toHaveBeenCalledTimes(3);
    expect(screen.getByText("일시정지됨")).toBeInTheDocument();
    expect(screen.queryByText("재생 중")).not.toBeInTheDocument();
  });

  it("shows the untitled fallback and clears the indicator outside any track", async () => {
    const { player, PlayerCtor, getLastOptions } = stubYt();
    render(
      <ResultArea segments={[]} jobId={1} tracks={[track({ title: null })]} durationSeconds={300} sourceTitle={null} videoId="abc123" onChange={vi.fn()} />,
    );
    await waitFor(() => expect(PlayerCtor).toHaveBeenCalledOnce());
    vi.useFakeTimers();
    player.getCurrentTime.mockReturnValue(150);
    act(() => getLastOptions()?.events.onStateChange?.({ data: 1 }));
    act(() => vi.advanceTimersByTime(500));
    expect(within(screen.getByRole("region", { name: "지금 재생 중" })).getByText("곡명 미확인")).toBeInTheDocument();
    player.getCurrentTime.mockReturnValue(250);
    act(() => vi.advanceTimersByTime(500));
    expect(screen.queryByText("재생 중")).not.toBeInTheDocument();
    expect(screen.queryByText(/NOW PLAYING/)).not.toBeInTheDocument();
  });

  async function setupPlayback() {
    const { player, PlayerCtor, getLastOptions } = stubYt();
    const tracks = [track({ title: "A" }), track({ id: 2, title: "B", startTime: 200, endTime: 300 })];
    render(<ResultArea segments={SEGMENTS} jobId={1} tracks={tracks} durationSeconds={1200} sourceTitle="제목" videoId="abc123" onChange={vi.fn()} />);
    await waitFor(() => expect(PlayerCtor).toHaveBeenCalledOnce());

    function state(data: number, time: number) {
      player.getCurrentTime.mockReturnValue(time);
      act(() => getLastOptions()?.events.onStateChange?.({ data }));
    }
    return { player, state };
  }

  function playButton(title: string) {
    return screen.getByRole("button", { name: new RegExp(`^${title} (?:재생|일시정지|이어서 재생)$`) });
  }

  it("toggles the same track between pause and resume and starts another from its start", async () => {
    const { player, state } = await setupPlayback();
    fireEvent.click(playButton("A"));
    expect(player.seekTo).toHaveBeenCalledExactlyOnceWith(100, true);
    expect(player.playVideo).toHaveBeenCalledOnce();
    expect(player.seekTo).toHaveBeenCalledBefore(player.playVideo);

    state(1, 150);
    fireEvent.click(playButton("A"));
    expect(player.pauseVideo).toHaveBeenCalledOnce();
    expect(player.seekTo).toHaveBeenCalledOnce();
    expect(player.playVideo).toHaveBeenCalledOnce();

    state(2, 150);
    fireEvent.click(playButton("A"));
    expect(player.playVideo).toHaveBeenCalledTimes(2);
    expect(player.seekTo).toHaveBeenCalledOnce();

    state(1, 150);
    fireEvent.click(playButton("B"));
    expect(player.seekTo).toHaveBeenCalledTimes(2);
    expect(player.seekTo).toHaveBeenLastCalledWith(200, true);
    expect(player.playVideo).toHaveBeenCalledTimes(3);
    expect(player.seekTo.mock.invocationCallOrder[1]).toBeLessThan(player.playVideo.mock.invocationCallOrder[2]);
  });

  it("follows a seek and pause made inside the youtube player", async () => {
    const { player, state } = await setupPlayback();
    fireEvent.click(playButton("A"));
    state(1, 150);
    state(3, 250);
    state(2, 250);
    expect(within(screen.getByRole("region", { name: "지금 재생 중" })).getByText("B")).toBeVisible();
    expect(playButton("B").closest("li")).toHaveClass("border-secondary");
    expect(playButton("A").closest("li")).not.toHaveClass("border-secondary");

    fireEvent.click(playButton("B"));
    expect(player.playVideo).toHaveBeenCalledTimes(2);
    expect(player.seekTo).toHaveBeenCalledExactlyOnceWith(100, true);
    expect(player.pauseVideo).not.toHaveBeenCalled();
  });

  it("keeps seeking and playing from the timeline", async () => {
    const { player, state } = await setupPlayback();
    state(2, 150);
    const bar = screen.getByTestId("segment-bar");
    vi.spyOn(bar, "getBoundingClientRect").mockReturnValue(new DOMRect(0, 0, 400, 40));
    fireEvent.click(bar, { clientX: 100 });
    expect(player.seekTo).toHaveBeenCalledExactlyOnceWith(300, true);
    expect(player.playVideo).toHaveBeenCalledOnce();
    expect(player.pauseVideo).not.toHaveBeenCalled();
    expect(screen.getByTestId("segment-cursor").style.left).toBe("25%");

    state(1, 150);
    fireEvent.click(playButton("B"));
    fireEvent.click(playButton("B"));
    expect(player.pauseVideo).toHaveBeenCalledOnce();
    expect(player.seekTo.mock.calls).toEqual([[300, true], [200, true]]);
  });

  it("passes the playback status to the track list", async () => {
    const { player, state } = await setupPlayback();
    fireEvent.click(screen.getByRole("button", { name: "A 재생" }));
    state(1, 150);
    const playing = screen.getByRole("button", { name: "A 일시정지" });
    expect(within(playing).getByText("재생 중")).toBeVisible();

    state(3, 250);
    state(2, 250);
    const paused = screen.getByRole("button", { name: "B 이어서 재생" });
    expect(within(paused).getByText("일시정지됨")).toHaveClass("text-sm", "font-semibold", "text-on-surface-variant");
    expect(screen.queryByText("재생 중")).not.toBeInTheDocument();
    const idle = screen.getByRole("button", { name: "A 재생" });
    expect(within(idle).queryByText("일시정지됨")).toBeNull();

    expect(player.playVideo).toHaveBeenCalledOnce();
    fireEvent.click(paused);
    expect(player.seekTo).toHaveBeenCalledExactlyOnceWith(100, true);
    expect(player.playVideo).toHaveBeenCalledTimes(2);
  });
});
