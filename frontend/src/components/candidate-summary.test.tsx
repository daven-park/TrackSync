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
  it("summarises candidates, untitled tracks and how export treats them", () => {
    const tracks: Track[] = [
      candidate,
      { ...candidate, id: 2 },
      { ...candidate, id: 3, title: "노래" },
      chapter,
      { ...candidate, id: 5, method: "manual", title: "직접 입력" },
    ];
    const { rerender } = render(<CandidateSummary tracks={tracks} recognitionEnabled={null} />);
    const summary = screen.getByRole("region", { name: "후보 안내" });
    expect(summary).toHaveClass("rounded-lg border border-outline-variant bg-surface-container-low p-3 text-sm text-on-surface-variant flex flex-col gap-1.5");
    expect(summary.querySelector("p > strong")).toHaveClass("text-on-surface");
    expect(Array.from(summary.querySelectorAll("p"), (line) => line.textContent)).toEqual([
      "가창 후보 3개 · 곡명 미확인 2개",
      "자동 식별 여부 미기록",
      "곡명은 트랙의 수정 버튼(연필)을 눌러 직접 입력해요.",
      "곡명이 없는 트랙은 댓글 복사와 TXT에서 빠져요. CSV에는 모두 들어가요.",
    ]);

    rerender(<CandidateSummary tracks={[{ ...candidate, method: "manual" }]} recognitionEnabled={null} />);
    expect(summary).toHaveTextContent("가창 후보 0개 · 곡명 미확인 1개");
    expect(summary.querySelectorAll("p")).toHaveLength(4);
  });

  it("says whether recognition ran, or that it was not recorded", () => {
    const tracks = [{ ...candidate, title: "노래" }];
    const { rerender } = render(<CandidateSummary tracks={tracks} recognitionEnabled={true} />);
    const summary = screen.getByRole("region", { name: "후보 안내" });
    expect(Array.from(summary.querySelectorAll("p"), (line) => line.textContent)).toEqual([
      "가창 후보 1개 · 곡명 미확인 0개",
      "자동 곡명 식별이 켜져 있어요. 추천 곡이 있으면 트랙에서 골라 확정할 수 있어요.",
    ]);
    rerender(<CandidateSummary tracks={tracks} recognitionEnabled={false} />);
    expect(summary.lastElementChild).toHaveTextContent("자동 곡명 식별은 지금 꺼져 있어요.");
    rerender(<CandidateSummary tracks={tracks} recognitionEnabled={null} />);
    expect(summary.lastElementChild).toHaveTextContent("자동 식별 여부 미기록");
  });

  it("renders nothing without candidates or untitled tracks", () => {
    const { container, rerender } = render(<CandidateSummary tracks={[]} recognitionEnabled={true} />);
    expect(container).toBeEmptyDOMElement();
    const tracks: Track[] = [chapter, { ...candidate, method: "manual", title: "노래" }];
    rerender(<CandidateSummary tracks={tracks} recognitionEnabled={false} />);
    expect(container).toBeEmptyDOMElement();
  });
});
