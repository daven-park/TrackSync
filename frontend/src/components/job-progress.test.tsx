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
