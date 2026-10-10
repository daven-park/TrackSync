import { render, screen, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { JobView } from "./job-view";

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
    updatedAt: new Date(2026, 9, 10, 12, 5).toISOString(),
    ...overrides,
  };
}

function timelineBody(overrides: Record<string, unknown> = {}) {
  return {
    segments: [],
    sourceTitle: "240518 노래방송 다시보기",
    platform: "youtube",
    sourceUrl: "https://www.youtube.com/watch?v=abc",
    thumbnailUrl: null,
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

  it("shows progress while the job runs", async () => {
    const fetchMock = stubApi(jobBody("extracting_audio", { progressText: "오디오 추출 중", steps: steps(3) }));
    render(<JobView jobId={7} />);

    expect(screen.getByText("불러오는 중")).toBeInTheDocument();
    const panel = await screen.findByRole("region", { name: "진행 상황" });
    expect(within(panel).getByText("오디오 추출 중")).toBeInTheDocument();
    expect(screen.queryByText("불러오는 중")).not.toBeInTheDocument();
    expect(fetchMock).toHaveBeenCalledWith("http://localhost:8000/jobs/7", { credentials: "include" });

    const items = screen.getAllByRole("listitem");
    expect(items.map((item) => item.textContent)).toEqual(STEP_LABELS.map((label, index) => `${index < 3 ? "✓" : "○"}${label}`));
    expect(within(items[0]).getByRole("img", { name: "완료" })).toBeInTheDocument();
    expect(within(items[3]).getByRole("img", { name: "대기" })).toBeInTheDocument();
    const bar = screen.getByRole("progressbar");
    expect(bar).toHaveAttribute("aria-valuenow", "3");
    expect(bar).toHaveAttribute("aria-valuemax", "4");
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
    expect(screen.getByText("4시간 12분")).toBeInTheDocument();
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
});
