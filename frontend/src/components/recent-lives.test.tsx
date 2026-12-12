import { act, fireEvent, render, screen, within } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

vi.mock("@/lib/settings", () => ({ fetchRecentLives: vi.fn() }));

import { fetchRecentLives, type RecentLives as RecentLivesResult } from "@/lib/settings";
import { RecentLives } from "./recent-lives";
import { FOCUS, ICON, LINK } from "./ui";

describe("RecentLives", () => {
  it("shows quick picks with titles and durations and respects disabled", async () => {
    const items = [
      { videoId: "first", title: "첫 라이브", url: "https://youtu.be/first", thumbnailUrl: null, durationSeconds: 15158 },
      { videoId: "second", title: "둘째 라이브", url: "https://youtu.be/second", thumbnailUrl: null, durationSeconds: 65 },
    ];
    vi.mocked(fetchRecentLives).mockResolvedValueOnce({ kind: "ok", items });
    const onPick = vi.fn();
    const { rerender, unmount } = render(<RecentLives disabled={false} onPick={onPick} />);

    const first = await screen.findByRole("button", { name: "첫 라이브 분석하기" });
    const second = screen.getByRole("button", { name: "둘째 라이브 분석하기" });
    expect(screen.getAllByRole("button")).toHaveLength(2);
    const heading = screen.getByText("최근 내 라이브");
    expect(heading).toHaveClass("inline-flex", "items-center", "gap-1.5", "text-on-surface-variant");
    expect(heading.querySelector("svg")).toHaveClass("lucide-history", ...ICON.split(" "));
    expect(heading.parentElement).toHaveClass("flex", "flex-col", "gap-2", "text-sm");
    expect(first.parentElement).toHaveClass("flex", "flex-wrap", "gap-2");
    for (const [button, title, duration] of [[first, "첫 라이브", "04:12:38"], [second, "둘째 라이브", "01:05"]] as const) {
      expect(button).toHaveAttribute("type", "button");
      expect(button).toBeEnabled();
      expect(button).toHaveClass("inline-flex", "min-w-0", "max-w-full", "items-center", "gap-2", "rounded-full", "border", "border-outline-variant", "px-3", "py-1", "text-on-surface", "hover:bg-surface-container", ...FOCUS.split(" "), "disabled:opacity-60");
      expect(within(button).getByText(title)).toHaveClass("truncate");
      expect(within(button).getByText(duration)).toHaveClass("shrink-0", "font-mono", "text-xs", "tabular-nums", "text-on-surface-variant");
      fireEvent.click(button);
    }
    expect(onPick.mock.calls).toEqual([[items[0].url], [items[1].url]]);
    rerender(<RecentLives disabled={true} onPick={onPick} />);
    for (const button of screen.getAllByRole("button")) {
      expect(button).toBeDisabled();
      fireEvent.click(button);
    }
    expect(onPick).toHaveBeenCalledTimes(2);
    unmount();

    vi.mocked(fetchRecentLives).mockResolvedValueOnce({ kind: "ok", items: [{ ...items[0], title: null, durationSeconds: null }] });
    render(<RecentLives disabled={false} onPick={onPick} />);
    const untitled = await screen.findByRole("button", { name: "제목 없음 분석하기" });
    expect(untitled).toHaveTextContent("제목 없음");
    expect(untitled.querySelectorAll("span")).toHaveLength(1);
  });

  it("shows loading, channel guidance, failure, empty and signed-out states", async () => {
    const results: RecentLivesResult[] = [{ kind: "noChannel" }, { kind: "failed" }, { kind: "ok", items: [] }, { kind: "signedOut" }];
    for (const result of results) {
      vi.mocked(fetchRecentLives).mockClear();
      let resolve!: (result: RecentLivesResult) => void;
      vi.mocked(fetchRecentLives).mockReturnValueOnce(new Promise((done) => { resolve = done; }));
      const { container, unmount } = render(<RecentLives disabled={false} onPick={vi.fn()} />);
      expect(screen.getByText("최근 라이브를 찾는 중")).toHaveClass("text-on-surface-variant");
      expect(fetchRecentLives).toHaveBeenCalledTimes(1);
      await act(async () => { resolve(result); });

      expect(screen.queryByText("최근 라이브를 찾는 중")).not.toBeInTheDocument();
      if (result.kind === "noChannel") {
        const link = screen.getByRole("link", { name: "채널을 설정하면 최근 라이브를 바로 고를 수 있어요" });
        expect(link).toHaveAttribute("href", "/settings");
        expect(link).toHaveClass(...LINK.split(" "));
      } else if (result.kind === "failed") {
        expect(screen.getByText("최근 라이브를 불러오지 못했어요")).toHaveClass("text-error");
      } else if (result.kind === "ok") {
        expect(screen.getByText("채널에 최근 라이브 다시보기가 없어요")).toHaveClass("text-on-surface-variant");
        expect(screen.queryByRole("button")).not.toBeInTheDocument();
      } else {
        expect(container).toBeEmptyDOMElement();
      }
      unmount();
    }
  });
});
