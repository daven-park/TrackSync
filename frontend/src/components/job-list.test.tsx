import { act, fireEvent, render, screen, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { ComponentProps } from "react";

const push = vi.hoisted(() => vi.fn());
vi.mock("next/navigation", () => ({ useRouter: () => ({ push }) }));
vi.mock("next/link", () => ({
  default: ({ href, children, ...rest }: ComponentProps<"a">) => <a href={href} {...rest}>{children}</a>,
}));

import { JobList } from "./job-list";
import { BUTTON_OUTLINE_SM, CARD, LINK } from "./ui";

type Job = {
  jobId: number;
  title: string | null;
  platform: "youtube" | "upload" | null;
  thumbnailUrl: string | null;
  status: string;
  progress: { done: number; total: number } | null;
  trackCount: number;
  durationSeconds: number | null;
  createdAt: string;
  updatedAt: string;
};

// Built from local time parts so the rendered "YYYY.MM.DD HH:mm" does not depend on the machine's time zone.
const CREATED = new Date(2026, 9, 10, 12, 5).toISOString();

function job(overrides: Partial<Job>): Job {
  return {
    jobId: 1,
    title: "240518 노래방송 다시보기",
    platform: "youtube",
    thumbnailUrl: null,
    status: "done",
    progress: { done: 5, total: 5 },
    trackCount: 18,
    durationSeconds: 15158,
    createdAt: CREATED,
    updatedAt: CREATED,
    ...overrides,
  };
}

function respondWith(body: unknown, status = 200) {
  const fetchMock = vi.fn().mockResolvedValue({ ok: status === 200, status, json: async () => body });
  vi.stubGlobal("fetch", fetchMock);
  return fetchMock;
}

describe("JobList", () => {
  afterEach(() => {
    vi.useRealTimers();
    vi.unstubAllGlobals();
    push.mockClear();
  });

  it("pages through all jobs", async () => {
    vi.useFakeTimers();
    const fetchMock = vi.fn((url: string) => {
      const offset = Number(new URL(url).searchParams.get("offset"));
      return Promise.resolve({ ok: true, status: 200, json: async () => ({
        total: 45,
        jobs: Array.from({ length: 20 }, (_, index) => job({
          jobId: 45 - offset - index,
          status: offset === 20 ? "segmenting" : "done",
        })),
      }) });
    });
    vi.stubGlobal("fetch", fetchMock);
    render(<JobList variant="all" />);
    expect(screen.getByRole("region", { name: "전체 작업" })).toBeVisible();
    await act(() => vi.advanceTimersByTimeAsync(0));
    expect(fetchMock).toHaveBeenLastCalledWith("http://localhost:8000/jobs?limit=20&offset=0", { credentials: "include" });
    expect(screen.getByText("1 / 3 페이지")).toBeVisible();
    expect(screen.getByRole("button", { name: "이전" })).toBeDisabled();
    expect(screen.queryByRole("heading", { name: "최근 작업" })).not.toBeInTheDocument();
    expect(screen.queryByRole("link", { name: "전체 기록" })).not.toBeInTheDocument();
    expect(screen.getAllByRole("link", { name: /#\d+/ })).toHaveLength(20);
    for (const name of ["이전", "다음"]) {
      const button = screen.getByRole("button", { name });
      expect(button).toHaveClass(...BUTTON_OUTLINE_SM.split(" "));
      expect(button.querySelector('svg[aria-hidden="true"]')).toHaveClass("size-4", "shrink-0");
    }
    expect(screen.getByRole("navigation", { name: "페이지" })).toBeVisible();
    fireEvent.click(screen.getByRole("button", { name: "다음" }));
    expect(screen.getByText("작업 목록을 불러오는 중")).toBeVisible();
    await act(() => vi.advanceTimersByTimeAsync(0));
    expect(fetchMock).toHaveBeenLastCalledWith("http://localhost:8000/jobs?limit=20&offset=20", { credentials: "include" });
    expect(screen.getByText("2 / 3 페이지")).toBeVisible();
    expect(screen.getByRole("button", { name: "이전" })).toBeEnabled();
    await act(() => vi.advanceTimersByTimeAsync(5000));
    expect(fetchMock).toHaveBeenCalledTimes(3);
    expect(fetchMock).toHaveBeenLastCalledWith("http://localhost:8000/jobs?limit=20&offset=20", { credentials: "include" });
    fireEvent.click(screen.getByRole("button", { name: "이전" }));
    await act(() => vi.advanceTimersByTimeAsync(0));
    expect(screen.getByText("1 / 3 페이지")).toBeVisible();
    expect(vi.getTimerCount()).toBe(0);
  });

  it("disables next on the last page", async () => {
    respondWith({ total: 45, jobs: [job({})] });
    const { unmount } = render(<JobList variant="all" />);
    await screen.findByText("1 / 3 페이지");
    fireEvent.click(screen.getByRole("button", { name: "다음" }));
    await screen.findByText("2 / 3 페이지");
    fireEvent.click(screen.getByRole("button", { name: "다음" }));
    await screen.findByText("3 / 3 페이지");
    expect(screen.getByRole("button", { name: "다음" })).toBeDisabled();
    unmount();

    respondWith({ total: 1, jobs: [job({})] });
    const single = render(<JobList variant="all" />);
    await screen.findByText("1 / 1 페이지");
    expect(screen.getByRole("button", { name: "다음" })).toBeDisabled();
    expect(screen.getByRole("button", { name: "이전" })).toBeDisabled();
    single.unmount();
    for (const [body, status, message] of [
      [{ total: 0, jobs: [] }, 200, "아직 분석한 영상이 없어요"],
      [{}, 401, "로그인하면 최근 작업이 여기에 보여요"],
      [{}, 500, "작업 목록을 불러오지 못했어요"],
    ] as const) {
      respondWith(body, status);
      const empty = render(<JobList variant="all" />);
      expect(await screen.findByText(message, { exact: false })).toBeVisible();
      expect(screen.queryByRole("navigation", { name: "페이지" })).not.toBeInTheDocument();
      empty.unmount();
    }
  });

  it("asks for five jobs and links to the full history", async () => {
    const fetchMock = respondWith({
      total: 8,
      jobs: Array.from({ length: 5 }, (_, index) => job({ jobId: 8 - index })),
    });
    const { unmount } = render(<JobList />);

    expect(await screen.findByText("총 8건")).toBeVisible();
    expect(fetchMock).toHaveBeenCalledWith("http://localhost:8000/jobs?limit=5&offset=0", { credentials: "include" });
    expect(screen.getAllByRole("link", { name: /#\d+/ })).toHaveLength(5);
    const history = screen.getByRole("link", { name: "전체 기록" });
    expect(history).toHaveAttribute("href", "/jobs");
    expect(history).toHaveClass(...LINK.split(" "), "inline-flex", "items-center", "gap-1");
    const icon = history.querySelector('svg[aria-hidden="true"]');
    expect(icon).toHaveClass("size-4", "shrink-0");
    expect(history.lastElementChild).toBe(icon);
    unmount();

    render(<JobList variant="recent" />);
    expect(await screen.findByRole("link", { name: "전체 기록" })).toBeVisible();
  });

  it("marks the refresh note and the copy note with icons", async () => {
    respondWith({ total: 1, jobs: [job({ status: "segmenting" })] });
    render(<JobList />);

    const refresh = await screen.findByText("5초마다 자동 갱신");
    expect(refresh).toHaveClass("inline-flex", "items-center", "gap-1.5");
    const refreshIcon = refresh.querySelector('svg[aria-hidden="true"]');
    expect(refreshIcon).toHaveClass("size-3.5", "shrink-0", "text-secondary");
    expect(refresh.firstElementChild).toBe(refreshIcon);
    const note = screen.getByText("00:14:32 아티스트 - 곡명").closest("p");
    const info = note?.querySelector('svg[aria-hidden="true"]');
    expect(info).toHaveClass("mt-0.5", "size-4", "shrink-0");
    expect(note?.firstElementChild).toBe(info);
    expect(note).toHaveClass("flex", "items-start", "gap-2");
    expect(note).toHaveTextContent("결과는 00:14:32 아티스트 - 곡명 형식으로 복사할 수 있어요");
  });

  it("shows the job number and how long finished jobs took", async () => {
    respondWith({
      total: 4,
      jobs: ["done", "partial", "segmenting", "failed"].map((status, index) => job({
        jobId: 12 - index,
        status,
        createdAt: "2026-12-01T00:00:00Z",
        updatedAt: "2026-12-01T00:01:18Z",
        durationSeconds: 2700,
      })),
    });
    render(<JobList />);

    const rows = await screen.findAllByRole("link", { name: /#\d+/ });
    for (const [index, row] of rows.entries()) {
      const number = within(row).getByText(`#${12 - index}`);
      expect(number).toHaveClass("font-mono");
      expect(number.parentElement?.tagName).toBe("P");
      expect(number.parentElement).toHaveTextContent(/2026\.12\.01 \d{2}:00 · #\d+/);
      const duration = within(row).getByText("45분");
      expect(duration.parentElement).toHaveClass("flex", "flex-col", "gap-0.5");
      if (index < 2) {
        const elapsed = within(row).getByText("걸린 시간 1분 18초");
        expect(elapsed).toBeVisible();
        expect(elapsed).toHaveClass("text-xs", "text-on-surface-variant");
        expect(duration.nextElementSibling).toBe(elapsed);
      } else {
        expect(within(row).queryByText(/걸린 시간/)).not.toBeInTheDocument();
      }
    }
  });

  it("rejects jobs without a string update timestamp", async () => {
    for (const updatedAt of [undefined, null, 123]) {
      respondWith({ total: 1, jobs: [{ ...job({}), updatedAt }] });
      const { unmount } = render(<JobList />);
      expect(await screen.findByText("작업 목록을 불러오지 못했어요")).toBeVisible();
      unmount();
    }
  });

  it("renders a row per job with status and progress", async () => {
    const fetchMock = respondWith({
      total: 2,
      jobs: [
        job({
          jobId: 2,
          title: "song.wav",
          platform: "upload",
          status: "segmenting",
          progress: { done: 2, total: 5 },
          durationSeconds: 2700,
        }),
        job({ jobId: 1 }),
      ],
    });
    render(<JobList />);

    expect(screen.getByText("작업 목록을 불러오는 중")).toBeInTheDocument();
    expect(await screen.findByText("총 2건")).toBeInTheDocument();
    expect(screen.getByRole("heading", { level: 2, name: "최근 작업" })).toBeInTheDocument();
    expect(fetchMock).toHaveBeenCalledWith("http://localhost:8000/jobs?limit=5&offset=0", { credentials: "include" });

    const rows = screen.getAllByRole("link", { name: /#\d+/ });
    expect(rows).toHaveLength(2);
    const [inProgress, finished] = rows.map((row) => within(row));
    expect(inProgress.getByText("song.wav")).toBeInTheDocument();
    expect(inProgress.getByText("파일")).toBeInTheDocument();
    expect(inProgress.getByText("분석 중 2/5")).toBeInTheDocument();
    expect(inProgress.getByRole("progressbar")).toHaveAttribute("aria-valuenow", "2");
    expect(inProgress.getByRole("progressbar")).toHaveAttribute("aria-valuemax", "5");
    expect(inProgress.getByText("45분")).toBeInTheDocument();
    expect(inProgress.getByText("2026.10.10 12:05 ·")).toBeInTheDocument();
    expect(finished.getByText("240518 노래방송 다시보기")).toBeInTheDocument();
    expect(finished.getByText("YouTube")).toBeInTheDocument();
    expect(finished.getByText("완료 · 18곡")).toBeInTheDocument();
    expect(finished.queryByRole("progressbar")).not.toBeInTheDocument();
    expect(finished.getByText("4시간 12분")).toBeInTheDocument();
  });

  it("lays the list out by its own container width", async () => {
    const title = "작업 목록 배치 확인";
    respondWith({ total: 1, jobs: [job({ title })] });
    render(<JobList />);

    const row = await screen.findByRole("link", { name: new RegExp(title) });
    const card = row.parentElement?.parentElement;
    const header = screen.getByText("영상 정보").parentElement;
    const thumbnail = row.firstElementChild;
    const content = within(row).getByText(title).parentElement?.parentElement;
    const metadata = content?.lastElementChild;
    const cue = within(row).getByText("결과 보기 →");
    const grid = "@5xl:grid-cols-[7rem_minmax(0,1fr)_6rem_11rem_8rem_6rem]";

    expect(card).toHaveClass("@container");
    expect(header).toHaveClass("hidden", "@5xl:grid", grid);
    expect(row).toHaveClass("flex", "flex-col", "@sm:flex-row", "@sm:items-start", "@5xl:grid", grid);
    expect(thumbnail).toHaveClass("relative", "w-full", "shrink-0", "@sm:w-28");
    expect(content).toHaveClass("flex", "min-w-0", "flex-1", "flex-col", "gap-2", "@5xl:contents");
    expect(metadata).toHaveClass("flex", "flex-wrap", "items-center", "gap-x-4", "gap-y-1", "@5xl:contents");
    expect(cue).toHaveClass("hidden", "@5xl:inline");
    for (const element of [header, row, thumbnail, content, metadata, cue]) {
      expect(element?.className).not.toMatch(/(?:^|\s)md:/);
    }
  });

  it("clamps a long title to two lines and keeps the full title reachable", async () => {
    const title = "가".repeat(120);
    respondWith({ total: 1, jobs: [job({ title })] });
    render(<JobList />);

    const titleElement = await screen.findByText(title);
    expect(titleElement).toHaveClass("line-clamp-2", "[overflow-wrap:anywhere]");
    expect(titleElement).toHaveAttribute("title", title);
    expect(screen.getByRole("link", { name: new RegExp(title) })).toContainElement(titleElement);
  });

  it("draws the jobs as a table with column heads and a result cue", async () => {
    respondWith({ total: 2, jobs: [job({ jobId: 2 }), job({ jobId: 1 })] });
    render(<JobList />);
    const total = await screen.findByText("총 2건");
    expect(total).toHaveClass("rounded-full", "border", "border-outline-variant", "px-2.5", "py-0.5", "text-sm");

    const grid = "@5xl:grid-cols-[7rem_minmax(0,1fr)_6rem_11rem_8rem_6rem]";
    const header = screen.getByText("영상 정보").closest('[aria-hidden="true"]');
    expect(header).not.toBeNull();
    expect(header).toHaveClass("hidden", "@5xl:grid", grid);
    for (const text of ["영상 정보", "플랫폼", "분석 상태", "길이 / 걸린 시간"]) {
      expect(screen.getByText(text).closest('[aria-hidden="true"]')).toBe(header);
    }
    const rows = screen.getAllByRole("link", { name: /#\d+/ });
    for (const row of rows) {
      expect(row).toHaveClass(grid);
      const cue = within(row).getByText("결과 보기 →");
      expect(cue).toHaveAttribute("aria-hidden", "true");
      expect(cue).toHaveClass("hidden", "@5xl:inline", "text-secondary");
    }
    const card = rows[0].parentElement?.parentElement;
    expect(card).toHaveClass(...CARD.split(" "), "overflow-hidden", "@container");
    const note = screen.getByText("00:14:32 아티스트 - 곡명").closest("p");
    expect(note?.parentElement).toBe(card);
    expect(note).toHaveClass("border-t", "border-outline-variant", "bg-surface-container-low");
  });

  it("draws the list as a card with a focus outline on rows, an accent progress bar and a status dot", async () => {
    respondWith({
      total: 2,
      jobs: [job({ jobId: 2, status: "segmenting", progress: { done: 2, total: 5 } }), job({ jobId: 1 })],
    });
    const { unmount } = render(<JobList />);
    await screen.findByText("총 2건");

    const [segmenting, done] = screen.getAllByRole("link", { name: /#\d+/ });
    expect(segmenting.parentElement).toHaveClass("divide-y", "divide-outline-variant");
    expect(segmenting.parentElement?.parentElement).toHaveClass(...CARD.split(" "));
    expect(done).toHaveClass("hover:bg-surface-container-low", "focus-visible:outline-secondary", "focus-visible:-outline-offset-2");
    const bar = within(segmenting).getByRole("progressbar");
    expect(bar).toHaveClass("bg-surface-container-high");
    expect(bar.firstElementChild).toHaveClass("bg-secondary");
    const dot = within(done).getByText("완료 · 18곡").firstElementChild;
    expect(dot).toHaveAttribute("aria-hidden", "true");
    expect(dot).toHaveClass("size-2", "rounded-full", "bg-current");
    unmount();

    respondWith({ total: 0, jobs: [] });
    const empty = render(<JobList />);
    expect(await screen.findByText("아직 분석한 영상이 없어요")).toHaveClass(
      "rounded-xl",
      "border-dashed",
      "bg-surface-container-low",
    );
    empty.unmount();

    respondWith({ detail: "Not authenticated" }, 401);
    render(<JobList />);
    expect(await screen.findByRole("link", { name: "로그인하기" })).toHaveClass(...LINK.split(" "));
  });

  it("overlays the video length on the thumbnail", async () => {
    const thumbnailUrl = "https://i.ytimg.com/vi/abc/hqdefault.jpg";
    respondWith({
      total: 4,
      jobs: [
        job({ jobId: 4, thumbnailUrl, durationSeconds: 3725 }),
        job({ jobId: 3, thumbnailUrl, durationSeconds: null }),
        job({ jobId: 2, thumbnailUrl: null, durationSeconds: 65 }),
        job({ jobId: 1, thumbnailUrl: "http://i.ytimg.com/vi/abc/hqdefault.jpg", durationSeconds: 0 }),
      ],
    });
    render(<JobList />);
    const [known, unknown, placeholder, nonHttps] = await screen.findAllByRole("link", { name: /#\d+/ });
    const image = known.querySelector("img");
    const badge = within(known).getByText("01:02:05");
    expect(image).toHaveAttribute("width", "112");
    expect(image).toHaveAttribute("height", "63");
    expect(badge.parentElement).toBe(image?.parentElement);
    expect(badge.parentElement).toHaveClass("relative", "shrink-0");
    expect(badge).toHaveClass(
      "absolute", "right-1", "bottom-1", "rounded", "px-1", "font-mono", "text-xs", "tabular-nums",
      "bg-surface-container-lowest/90", "text-on-surface",
    );
    expect(within(known).getByText("1시간 2분")).toBeInTheDocument();
    const unknownImage = unknown.querySelector("img");
    expect(unknownImage).toHaveAttribute("width", "112");
    expect(unknownImage?.parentElement?.children).toHaveLength(1);
    for (const { row, time } of [{ row: placeholder, time: "01:05" }, { row: nonHttps, time: "00:00" }]) {
      const placeholderBadge = within(row).getByText(time);
      expect(placeholderBadge).toHaveClass("font-mono");
      expect(placeholderBadge.parentElement).toHaveClass("relative");
      expect(placeholderBadge.previousElementSibling).toHaveClass("aspect-video", "w-full");
      expect(row.querySelector("img")).not.toBeInTheDocument();
    }
  });

  it("shows a thumbnail image or a placeholder box per row", async () => {
    respondWith({
      total: 3,
      jobs: [
        job({ jobId: 3, thumbnailUrl: "https://i.ytimg.com/vi/abc/hqdefault.jpg" }),
        job({ jobId: 2, thumbnailUrl: null }),
        job({ jobId: 1, thumbnailUrl: "http://i.ytimg.com/vi/abc/hqdefault.jpg" }), // not https: AC-11
      ],
    });
    render(<JobList />);

    await screen.findByText("총 3건");
    // The thumbnail is decorative (alt=""), so it has role "presentation", not "img" -- query the <img> tag itself.
    const [withThumbnail, withoutThumbnail, nonHttps] = screen.getAllByRole("link", { name: /#\d+/ });
    expect(withThumbnail.querySelector("img")).toHaveAttribute("src", "https://i.ytimg.com/vi/abc/hqdefault.jpg");
    expect(withoutThumbnail.querySelector("img")).not.toBeInTheDocument();
    expect(nonHttps.querySelector("img")).not.toBeInTheDocument();
  });

  it("falls back for a missing title, platform, progress and duration, and labels partial and failed jobs", async () => {
    respondWith({
      total: 3,
      jobs: [
        job({ jobId: 3, title: null, platform: null, status: "queued", progress: null, durationSeconds: null }),
        job({ jobId: 2, status: "partial", progress: { done: 3, total: 5 } }),
        job({ jobId: 1, status: "failed", progress: { done: 0, total: 5 } }),
      ],
    });
    render(<JobList />);

    await screen.findByText("총 3건");
    const [queued, partial, failed] = screen.getAllByRole("link", { name: /#\d+/ }).map((row) => within(row));
    expect(queued.getByText("제목 없음")).toBeInTheDocument();
    expect(queued.getByText("대기 중")).toBeInTheDocument();
    expect(queued.getByText("—")).toBeInTheDocument();
    expect(queued.queryByText("YouTube")).not.toBeInTheDocument();
    expect(queued.queryByText("파일")).not.toBeInTheDocument();
    expect(queued.queryByRole("progressbar")).not.toBeInTheDocument();
    expect(partial.getByText("부분 완료 · 18곡")).toBeInTheDocument();
    expect(failed.getByText("실패")).toBeInTheDocument();
  });

  it("shows track counts for finished jobs", async () => {
    respondWith({
      total: 5,
      jobs: [
        job({ jobId: 5, status: "done", trackCount: 18 }),
        job({ jobId: 4, status: "partial", trackCount: 3 }),
        job({ jobId: 3, status: "done", trackCount: 0 }),
        job({ jobId: 2, status: "failed", trackCount: 4 }),
        job({ jobId: 1, status: "segmenting", progress: { done: 2, total: 5 }, trackCount: 4 }),
      ],
    });
    render(<JobList />);

    await screen.findByText("총 5건");
    const rows = screen.getAllByRole("link", { name: /#\d+/ }).map((row) => within(row));
    expect(rows[0].getByText("완료 · 18곡")).toBeInTheDocument();
    expect(rows[1].getByText("부분 완료 · 3곡")).toBeInTheDocument();
    expect(rows[2].getByText("완료 · 0곡")).toBeInTheDocument();
    expect(rows[3].getByText("실패")).toBeInTheDocument(); // no count for a job that did not finish
    expect(rows[4].queryByText(/곡/)).not.toBeInTheDocument();
  });

  it("treats a job list without track counts as unusable", async () => {
    const { trackCount, ...withoutCount } = job({});
    expect(trackCount).toBe(18);
    respondWith({ total: 1, jobs: [withoutCount] });
    render(<JobList />);

    expect(await screen.findByText("작업 목록을 불러오지 못했어요")).toBeInTheDocument();
  });

  it("labels every in-progress stage with its own word", async () => {
    respondWith({
      total: 5,
      jobs: [
        job({ jobId: 5, status: "queued", progress: null }),
        job({ jobId: 4, status: "downloading", progress: null }),
        job({ jobId: 3, status: "extracting_audio", progress: null }),
        job({ jobId: 2, status: "segmenting", progress: { done: 2, total: 5 } }),
        job({ jobId: 1, status: "segmenting", progress: null }),
      ],
    });
    render(<JobList />);

    await screen.findByText("총 5건");
    const [queued, downloading, extracting, segmenting, noProgress] = screen
      .getAllByRole("link", { name: /#\d+/ })
      .map((row) => within(row));
    expect(queued.getByText("대기 중")).toBeInTheDocument();
    expect(downloading.getByText("다운로드 중")).toBeInTheDocument();
    expect(extracting.getByText("오디오 추출 중")).toBeInTheDocument();
    expect(segmenting.getByText("분석 중 2/5")).toBeInTheDocument();
    expect(segmenting.getByRole("progressbar")).toHaveAttribute("aria-valuenow", "2");
    expect(noProgress.getByText("분석 중")).toBeInTheDocument();
    for (const row of [queued, downloading, extracting, noProgress]) {
      expect(row.queryByRole("progressbar")).not.toBeInTheDocument();
    }
  });

  it("shows empty, signed-out, and error states", async () => {
    respondWith({ total: 0, jobs: [] });
    const { unmount } = render(<JobList />);
    expect(await screen.findByText("아직 분석한 영상이 없어요")).toBeInTheDocument();
    expect(screen.queryByText("총 0건")).not.toBeInTheDocument();
    unmount();

    respondWith({ detail: "Not authenticated" }, 401);
    const signedOut = render(<JobList />);
    expect(await screen.findByText(/로그인하면 최근 작업이 여기에 보여요/)).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "로그인하기" })).toHaveAttribute("href", "/login");
    signedOut.unmount();

    respondWith({ detail: "boom" }, 500);
    const failed = render(<JobList />);
    expect(await screen.findByText("작업 목록을 불러오지 못했어요")).toBeInTheDocument();
    failed.unmount();

    respondWith({ jobs: "nope" }); // 200, but not a job list
    const misshapen = render(<JobList />);
    expect(await screen.findByText("작업 목록을 불러오지 못했어요")).toBeInTheDocument();
    misshapen.unmount();

    vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new TypeError("Failed to fetch")));
    render(<JobList />);
    expect(await screen.findByText("작업 목록을 불러오지 못했어요")).toBeInTheDocument();
  });

  it("switches to the error state and stops refreshing when a refresh fails", async () => {
    vi.useFakeTimers();
    const running = { total: 1, jobs: [job({ status: "segmenting", progress: { done: 1, total: 5 } })] };
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce({ ok: true, status: 200, json: async () => running })
      .mockResolvedValue({ ok: false, status: 500, json: async () => ({ detail: "boom" }) });
    vi.stubGlobal("fetch", fetchMock);

    render(<JobList />);
    await act(() => vi.advanceTimersByTimeAsync(0));
    expect(screen.getByText("분석 중 1/5")).toBeInTheDocument();

    await act(() => vi.advanceTimersByTimeAsync(5000));
    expect(screen.getByText("작업 목록을 불러오지 못했어요")).toBeInTheDocument();
    await act(() => vi.advanceTimersByTimeAsync(60_000));
    expect(fetchMock).toHaveBeenCalledTimes(2);
  });

  it("keeps the copy note as one sentence beside its icon", async () => {
    respondWith({ total: 1, jobs: [job({})] });
    render(<JobList />);

    const sample = await screen.findByText("00:14:32 아티스트 - 곡명");
    const note = sample.closest("p");
    expect(note).toHaveClass("flex", "items-start", "gap-2");
    expect(note?.childNodes).toHaveLength(2);
    expect(note?.children).toHaveLength(2);
    expect(note?.firstElementChild).toBe(note?.querySelector('svg[aria-hidden="true"]'));
    const sentence = note?.lastElementChild;
    expect(sentence?.tagName).toBe("SPAN");
    expect(sentence).toHaveTextContent("결과는 00:14:32 아티스트 - 곡명 형식으로 복사할 수 있어요");
    expect(sentence).toContainElement(sample);
    expect(sample.tagName).toBe("CODE");
    expect(sample).toHaveClass("font-mono");
  });

  it("explains the copy format", async () => {
    respondWith({ total: 1, jobs: [job({})] });
    render(<JobList />);

    const sample = await screen.findByText("00:14:32 아티스트 - 곡명");
    expect(sample.parentElement).toHaveTextContent("결과는 00:14:32 아티스트 - 곡명 형식으로 복사할 수 있어요");
  });

  it("opens a job from its row", async () => {
    respondWith({ total: 2, jobs: [job({ jobId: 8, title: "first" }), job({ jobId: 7, title: "second" })] });
    render(<JobList />);

    const [first, second] = await screen.findAllByRole("link", { name: /#\d+/ });
    expect(first).toHaveAttribute("tabindex", "0");

    fireEvent.click(first);
    expect(push).toHaveBeenLastCalledWith("/jobs/8");

    fireEvent.keyDown(second, { key: "Enter" });
    expect(push).toHaveBeenLastCalledWith("/jobs/7");

    push.mockClear();
    fireEvent.keyDown(second, { key: "a" });
    expect(push).not.toHaveBeenCalled();
  });

  it("shows the auto-refresh note only while it refreshes", async () => {
    vi.useFakeTimers();
    const reply = (jobs: Job[]) => ({ ok: true, status: 200, json: async () => ({ total: jobs.length, jobs }) });
    const fetchMock = vi.fn()
      .mockResolvedValueOnce(reply([job({ jobId: 2, status: "segmenting" }), job({ jobId: 1 })]))
      .mockResolvedValueOnce(reply([job({ jobId: 2 }), job({ jobId: 1 })]));
    vi.stubGlobal("fetch", fetchMock);
    render(<JobList />);
    expect(screen.queryByText("5초마다 자동 갱신")).not.toBeInTheDocument();

    await act(() => vi.advanceTimersByTimeAsync(0));
    const note = screen.getByText("5초마다 자동 갱신");
    expect(note).toBeVisible();
    expect(note).toHaveClass("text-sm", "text-on-surface-variant");
    expect(note.firstElementChild).toHaveAttribute("aria-hidden", "true");
    expect(note.querySelector('svg[aria-hidden="true"]')).toHaveClass("size-3.5", "shrink-0", "text-secondary");

    await act(() => vi.advanceTimersByTimeAsync(5000));
    expect(screen.getByText("총 2건")).toBeInTheDocument();
    expect(screen.queryByText("5초마다 자동 갱신")).not.toBeInTheDocument();
    expect(vi.getTimerCount()).toBe(0);
  });

  it("refreshes every five seconds until all jobs finish", async () => {
    vi.useFakeTimers();
    const reply = (jobs: Job[]) => ({ ok: true, status: 200, json: async () => ({ total: jobs.length, jobs }) });
    const running = (done: number) => job({ status: "segmenting", progress: { done, total: 5 } });
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(reply([running(2)]))
      .mockResolvedValueOnce(reply([running(3)]))
      .mockResolvedValueOnce(reply([job({})]));
    vi.stubGlobal("fetch", fetchMock);
    const advance = (ms: number) => act(() => vi.advanceTimersByTimeAsync(ms));

    render(<JobList />);
    await advance(0);
    expect(fetchMock).toHaveBeenCalledTimes(1);
    expect(screen.getByText("분석 중 2/5")).toBeInTheDocument();

    await advance(4999);
    expect(fetchMock).toHaveBeenCalledTimes(1);
    await advance(1);
    expect(fetchMock).toHaveBeenCalledTimes(2);
    expect(screen.getByText("분석 중 3/5")).toBeInTheDocument();

    await advance(5000);
    expect(fetchMock).toHaveBeenCalledTimes(3);
    expect(screen.getByText("완료 · 18곡")).toBeInTheDocument();

    await advance(60_000);
    expect(fetchMock).toHaveBeenCalledTimes(3);
  });

  it("stops refreshing and ignores a late answer after unmounting", async () => {
    vi.useFakeTimers();
    const running = { total: 1, jobs: [job({ status: "segmenting", progress: { done: 1, total: 5 } })] };
    let answerLate: (value: unknown) => void = () => {};
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce({ ok: true, status: 200, json: async () => running })
      .mockReturnValueOnce(new Promise((resolve) => (answerLate = resolve)));
    vi.stubGlobal("fetch", fetchMock);
    const advance = (ms: number) => act(() => vi.advanceTimersByTimeAsync(ms));

    const { unmount } = render(<JobList />);
    await advance(0);
    await advance(5000); // the second request is now in flight
    expect(fetchMock).toHaveBeenCalledTimes(2);
    unmount();
    await advance(0);
    answerLate({ ok: true, status: 200, json: async () => running });
    await advance(30_000);

    expect(fetchMock).toHaveBeenCalledTimes(2);
    expect(vi.getTimerCount()).toBe(0);
  });

  it("clears its refresh timer when unmounted", async () => {
    vi.useFakeTimers();
    const running = { total: 1, jobs: [job({ status: "queued", progress: null })] };
    const fetchMock = vi.fn().mockResolvedValue({ ok: true, status: 200, json: async () => running });
    vi.stubGlobal("fetch", fetchMock);

    const { unmount } = render(<JobList />);
    await act(() => vi.advanceTimersByTimeAsync(0));
    expect(vi.getTimerCount()).toBe(1);

    unmount();
    expect(vi.getTimerCount()).toBe(0);
    await act(() => vi.advanceTimersByTimeAsync(30_000));
    expect(fetchMock).toHaveBeenCalledTimes(1);
  });
});
