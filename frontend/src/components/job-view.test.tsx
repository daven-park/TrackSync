import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

vi.mock("./share-card", () => ({ ShareCard: () => null }));

import type { YtPlayerOptions } from "@/lib/youtube";

import { JobView } from "./job-view";
import { CARD, LINK } from "./ui";

type Step = { label: string; done: boolean };

const STEP_LABELS = ["대기열 등록", "다운로드", "오디오 추출", "세그먼트 생성"];

function steps(doneCount: number): Step[] {
  return STEP_LABELS.map((label, index) => ({ label, done: index < doneCount }));
}

function jobBody(status: string, overrides: Record<string, unknown> = {}) {
  return {
    status,
    progressText: "분석 중 (2/5)",
    steps: steps(4),
    progress: null,
    updatedAt: new Date(2026, 9, 10, 12, 5).toISOString(),
    ...overrides,
  };
}

function timelineBody(overrides: Record<string, unknown> = {}) {
  return {
    segments: [],
    tracks: [],
    sourceTitle: "240518 노래방송 다시보기",
    platform: "youtube",
    sourceUrl: null,
    thumbnailUrl: null,
    channelName: null,
    durationSeconds: 15158,
    ...overrides,
  };
}

function reply(body: unknown, status = 200) {
  return { ok: status >= 200 && status < 300, status, json: async () => body };
}

// Answers /timeline/{id} and /jobs/{id} by URL.
function stubApi(job: unknown, timeline: unknown = timelineBody()) {
  const fetchMock = vi.fn(async (url: string) => reply(url.includes("/timeline/") ? timeline : job));
  vi.stubGlobal("fetch", fetchMock);
  return fetchMock;
}

