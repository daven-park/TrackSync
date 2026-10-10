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

function reply(body: unknown, status = 200) {
  return { ok: status >= 200 && status < 300, status, json: async () => body };
}

describe("JobView", () => {
  afterEach(() => {
    vi.useRealTimers();
    vi.unstubAllGlobals();
  });

  it("shows progress while the job runs", async () => {
    const fetchMock = vi
      .fn()
      .mockResolvedValue(reply(jobBody("extracting_audio", { progressText: "오디오 추출 중", steps: steps(3) })));
    vi.stubGlobal("fetch", fetchMock);
    render(<JobView jobId={7} />);

    expect(screen.getByText("불러오는 중")).toBeInTheDocument();
    expect(await screen.findByText("오디오 추출 중")).toBeInTheDocument();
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
});
