import { render, screen, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import type { Track } from "@/lib/tracks";
import { NowPlayingCard } from "./now-playing-card";
import { CARD } from "./ui";

const TRACK: Track = {
  id: 1, kind: "song", method: "manual", startTime: 872, endTime: 1094,
  title: "사건의 지평선", artist: "윤하", note: null, confidence: null,
};

describe("NowPlayingCard", () => {
  it("shows the playing track with its number", () => {
    render(<NowPlayingCard track={TRACK} index={3} />);

    const card = screen.getByRole("region", { name: "지금 재생 중" });
    expect(card).toHaveClass(...CARD.split(" "), "flex", "items-center", "gap-4", "p-4");
    expect(within(card).getByText("#3 NOW PLAYING")).toHaveClass("font-mono", "text-xs", "font-semibold", "tracking-wide", "text-secondary");
    expect(within(card).getByText("사건의 지평선")).toHaveClass("truncate", "text-lg", "font-semibold", "text-on-surface");
    expect(within(card).getByText("윤하")).toHaveClass("truncate", "text-sm", "text-on-surface-variant");
    const tile = card.firstElementChild;
    expect(tile).toHaveAttribute("aria-hidden", "true");
    expect(tile).toHaveClass("grid", "size-12", "shrink-0", "place-items-center", "rounded-xl", "bg-primary-container", "text-on-primary-container");
    expect(tile?.querySelector('svg[aria-hidden="true"]')).toHaveClass("size-6");
    expect(within(card).queryByText("재생 중", { exact: true })).not.toBeInTheDocument();
  });

  it("shows a hint before playback and a placeholder title", () => {
    const { rerender } = render(<NowPlayingCard track={null} index={null} />);
    const card = screen.getByRole("region", { name: "지금 재생 중" });
    expect(within(card).getByText("트랙을 누르면 그 시각부터 재생돼요")).toHaveClass("text-sm", "text-on-surface-variant");
    expect(card.firstElementChild).toHaveClass("bg-surface-container", "text-on-surface-variant");
    expect(card.querySelector('svg[aria-hidden="true"]')).toHaveClass("size-6");
    expect(within(card).queryByText(/NOW PLAYING/)).not.toBeInTheDocument();

    rerender(<NowPlayingCard track={{ ...TRACK, title: null, artist: null }} index={1} />);
    expect(within(card).getByText("곡명 미확인")).toBeVisible();
    expect(within(card).getByText("#1 NOW PLAYING")).toBeVisible();
    expect(within(card).queryByText("윤하")).not.toBeInTheDocument();
    expect(within(card).queryByText("재생 중", { exact: true })).not.toBeInTheDocument();
  });
});
