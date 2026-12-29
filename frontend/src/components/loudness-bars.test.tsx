import { render, screen } from "@testing-library/react";
import { expect, it } from "vitest";
import { SEGMENT_FILL, UNCLASSIFIED_FILL, type Segment } from "@/lib/segments";
import { LoudnessBars } from "./loudness-bars";

it("draws bars, skips missing ones and dims the unplayed part", () => {
  const labels: (Segment["label"] | null)[] = ["singing", null, "talk"];
  const props = { values: [60, null, 30], labels, from: 0, to: 3, name: "전체 음량 파형" };
  const { rerender } = render(<LoudnessBars {...props} playedUntil={1.5} />);
  const svg = screen.getByRole("img", { name: props.name });
  expect(svg).toHaveAttribute("viewBox", "0 -24 3 148");
  expect(svg).toHaveAttribute("preserveAspectRatio", "none");
  expect(svg).toHaveClass("absolute inset-0 h-full w-full", { exact: true });
  const bars = svg.querySelectorAll("rect");
  expect(bars).toHaveLength(2);
  expect(bars[0]).toHaveAttribute("x", "0.15");
  expect(bars[0]).toHaveAttribute("width", "0.7");
  expect(bars[0]).toHaveAttribute("height", "60");
  expect(bars[0]).toHaveAttribute("y", "20");
  expect(bars[0]).toHaveClass(SEGMENT_FILL.singing, { exact: true });
  expect(bars[1]).toHaveAttribute("x", "2.15");
  expect(bars[1]).toHaveAttribute("height", "30");
  expect(bars[1]).toHaveAttribute("y", "35");
  expect(bars[1]).toHaveClass(SEGMENT_FILL.talk + " opacity-50", { exact: true });

  rerender(<LoudnessBars {...props} playedUntil={null} />);
  expect(svg.querySelector(".opacity-50")).toBeNull();

  rerender(<LoudnessBars {...props} values={[0, 1]} labels={[null, null]} from={10} to={14} playedUntil={12} />);
  const quiet = svg.querySelectorAll("rect");
  expect(quiet[0]).toHaveAttribute("height", "2");
  expect(quiet[0]).toHaveAttribute("y", "49");
  expect(quiet[0]).toHaveClass(UNCLASSIFIED_FILL, { exact: true });
  expect(quiet[1]).toHaveClass(UNCLASSIFIED_FILL + " opacity-50", { exact: true });
});
