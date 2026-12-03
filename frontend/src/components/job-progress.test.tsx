import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { JobProgress } from "./job-progress";
import { CARD } from "./ui";

const STEPS = [
  { label: "다운로드", done: true },
  { label: "오디오 추출", done: false },
];

describe("JobProgress", () => {
  it("fills the progress bar with the accent text color token inside a card", () => {
    render(<JobProgress status="extracting_audio" progressText="오디오 추출 중" steps={STEPS} progress={null} />);

    expect(screen.getByRole("region", { name: "진행 상황" })).toHaveClass(...CARD.split(" "), "p-4");
    const bar = screen.getByRole("progressbar", { name: "분석 진행" });
    expect(bar).toHaveClass("h-1.5", "rounded-full", "bg-surface-container-high");
    expect(bar.firstElementChild).toHaveClass("bg-secondary");
    expect(bar.firstElementChild).toHaveStyle({ width: "50%" });
  });
});
