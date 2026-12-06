import { render, screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { fetchMonthUsage } from "@/lib/usage";
import { UsageCard } from "./usage-card";

vi.mock("@/lib/usage", () => ({ fetchMonthUsage: vi.fn() }));

describe("UsageCard", () => {
  it("shows the month's duration, guidance and gauge after loading", async () => {
    vi.mocked(fetchMonthUsage).mockResolvedValue(4200);
    const { unmount } = render(<UsageCard />);

    const card = await screen.findByRole("region", { name: "이번 달 사용량" });
    expect(card).toHaveClass("rounded-xl", "border", "border-outline-variant", "bg-surface-container-lowest", "flex", "flex-col", "gap-1", "p-3");
    expect(screen.getByText("1시간 10분")).toHaveClass("text-lg", "font-semibold", "tabular-nums", "text-on-surface");
    expect(screen.getByText("분석한 영상 길이 · 한도 없음")).toHaveClass("text-xs", "text-on-surface-variant");
    const heading = screen.getByText("이번 달 사용량");
    expect(heading).toHaveClass("flex", "items-center", "gap-1.5", "text-xs", "text-on-surface-variant");
    expect(heading.querySelector('svg[aria-hidden="true"]')).toHaveClass("lucide-gauge", "size-4", "shrink-0");
    unmount();

    vi.mocked(fetchMonthUsage).mockResolvedValue(0);
    render(<UsageCard />);
    expect(await screen.findByText("0분")).toBeVisible();
  });

  it("renders nothing while loading or when usage is unavailable", async () => {
    let resolveUsage: (value: number | null) => void = () => {};
    vi.mocked(fetchMonthUsage).mockReturnValue(new Promise((resolve) => { resolveUsage = resolve; }));
    const { container } = render(<UsageCard />);
    expect(container).toBeEmptyDOMElement();

    resolveUsage(null);
    await waitFor(() => expect(fetchMonthUsage).toHaveResolvedWith(null));
    expect(container).toBeEmptyDOMElement();
  });
});