describe("JobView", () => {
  afterEach(() => {
    vi.useRealTimers();
    vi.unstubAllGlobals();
  });

  it("passes the timeline loudness through", async () => {
    for (const fields of [{ loudness: [10, 20] }, { loudness: null }, {}]) {
      stubApi(jobBody("done"), timelineBody(fields));
      const { unmount } = render(<JobView jobId={7} />);
      expect(await screen.findByRole("region", { name: "분석 결과" })).toBeInTheDocument();
      unmount();
    }
    vi.useFakeTimers();
    stubApi(jobBody("done"), timelineBody({ loudness: [500] }));
    render(<JobView jobId={7} />);
    await act(() => vi.advanceTimersByTimeAsync(8000));
    expect(screen.getByText("작업 상태를 불러오지 못했어요")).toBeInTheDocument();
    expect(screen.queryByRole("region", { name: "분석 결과" })).not.toBeInTheDocument();
  });

  it("uses the wide page width", async () => {
    stubApi(jobBody("done"));
    render(<JobView jobId={7} />);

    await screen.findByRole("region", { name: "작업 요약" });
    expect(screen.getByRole("main")).toHaveClass("max-w-6xl");
    expect(screen.getByRole("main")).not.toHaveClass("max-w-3xl");
  });

  it.each([
    { platform: "youtube", description: "a youtube job with a parseable source url" },
    { platform: "upload", description: "a linked upload" },
  ])("shows the video player for $description", async ({ platform }) => {
    const Player = vi.fn(function (_elementId: string, options: YtPlayerOptions) {
      const player = { seekTo: vi.fn(), playVideo: vi.fn(), pauseVideo: vi.fn(), getCurrentTime: vi.fn(() => 0), destroy: vi.fn() };
      void Promise.resolve().then(() => options.events.onReady?.({ target: player }));
      return player;
    });
    vi.stubGlobal("YT", { Player, PlayerState: { PLAYING: 1 } });
    stubApi(jobBody("done"), timelineBody({ platform, sourceUrl: "https://www.youtube.com/watch?v=YXcQtsZGdYc" }));
    render(<JobView jobId={7} />);
    expect(await screen.findByRole("region", { name: "영상 플레이어" })).toBeInTheDocument();
    await waitFor(() => expect(Player).toHaveBeenCalledWith("youtube-player", expect.objectContaining({ videoId: "YXcQtsZGdYc" })));
  });

  it("shows no player for an upload job without a playback link", async () => {
    stubApi(jobBody("done"), timelineBody({ platform: "upload", sourceUrl: null }));
    render(<JobView jobId={7} />);
    await screen.findByRole("region", { name: "분석 결과" });
    expect(screen.queryByRole("region", { name: "영상 플레이어" })).not.toBeInTheDocument();
  });

  it("shows no player when the source url cannot be parsed", async () => {
    for (const sourceUrl of [null, "not a url"]) {
      stubApi(jobBody("done"), timelineBody({ sourceUrl }));
      const { unmount } = render(<JobView jobId={7} />);
      await screen.findByRole("region", { name: "분석 결과" });
      expect(screen.queryByRole("region", { name: "영상 플레이어" })).not.toBeInTheDocument();
      unmount();
    }
  });

  it("rejects a timeline with a non-string source url", async () => {
    vi.useFakeTimers();
    stubApi(jobBody("done"), timelineBody({ sourceUrl: 123 }));
    render(<JobView jobId={7} />);
    await act(() => vi.advanceTimersByTimeAsync(8000));
    expect(screen.getByText("작업 상태를 불러오지 못했어요")).toBeInTheDocument();
  });

  it("shows progress while the job runs", async () => {
    const fetchMock = stubApi(jobBody("extracting_audio", { progressText: "오디오 추출 중", steps: steps(2) }));
    render(<JobView jobId={7} />);

    expect(screen.getByText("불러오는 중")).toBeInTheDocument();
    const panel = await screen.findByRole("region", { name: "진행 상황" });
    expect(within(panel).getByText("오디오 추출 중")).toBeInTheDocument();
    expect(screen.queryByText("불러오는 중")).not.toBeInTheDocument();
    expect(fetchMock).toHaveBeenCalledWith("http://localhost:8000/jobs/7", { credentials: "include" });

    const items = screen.getAllByRole("listitem");
    expect(items.map((item) => item.textContent)).toEqual(STEP_LABELS.map((label, index) => `${index < 2 ? "✓" : "○"}${label}`));
    expect(within(items[0]).getByRole("img", { name: "완료" })).toBeInTheDocument();
    expect(within(items[3]).getByRole("img", { name: "대기" })).toBeInTheDocument();
    const bar = screen.getByRole("progressbar");
    expect(bar).toHaveAttribute("aria-valuenow", "2");
    expect(bar).toHaveAttribute("aria-valuemax", "4");
  });

  it("shows chunk progress in the bar while segmenting", async () => {
    stubApi(jobBody("segmenting", { steps: steps(3), progress: { done: 2, total: 5 } }));
    render(<JobView jobId={7} />);

    const panel = await screen.findByRole("region", { name: "진행 상황" });
    expect(within(panel).getByText("분석 중 (2/5)")).toBeInTheDocument();
    const bar = within(panel).getByRole("progressbar");
    expect(bar).toHaveAttribute("aria-valuenow", "2");
    expect(bar).toHaveAttribute("aria-valuemax", "5");
    expect(bar.firstElementChild).toHaveStyle({ width: "40%" });
    const items = within(panel).getAllByRole("listitem");
    expect(items.map((item) => item.textContent)).toEqual(STEP_LABELS.map((label, index) => `${index < 3 ? "✓" : "○"}${label}`));
  });

  it("bars finished steps out of four when there is no chunk progress", async () => {
    // A stage in progress is not a finished step, so the bar starts empty and never fills before the job ends.
    for (const [status, finishedSteps, width] of [
      ["queued", 0, "0%"],
      ["downloading", 1, "25%"],
      ["extracting_audio", 2, "50%"],
      ["segmenting", 3, "75%"], // no chunks to count yet
    ] as const) {
      stubApi(jobBody(status, { steps: steps(finishedSteps) }));
      const { unmount } = render(<JobView jobId={7} />);
      const bar = await screen.findByRole("progressbar");
      expect(bar).toHaveAttribute("aria-valuenow", String(finishedSteps));
      expect(bar).toHaveAttribute("aria-valuemax", "4");
      expect(bar.firstElementChild).toHaveStyle({ width });
      unmount();
    }
  });

  it("bars finished steps out of three for an upload job", async () => {
    // An upload has no download step: the API sends three steps and the bar counts those (specs/025).
    const uploadSteps = ["대기열 등록", "오디오 추출", "세그먼트 생성"].map((label, index) => ({ label, done: index < 1 }));
    stubApi(jobBody("extracting_audio", { progressText: "오디오 추출 중", steps: uploadSteps }));
    render(<JobView jobId={7} />);

    const bar = await screen.findByRole("progressbar");
    expect(bar).toHaveAttribute("aria-valuenow", "1");
    expect(bar).toHaveAttribute("aria-valuemax", "3");
    expect(bar.firstElementChild).toHaveStyle({ width: `${(1 / 3) * 100}%` });
    const items = within(screen.getByRole("region", { name: "진행 상황" })).getAllByRole("listitem");
    expect(items.map((item) => item.textContent)).toEqual(["✓대기열 등록", "○오디오 추출", "○세그먼트 생성"]);
    expect(screen.queryByText("다운로드")).not.toBeInTheDocument();
  });

  it("loads the timeline for the header", async () => {
    let answerTimeline: (value: unknown) => void = () => {};
    const timelineReply = new Promise((resolve) => (answerTimeline = resolve));
    const fetchMock = vi.fn(async (url: string) =>
      url.includes("/timeline/") ? timelineReply : reply(jobBody("segmenting")),
    );
    vi.stubGlobal("fetch", fetchMock);
    render(<JobView jobId={7} />);

    await screen.findByText("분석 중 (2/5)");
    expect(screen.queryByRole("heading", { level: 1 })).not.toBeInTheDocument();

    answerTimeline(reply(timelineBody()));
    expect(await screen.findByRole("heading", { level: 1, name: "240518 노래방송 다시보기" })).toBeInTheDocument();
    expect(screen.getByText("YouTube")).toBeInTheDocument();
    expect(screen.getByText("영상 길이 4시간 12분")).toBeInTheDocument();
    expect(fetchMock).toHaveBeenCalledWith("http://localhost:8000/timeline/7", { credentials: "include" });
  });

  it("shows the stage word in the header while the job runs", async () => {
    stubApi(jobBody("downloading", { progressText: "다운로드 중", steps: steps(1) }));
    render(<JobView jobId={7} />);

    const header = await screen.findByRole("region", { name: "작업 요약" });
    expect(within(header).getByText("다운로드 중")).toBeInTheDocument();
  });

  it("shows the finish time for done and partial jobs only", async () => {
    const finished = "분석 완료 2026.10.10 12:05";
    for (const [status, shown] of [
      ["done", true],
      ["partial", true],
      ["failed", false],
      ["segmenting", false],
    ] as const) {
      stubApi(jobBody(status));
      const { unmount } = render(<JobView jobId={7} />);
      await screen.findByRole("region", { name: "작업 요약" });
      if (shown) expect(screen.getByText(finished)).toBeInTheDocument();
      else expect(screen.queryByText(/분석 완료/)).not.toBeInTheDocument();
      unmount();
    }
  });

  it("polls every four seconds until the job finishes", async () => {
    vi.useFakeTimers();
    const answers = [
      jobBody("segmenting", { progressText: "분석 중 (1/5)" }),
      jobBody("segmenting", { progressText: "분석 중 (3/5)" }),
      jobBody("done", { progressText: "완료" }),
    ];
    const fetchMock = vi.fn(async (url: string) =>
      reply(url.includes("/timeline/") ? timelineBody() : answers.shift()),
    );
    vi.stubGlobal("fetch", fetchMock);
    const jobCalls = () => fetchMock.mock.calls.filter(([url]) => url.endsWith("/jobs/7")).length;
    const advance = (ms: number) => act(() => vi.advanceTimersByTimeAsync(ms));

    render(<JobView jobId={7} />);
    await advance(0);
    expect(jobCalls()).toBe(1);
    expect(screen.getByText("분석 중 (1/5)")).toBeInTheDocument();

    await advance(3999);
    expect(jobCalls()).toBe(1);
    await advance(1);
    expect(jobCalls()).toBe(2);
    expect(screen.getByText("분석 중 (3/5)")).toBeInTheDocument();

    await advance(4000);
    expect(jobCalls()).toBe(3);
    await advance(60_000);
    expect(jobCalls()).toBe(3);
  });

  it("stops polling and ignores a late answer after unmounting", async () => {
    vi.useFakeTimers();
    let answerLate: (value: unknown) => void = () => {};
    const answers = [Promise.resolve(reply(jobBody("segmenting"))), new Promise((resolve) => (answerLate = resolve))];
    const fetchMock = vi.fn(async (url: string) => (url.includes("/timeline/") ? reply(timelineBody()) : answers.shift()));
    vi.stubGlobal("fetch", fetchMock);
    const jobCalls = () => fetchMock.mock.calls.filter(([url]) => url.endsWith("/jobs/7")).length;
    const advance = (ms: number) => act(() => vi.advanceTimersByTimeAsync(ms));

    const { unmount } = render(<JobView jobId={7} />);
    await advance(0);
    await advance(4000); // the second request is now in flight
    expect(jobCalls()).toBe(2);
    unmount();
    answerLate(reply(jobBody("segmenting")));
    await advance(30_000);

    expect(jobCalls()).toBe(2);
    expect(vi.getTimerCount()).toBe(0);
  });

  it("stops polling and shows results when done", async () => {
    vi.useFakeTimers();
    const answers = [jobBody("segmenting"), jobBody("done", { progressText: "완료" })];
    const fetchMock = vi.fn(async (url: string) =>
      reply(url.includes("/timeline/") ? timelineBody() : answers.shift()),
    );
    vi.stubGlobal("fetch", fetchMock);
    const callsTo = (path: string) => fetchMock.mock.calls.filter(([url]) => url.endsWith(path)).length;
    const advance = (ms: number) => act(() => vi.advanceTimersByTimeAsync(ms));

    render(<JobView jobId={7} />);
    await advance(0);
    expect(screen.getByRole("region", { name: "진행 상황" })).toBeInTheDocument();
    expect(screen.queryByRole("region", { name: "분석 결과" })).not.toBeInTheDocument();
    expect(callsTo("/timeline/7")).toBe(1);

    await advance(4000);
    expect(screen.getByRole("region", { name: "분석 결과" })).toBeInTheDocument();
    expect(screen.queryByRole("region", { name: "진행 상황" })).not.toBeInTheDocument();
    expect(callsTo("/timeline/7")).toBe(2);

    await advance(60_000);
    expect(callsTo("/jobs/7")).toBe(2);
    expect(callsTo("/timeline/7")).toBe(2);
  });

  it("does not reload the timeline for a job that was already finished", async () => {
    const fetchMock = stubApi(jobBody("done", { progressText: "완료" }));
    render(<JobView jobId={7} />);

    expect(await screen.findByRole("region", { name: "분석 결과" })).toBeInTheDocument();
    expect(fetchMock.mock.calls.filter(([url]) => url.endsWith("/timeline/7"))).toHaveLength(1);
  });

  it("lists the timeline tracks in the result area", async () => {
    const tracks = [
      { id: 1, startTime: 872, endTime: 1094, title: "사건의 지평선", artist: "윤하", note: null, confidence: null, kind: "song", method: "manual" },
      { id: 2, startTime: 1690, endTime: null, title: "Hype Boy", artist: "NewJeans", note: null, confidence: null, kind: "song", method: "manual" },
    ];
    stubApi(jobBody("done", { progressText: "완료" }), timelineBody({ tracks }));
    render(<JobView jobId={7} />);

    const area = await screen.findByRole("region", { name: "분석 결과" });
    const rows = within(area).getAllByRole("listitem");
    expect(rows).toHaveLength(2);
    expect(within(rows[0]).getByText("00:14:32")).toBeInTheDocument();
    expect(within(rows[0]).getByText("윤하")).toBeInTheDocument();
    expect(within(rows[1]).getByText("00:28:10")).toBeInTheDocument();
    expect(within(rows[1]).getByText("NewJeans")).toBeInTheDocument();
  });

  it("shows the comment preview of the tracks", async () => {
    const manual = { note: null, confidence: null, kind: "song", method: "manual" };
    const tracks = [
      { id: 2, startTime: 1690, endTime: null, title: "Hype Boy", artist: "NewJeans", ...manual },
      { id: 1, startTime: 872, endTime: null, title: "사건의 지평선", artist: "윤하", ...manual },
    ];
    stubApi(jobBody("done"), timelineBody({ tracks }));
    render(<JobView jobId={7} />);

    expect(await screen.findByLabelText("댓글 미리보기")).toHaveTextContent("00:14:32 윤하 - 사건의 지평선 00:28:10 NewJeans - Hype Boy");
  });

  it("copies the tracklist from the header", async () => {
    const writeText = vi.fn().mockResolvedValue(undefined);
    vi.stubGlobal("navigator", { clipboard: { writeText } });
    const tracks = [{ id: 1, startTime: 872, endTime: null, title: "사건의 지평선", artist: "윤하", note: null, confidence: null, kind: "song", method: "manual" }];
    stubApi(jobBody("done"), timelineBody({ tracks }));
    render(<JobView jobId={7} />);

    fireEvent.click(await screen.findByRole("button", { name: "타임스탬프 복사" }));
    await waitFor(() => expect(writeText).toHaveBeenCalledWith("00:14:32 윤하 - 사건의 지평선"));
  });

  it("copies confident suggestions from the header", async () => {
    const writeText = vi.fn().mockResolvedValue(undefined);
    vi.stubGlobal("navigator", { clipboard: { writeText } });
    const tracks = [
      { id: 1, startTime: 872, endTime: null, title: "사건의 지평선", artist: "윤하", note: null, confidence: null, kind: "song", method: "manual" },
      { id: 2, startTime: 1690, endTime: null, title: null, artist: null, note: null, confidence: null, kind: "song", method: "segment",
        suggestions: [{ id: "a", title: "별빛", artist: "가수 A", score: 0.91, lowConfidence: false }] },
    ];
    stubApi(jobBody("done"), timelineBody({ tracks }));
    render(<JobView jobId={7} />);

    fireEvent.click(await screen.findByRole("button", { name: "타임스탬프 복사" }));
    await waitFor(() => expect(writeText).toHaveBeenCalledWith("00:14:32 윤하 - 사건의 지평선\n00:28:10 가수 A - 별빛"));
  });

  it("inserts an added track in time order", async () => {
    const manual = { note: null, confidence: null, kind: "song", method: "manual" };
    const tracks = [
      { id: 1, startTime: 872, endTime: null, title: "사건의 지평선", artist: "윤하", ...manual },
      { id: 2, startTime: 3000, endTime: null, title: "Sparks", artist: "Coldplay", ...manual },
    ];
    const created = { id: 3, startTime: 1690, endTime: null, title: "Hype Boy", artist: null, ...manual };
    const fetchMock = vi.fn(async (url: string, init?: RequestInit) => {
      if (init?.method === "POST") return reply(created, 201);
      return reply(url.includes("/timeline/") ? timelineBody({ tracks }) : jobBody("done", { progressText: "완료" }));
    });
    vi.stubGlobal("fetch", fetchMock);
    render(<JobView jobId={7} />);

    const area = await screen.findByRole("region", { name: "분석 결과" });
    fireEvent.change(within(area).getByLabelText("시작 시각"), { target: { value: "28:10" } });
    fireEvent.change(within(area).getByLabelText("곡명"), { target: { value: "Hype Boy" } });
    fireEvent.click(within(area).getByRole("button", { name: "추가" }));

    await within(area).findByText("Hype Boy");
    expect(fetchMock).toHaveBeenCalledWith("http://localhost:8000/jobs/7/tracks", expect.objectContaining({ method: "POST" }));
    const edits = within(area).getAllByRole("button", { name: /수정$/ });
    expect(edits.map((button) => button.getAttribute("aria-label"))).toEqual([
      "사건의 지평선 수정",
      "Hype Boy 수정",
      "Sparks 수정",
    ]);
  });

  it("passes the track totals to the header", async () => {
    const manual = { confidence: null, kind: "song", method: "manual", artist: null, note: null };
    const tracks = [
      { id: 1, startTime: 100, endTime: 3700, title: "A", ...manual },
      { id: 2, startTime: 4000, endTime: 6880, title: "B", ...manual },
      { id: 3, startTime: 7000, endTime: null, title: "C", ...manual },
    ];
    stubApi(jobBody("done", { progressText: "완료" }), timelineBody({ tracks }));
    render(<JobView jobId={7} />);

    const header = await screen.findByRole("region", { name: "작업 요약" });
    expect(within(header).getByText("총 3곡")).toBeInTheDocument();
    expect(within(header).getByText("총 가창시간 1시간 48분")).toBeInTheDocument();
  });

  it("passes the untitled count to the header", async () => {
    const candidate = { endTime: null, title: null, artist: null, note: null, confidence: 0.9, kind: "song", method: "segment" };
    const tracks = [
      { id: 1, startTime: 100, endTime: null, title: "A", artist: null, note: null, confidence: null, kind: "song", method: "manual" },
      { id: 2, startTime: 400, ...candidate },
      { id: 3, startTime: 900, ...candidate },
    ];
    const named = { id: 2, startTime: 400, ...candidate, title: "Hype Boy" };
    const fetchMock = vi.fn(async (url: string, init?: RequestInit) => {
      if (init?.method === "PATCH") return reply(named);
      return reply(url.includes("/timeline/") ? timelineBody({ tracks }) : jobBody("done", { progressText: "완료" }));
    });
    vi.stubGlobal("fetch", fetchMock);
    render(<JobView jobId={7} />);

    const header = await screen.findByRole("region", { name: "작업 요약" });
    expect(within(header).getByText("총 3곡")).toBeInTheDocument();
    expect(within(header).getByText("곡명 미확인 2개")).toBeInTheDocument();

    // Naming a candidate in the list updates the header, which shares the list's state.
    const area = screen.getByRole("region", { name: "분석 결과" });
    fireEvent.click(within(area).getAllByRole("button", { name: "제목 없음 수정" })[0]);
    const form = within(within(area).getByRole("form", { name: "제목 없음 편집" }));
    fireEvent.change(form.getByLabelText("곡명"), { target: { value: "Hype Boy" } });
    fireEvent.click(form.getByRole("button", { name: "저장" }));
    expect(await within(header).findByText("곡명 미확인 1개")).toBeInTheDocument();
  });

  it("shows a load failure when the timeline tracks are malformed", async () => {
    vi.useFakeTimers();
    const failure = "작업 상태를 불러오지 못했어요";

    stubApi(jobBody("done"), timelineBody({ tracks: [{ id: 1 }] }));
    const misshapen = render(<JobView jobId={7} />);
    await act(() => vi.advanceTimersByTimeAsync(8000));
    expect(screen.getByText(failure)).toBeInTheDocument();
    misshapen.unmount();

    stubApi(jobBody("done"), timelineBody({ tracks: undefined })); // the field is required
    const noTracks = render(<JobView jobId={7} />);
    await act(() => vi.advanceTimersByTimeAsync(8000));
    expect(screen.getByText(failure)).toBeInTheDocument();
    expect(screen.queryByRole("region", { name: "분석 결과" })).not.toBeInTheDocument();
    noTracks.unmount();

    stubApi(jobBody("done"), timelineBody({ thumbnailUrl: 1 }));
    const badThumbnail = render(<JobView jobId={7} />);
    await act(() => vi.advanceTimersByTimeAsync(8000));
    expect(screen.getByText(failure)).toBeInTheDocument();
    badThumbnail.unmount();

    stubApi(jobBody("done"), timelineBody({ channelName: 1 }));
    render(<JobView jobId={7} />);
    await act(() => vi.advanceTimersByTimeAsync(8000));
    expect(screen.getByText(failure)).toBeInTheDocument();
  });

  it("notes partial results", async () => {
    const note = "일부 구간을 처리하지 못했어요. 나머지 결과는 그대로 쓸 수 있어요";
    stubApi(jobBody("partial", { progressText: "부분 완료 (3/5)" }));
    const partial = render(<JobView jobId={7} />);
    expect(await screen.findByText(note)).toBeInTheDocument();
    expect(screen.getByRole("region", { name: "분석 결과" })).toBeInTheDocument();
    partial.unmount();

    stubApi(jobBody("done", { progressText: "완료" }));
    render(<JobView jobId={7} />);
    expect(await screen.findByRole("region", { name: "분석 결과" })).toBeInTheDocument();
    expect(screen.queryByText(note)).not.toBeInTheDocument();
  });

  it("shows failed jobs", async () => {
    vi.useFakeTimers();
    const answers = [jobBody("segmenting"), jobBody("failed", { progressText: "실패", steps: steps(0) })];
    const fetchMock = vi.fn(async (url: string) =>
      reply(url.includes("/timeline/") ? timelineBody() : answers.shift()),
    );
    vi.stubGlobal("fetch", fetchMock);
    const callsTo = (path: string) => fetchMock.mock.calls.filter(([url]) => url.endsWith(path)).length;
    const advance = (ms: number) => act(() => vi.advanceTimersByTimeAsync(ms));

    render(<JobView jobId={7} />);
    await advance(0);
    expect(screen.queryByText(/분석에 실패했어요/)).not.toBeInTheDocument();

    await advance(4000);
    expect(screen.getByText("분석에 실패했어요. 다른 링크나 파일로 다시 시도해 주세요")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "홈으로" })).toHaveAttribute("href", "/");
    expect(screen.queryByRole("region", { name: "진행 상황" })).not.toBeInTheDocument();
    expect(screen.queryByRole("region", { name: "분석 결과" })).not.toBeInTheDocument();

    await advance(60_000);
    expect(callsTo("/jobs/7")).toBe(2);
    expect(callsTo("/timeline/7")).toBe(1);
  });

  it("styles the problem and failure links with the shared link classes", async () => {
    vi.stubGlobal("fetch", vi.fn(async () => reply({ detail: "x" }, 404)));
    const missing = render(<JobView jobId={7} />);
    const homeLink = await screen.findByRole("link", { name: "홈으로" });
    expect(homeLink).toHaveClass(...LINK.split(" "));
    expect(homeLink.parentElement).toHaveClass(...CARD.split(" "), "p-4");
    missing.unmount();

    stubApi(jobBody("failed", { progressText: "실패", steps: steps(0) }));
    render(<JobView jobId={7} />);
    const failedLink = await screen.findByRole("link", { name: "홈으로" });
    expect(failedLink).toHaveClass(...LINK.split(" "));
    expect(failedLink.parentElement).toHaveClass(...CARD.split(" "), "p-4");
  });

  it("shows a load failure when the response is unusable", async () => {
    vi.useFakeTimers();
    const failure = "작업 상태를 불러오지 못했어요";

    stubApi(null, null); // both bodies are the wrong shape
    const misshapen = render(<JobView jobId={7} />);
    await act(() => vi.advanceTimersByTimeAsync(8000));
    expect(screen.getByText(failure)).toBeInTheDocument();
    expect(screen.queryByText("불러오는 중")).not.toBeInTheDocument();
    misshapen.unmount();

    stubApi(jobBody("weird-status"));
    const unknownStatus = render(<JobView jobId={7} />);
    await act(() => vi.advanceTimersByTimeAsync(8000));
    expect(screen.getByText(failure)).toBeInTheDocument();
    unknownStatus.unmount();

    vi.stubGlobal("fetch", vi.fn(async () => reply({ detail: "boom" }, 500)));
    const serverError = render(<JobView jobId={7} />);
    await act(() => vi.advanceTimersByTimeAsync(8000));
    expect(screen.getByText(failure)).toBeInTheDocument();
    serverError.unmount();

    vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new TypeError("Failed to fetch")));
    const offline = render(<JobView jobId={7} />);
    await act(() => vi.advanceTimersByTimeAsync(8000));
    expect(screen.getByText(failure)).toBeInTheDocument();
    offline.unmount();

    stubApi(jobBody("segmenting"), { detail: "boom" }); // the job is fine, the timeline is not
    render(<JobView jobId={7} />);
    await act(() => vi.advanceTimersByTimeAsync(8000));
    expect(screen.getByText(failure)).toBeInTheDocument();
    expect(screen.queryByRole("region", { name: "진행 상황" })).not.toBeInTheDocument();
  });

  it("shows a load failure when the progress field is malformed", async () => {
    vi.useFakeTimers();
    const failure = "작업 상태를 불러오지 못했어요";

    stubApi(jobBody("segmenting", { progress: { done: "2", total: 5 } }));
    const misshapen = render(<JobView jobId={7} />);
    await act(() => vi.advanceTimersByTimeAsync(8000));
    expect(screen.getByText(failure)).toBeInTheDocument();
    expect(screen.queryByRole("progressbar")).not.toBeInTheDocument();
    misshapen.unmount();

    stubApi(jobBody("segmenting", { progress: undefined })); // the field is required, even when it is null
    render(<JobView jobId={7} />);
    await act(() => vi.advanceTimersByTimeAsync(8000));
    expect(screen.getByText(failure)).toBeInTheDocument();
  });

  it("shows the load error for malformed segments", async () => {
    const failure = "작업 상태를 불러오지 못했어요";
    const good = { startTime: 872, endTime: 1094.5, label: "singing", confidence: 0.91 };

    stubApi(jobBody("done"), timelineBody({ segments: [good, { startTime: 1094.5, endTime: 1680, label: "talk", confidence: null }] }));
    const ok = render(<JobView jobId={7} />);
    expect(await screen.findByRole("region", { name: "분석 결과" })).toBeInTheDocument();
    expect(screen.getByRole("region", { name: "감지 구간" })).toBeInTheDocument();
    expect(screen.queryByText(failure)).not.toBeInTheDocument();
    ok.unmount();

    vi.useFakeTimers();
    // The chunk list this field held before 015 no longer passes.
    stubApi(jobBody("done"), timelineBody({ segments: [{ startTime: 0, endTime: 615, status: "done" }] }));
    const chunks = render(<JobView jobId={7} />);
    await act(() => vi.advanceTimersByTimeAsync(8000));
    expect(screen.getByText(failure)).toBeInTheDocument();
    chunks.unmount();

    stubApi(jobBody("done"), timelineBody({ segments: [{ ...good, label: "music" }] }));
    render(<JobView jobId={7} />);
    await act(() => vi.advanceTimersByTimeAsync(8000));
    expect(screen.getByText(failure)).toBeInTheDocument();
    expect(screen.queryByRole("region", { name: "분석 결과" })).not.toBeInTheDocument();
  });

  it("retries a failed refresh and keeps polling", async () => {
    vi.useFakeTimers();
    const fetchMock = stubApi(jobBody("segmenting"));
    const answers = [reply(jobBody("segmenting")), reply(null, 500), reply(jobBody("segmenting"))];
    fetchMock.mockImplementation(async (url: string) =>
      url.includes("/timeline/") ? reply(timelineBody()) : (answers.shift() ?? reply(jobBody("segmenting"))),
    );
    const advance = (ms: number) => act(() => vi.advanceTimersByTimeAsync(ms));
    render(<JobView jobId={7} />);
    await advance(0);
    for (let refresh = 0; refresh < 2; refresh++) {
      await advance(4000);
      expect(screen.queryByText("작업 상태를 불러오지 못했어요")).not.toBeInTheDocument();
      expect(screen.getByRole("region", { name: "진행 상황" })).toBeInTheDocument();
    }
    expect(fetchMock.mock.calls.filter(([url]) => url.endsWith("/jobs/7"))).toHaveLength(3);
    await advance(4000);
    expect(fetchMock.mock.calls.filter(([url]) => url.endsWith("/jobs/7"))).toHaveLength(4);
  });

  it("gives up after three failed refreshes in a row", async () => {
    vi.useFakeTimers();
    const fetchMock = stubApi(jobBody("segmenting"));
    const answers = [reply(jobBody("segmenting")), reply(null, 500), reply(null)];
    fetchMock.mockImplementation(async (url: string) => {
      if (url.includes("/timeline/")) return reply(timelineBody());
      const answer = answers.shift();
      if (answer) return answer;
      throw new TypeError("Failed to fetch");
    });
    const advance = (ms: number) => act(() => vi.advanceTimersByTimeAsync(ms));
    render(<JobView jobId={7} />);
    await advance(0);
    for (let failure = 0; failure < 2; failure++) {
      await advance(4000);
      expect(screen.queryByText("작업 상태를 불러오지 못했어요")).not.toBeInTheDocument();
    }
    await advance(4000);
    expect(screen.getByText("작업 상태를 불러오지 못했어요")).toBeInTheDocument();
    await advance(60_000);
    expect(fetchMock.mock.calls.filter(([url]) => url.endsWith("/jobs/7"))).toHaveLength(4);
  });

  it("retries a failed timeline load", async () => {
    vi.useFakeTimers();
    const fetchMock = stubApi(jobBody("done"));
    let timelineCalls = 0;
    fetchMock.mockImplementation(async (url: string) => {
      if (!url.includes("/timeline/")) return reply(jobBody("done"));
      timelineCalls++;
      return timelineCalls === 1 ? reply(null, 500) : reply(timelineBody());
    });
    render(<JobView jobId={7} />);
    await act(() => vi.advanceTimersByTimeAsync(0));
    expect(screen.queryByText("작업 상태를 불러오지 못했어요")).not.toBeInTheDocument();
    await act(() => vi.advanceTimersByTimeAsync(4000));
    expect(screen.getByRole("region", { name: "분석 결과" })).toBeInTheDocument();
    expect(screen.queryByText("작업 상태를 불러오지 못했어요")).not.toBeInTheDocument();
    expect(timelineCalls).toBe(2);
  });

  it("gives up after the timeline fails three times", async () => {
    vi.useFakeTimers();
    const fetchMock = stubApi(jobBody("done"));
    fetchMock.mockImplementation(async (url: string) =>
      url.includes("/timeline/") ? reply(null, 500) : reply(jobBody("done")),
    );
    const advance = (ms: number) => act(() => vi.advanceTimersByTimeAsync(ms));
    render(<JobView jobId={7} />);
    await advance(0);
    expect(screen.queryByText("작업 상태를 불러오지 못했어요")).not.toBeInTheDocument();
    await advance(4000);
    expect(screen.queryByText("작업 상태를 불러오지 못했어요")).not.toBeInTheDocument();
    await advance(4000);
    expect(screen.getByText("작업 상태를 불러오지 못했어요")).toBeInTheDocument();
    await advance(60_000);
    expect(fetchMock.mock.calls.filter(([url]) => url.endsWith("/timeline/7"))).toHaveLength(3);
  });

  it("handles missing jobs and signed-out users", async () => {
    const cases = [
      [404, "작업을 찾을 수 없어요", "홈으로", "/"],
      [401, "로그인이 필요해요", "로그인하기", "/login"],
    ] as const;
    for (const [status, message, linkName, href] of cases) {
      // The job answers with the status; or the job is fine and the timeline answers with it.
      for (const [jobStatus, timelineStatus] of [[status, 200], [200, status]]) {
        vi.stubGlobal(
          "fetch",
          vi.fn(async (url: string) =>
            url.includes("/timeline/")
              ? reply(timelineStatus === 200 ? timelineBody() : { detail: "x" }, timelineStatus)
              : reply(jobStatus === 200 ? jobBody("segmenting") : { detail: "x" }, jobStatus),
          ),
        );
        const { unmount } = render(<JobView jobId={7} />);
        expect(await screen.findByText(message)).toBeInTheDocument();
        expect(screen.getByRole("link", { name: linkName })).toHaveAttribute("href", href);
        expect(screen.queryByText("작업 상태를 불러오지 못했어요")).not.toBeInTheDocument();
        expect(screen.queryByRole("region", { name: "진행 상황" })).not.toBeInTheDocument();
        unmount();
      }
    }
  });

  it("stops polling when a refresh says the job is gone", async () => {
    vi.useFakeTimers();
    const answers = [reply(jobBody("segmenting")), reply({ detail: "x" }, 404)];
    const fetchMock = vi.fn(async (url: string) => (url.includes("/timeline/") ? reply(timelineBody()) : answers.shift()));
    vi.stubGlobal("fetch", fetchMock);
    const advance = (ms: number) => act(() => vi.advanceTimersByTimeAsync(ms));

    render(<JobView jobId={7} />);
    await advance(0);
    await advance(4000);
    expect(screen.getByText("작업을 찾을 수 없어요")).toBeInTheDocument();
    await advance(60_000);
    expect(fetchMock.mock.calls.filter(([url]) => url.endsWith("/jobs/7"))).toHaveLength(2);
  });
});

describe("chapter song count", () => {
  afterEach(() => vi.unstubAllGlobals());

  it("excludes chapters from the song count", async () => {
    const manual = { artist: null, note: null, confidence: null, method: "manual" };
    const tracks = [
      { ...manual, id: 1, kind: "chapter", startTime: 0, endTime: 90, title: "오프닝" },
      { ...manual, id: 2, kind: "song", startTime: 100, endTime: 160, title: "노래" },
    ];
    stubApi(jobBody("done"), timelineBody({ tracks }));
    render(<JobView jobId={7} />);
    const header = await screen.findByRole("region", { name: "작업 요약" });
    expect(within(header).getByText("총 1곡")).toBeInTheDocument();
    expect(within(header).getByText("총 가창시간 1분")).toBeInTheDocument();
  });
});
