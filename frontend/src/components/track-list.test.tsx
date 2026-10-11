import { render, screen, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import type { Track } from "@/lib/tracks";
import { TrackList } from "./track-list";

function track(overrides: Partial<Track> = {}): Track {
  return {
    id: 1,
    startTime: 872,
    endTime: 1094,
    title: "사건의 지평선",
    artist: "윤하",
    confidence: null,
    method: "manual",
    ...overrides,
  };
}

describe("TrackList", () => {
  it("renders tracks in time order", () => {
    const tracks = [
      track({ id: 1, startTime: 872, endTime: 1094, title: "사건의 지평선", artist: "윤하" }),
      track({ id: 2, startTime: 1690, endTime: null, title: "Hype Boy", artist: "NewJeans" }),
    ];
    const { rerender } = render(<TrackList tracks={tracks} durationSeconds={15158} />);

    const rows = screen.getAllByRole("listitem").map((row) => within(row));
    expect(rows).toHaveLength(2);
    expect(rows[0].getByText("00:14:32")).toBeInTheDocument(); // an hour-long video: HH:MM:SS
    expect(rows[0].getByText("3:42")).toBeInTheDocument();
    expect(rows[0].getByText("사건의 지평선")).toBeInTheDocument();
    expect(rows[0].getByText("윤하")).toBeInTheDocument();
    expect(rows[1].getByText("00:28:10")).toBeInTheDocument();
    expect(rows[1].getByText("Hype Boy")).toBeInTheDocument();
    expect(rows[1].getByText("NewJeans")).toBeInTheDocument();
    // Only the row with an end time has a length.
    expect(rows[1].queryByText(/^\d+:\d{2}$/)).not.toBeInTheDocument();
    expect(rows[0].getByText("00:14:32")).toHaveClass("font-mono", "tabular-nums");

    // A video under an hour uses MM:SS, and a track with no name or artist still has a row.
    rerender(<TrackList tracks={[track({ title: null, artist: null })]} durationSeconds={2700} />);
    const [row] = screen.getAllByRole("listitem").map((item) => within(item));
    expect(row.getByText("14:32")).toBeInTheDocument();
    expect(row.getByText("제목 없음")).toBeInTheDocument();
  });

  it("shows an empty state", () => {
    render(<TrackList tracks={[]} durationSeconds={null} />);

    expect(screen.getByText("아직 트랙이 없어요. 곡이 시작한 시각과 곡명을 넣어 추가해 보세요.")).toBeInTheDocument();
    expect(screen.queryByRole("list")).not.toBeInTheDocument();
  });
});
