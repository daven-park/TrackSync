import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import type { Track } from "@/lib/tracks";
import { CandidateSummary } from "./candidate-summary";

const candidate: Track = {
  kind: "song",
  id: 1,
  startTime: 0,
  endTime: null,
  title: null,
  artist: null,
  note: null,
  confidence: null,
  method: "segment",
};
const chapter: Track = { ...candidate, id: 4, kind: "chapter" };

describe("CandidateSummary", () => {
  it("shows only the two counts", () => {
    const tracks: Track[] = [
      candidate,
      { ...candidate, id: 2 },
      { ...candidate, id: 3, title: "노래" },
      chapter,
      { ...candidate, id: 5, method: "manual", title: "직접 입력" },
    ];
    const { rerender } = render(<CandidateSummary tracks={tracks} />);
    const summary = screen.getByRole("region", { name: "후보 안내" });
    expect(summary.textContent).toBe("가창 후보 3개 · 곡명 미확인 2개");
    rerender(<CandidateSummary tracks={[{ ...candidate, method: "manual" }]} />);
    expect(summary.textContent).toBe("가창 후보 0개 · 곡명 미확인 1개");
    rerender(<CandidateSummary tracks={[{ ...candidate, title: "노래" }]} />);
    expect(summary.textContent).toBe("가창 후보 1개 · 곡명 미확인 0개");
  });

  it("renders nothing without candidates or untitled tracks", () => {
    const { container, rerender } = render(<CandidateSummary tracks={[]} />);
    expect(container).toBeEmptyDOMElement();
    const tracks: Track[] = [chapter, { ...candidate, method: "manual", title: "노래" }];
    rerender(<CandidateSummary tracks={tracks} />);
    expect(container).toBeEmptyDOMElement();
  });
});
