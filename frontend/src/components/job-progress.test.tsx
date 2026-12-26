import { render, screen } from "@testing-library/react";
import type { AnchorHTMLAttributes } from "react";
import { describe, expect, it, vi } from "vitest";

vi.mock("next/link", () => ({
  default: (props: AnchorHTMLAttributes<HTMLAnchorElement>) => <a {...props} />,
}));

import { JobProgress } from "./job-progress";
import { CARD, LINK } from "./ui";

const STEPS = [
  { label: "다운로드", done: true },
  { label: "오디오 추출", done: false },
];

describe("JobProgress", () => {
  it("directs a recording job to the monitor instead of analysis steps", () => {
    render(<JobProgress status="recording" progressText="실시간 녹화 중" steps={STEPS} progress={null} />);

    const status = screen.getByRole("status");
    expect(status).toHaveClass("flex", "flex-col", "gap-2", "rounded-xl", "border", "border-outline-variant", "bg-surface-container-low", "p-4", "text-sm");
    const heading = screen.getByText("실시간으로 녹화하고 있어요");
    expect(heading).toHaveClass("inline-flex", "items-center", "gap-2", "font-medium", "text-on-surface");
    expect(heading.firstElementChild).toHaveAttribute("aria-hidden", "true");
    expect(heading.firstElementChild).toHaveClass("size-2", "rounded-full", "bg-error", "animate-pulse");
    expect(screen.getByText("방송이 끝나거나 모니터를 중지하면 이 화면에서 분석이 이어져요.")).toHaveClass("text-on-surface-variant");
    expect(screen.getByRole("link", { name: "모니터 보기" })).toHaveAttribute("href", "/monitor");
    expect(screen.getByRole("link", { name: "모니터 보기" })).toHaveClass(...LINK.split(" "));
    expect(screen.queryByRole("list")).not.toBeInTheDocument();
    expect(screen.queryByRole("progressbar")).not.toBeInTheDocument();
  });

  it("fills the progress bar with the accent text color token inside a card", () => {
    render(<JobProgress status="extracting_audio" progressText="오디오 추출 중" steps={STEPS} progress={null} />);

    expect(screen.getByRole("region", { name: "진행 상황" })).toHaveClass(...CARD.split(" "), "p-4");
    const bar = screen.getByRole("progressbar", { name: "분석 진행" });
    expect(bar).toHaveClass("h-1.5", "rounded-full", "bg-surface-container-high");
    expect(bar.firstElementChild).toHaveClass("bg-secondary");
    expect(bar.firstElementChild).toHaveStyle({ width: "50%" });
  });
});

it("marks the active stage and animates only unmeasured work", () => {
  const labels = ["대기열 등록", "다운로드", "오디오 추출", "세그먼트 생성"];
  const { rerender } = render(<JobProgress status="queued" progressText="대기 중" steps={[]} progress={null} />);
  for (const [i, status] of (["queued", "downloading", "extracting_audio", "segmenting"] as const).entries()) {
    const steps = labels.map((label, index) => ({ label, done: index < i }));
    rerender(<JobProgress status={status} progressText="작업 중" steps={steps} progress={null} />);
    expect(screen.getByRole("status")).toHaveTextContent(`${i + 1} / 4단계`);
    expect(screen.getByRole("img", { name: "진행 중" }).parentElement).toHaveAttribute("aria-current", "step");
    expect(screen.getAllByRole("listitem")[i]).toHaveClass("text-secondary");
    expect(screen.getByRole("progressbar").querySelector(".motion-safe\\:animate-job-sweep")).toBeInTheDocument();
    expect(screen.queryByText(/%/)).toBeNull();
  }
});

it("shows measured analysis progress without rounding unfinished work to 100%", () => {
  const panel = (done: number, total: number) => (
    <JobProgress status="segmenting" progressText="분석 중" steps={STEPS} progress={{ done, total }} />
  );
  const { rerender } = render(panel(2, 5));
  expect(screen.getByRole("status")).toHaveTextContent("40%");
  expect(screen.getByRole("progressbar")).toHaveAttribute("aria-valuetext", "40%");
  expect(screen.getByRole("progressbar").children).toHaveLength(1);
  rerender(panel(299, 300));
  expect(screen.getByRole("status")).toHaveTextContent("99%");
  rerender(panel(0, 0));
  expect(screen.getByRole("status")).toHaveTextContent("2 / 2단계");
});
