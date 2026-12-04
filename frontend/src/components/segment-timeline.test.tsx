import { fireEvent, render, screen, within } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import type { Segment } from "@/lib/segments";
import { SegmentTimeline } from "./segment-timeline";
import { CARD } from "./ui";

const SEGMENTS: Segment[] = [
  { startTime: 0, endTime: 600, label: "singing", confidence: null },
  { startTime: 600, endTime: 900, label: "talk", confidence: null },
  { startTime: 900, endTime: 1000, label: "humming", confidence: null },
  { startTime: 1000, endTime: 1200, label: "bgm", confidence: null },
];

afterEach(() => vi.restoreAllMocks());

it("hides the quarter ticks on narrow screens", () => {
  render(<SegmentTimeline segments={SEGMENTS} durationSeconds={15158} currentTime={null} />);

  const ticks = Array.from(screen.getByText("00:00:00").parentElement?.children ?? []);
  expect(ticks).toHaveLength(5);
  expect(ticks[4]).toHaveTextContent("04:12:38");
  ticks.forEach((tick, index) => {
    if (index === 1 || index === 3) {
      expect(tick).toHaveClass("hidden", "sm:inline");
    } else {
      expect(tick).not.toHaveClass("hidden");
      expect(tick).not.toHaveClass("sm:inline");
    }
  });
});

it("shows the measured shares", () => {
  const { container, rerender } = render(<SegmentTimeline segments={SEGMENTS} durationSeconds={1200} currentTime={null} />);
  const shares = container.querySelector("dl");
  expect(shares).toHaveClass("grid", "grid-cols-2", "gap-2", "sm:grid-cols-4");
  const cells = Array.from(container.querySelectorAll("dl > div"));
  expect(cells.map((cell) => cell.textContent?.replace(/\s/g, ""))).toEqual([
    "완곡가창50%", "짧은허밍/후렴8%", "대화/소통25%", "BGM17%",
  ]);
  const colors = ["bg-secondary", "bg-secondary/45", "bg-outline", "bg-surface-container-highest"];
  cells.forEach((cell, index) => {
    expect(cell).toHaveClass("rounded-lg", "border", "border-outline-variant", "p-3");
    expect(cell.querySelector("dt")).toHaveClass("flex", "items-center", "gap-1.5", "text-xs", "text-on-surface-variant");
    expect(cell.querySelector('dt span[aria-hidden="true"]')).toHaveClass("size-2", "shrink-0", "rounded-full", colors[index]);
    expect(cell.querySelector("dd")).toHaveClass("text-lg", "font-semibold", "tabular-nums", "text-on-surface");
  });
  const hint = screen.getByText("분류된 시간 기준");
  expect(hint).toHaveClass("text-xs", "text-on-surface-variant");
  expect(hint.parentElement).toHaveClass("flex", "flex-col", "gap-2");
  expect(hint.previousElementSibling).toBe(shares);

  rerender(<SegmentTimeline segments={SEGMENTS} durationSeconds={2400} currentTime={null} />);
  expect(cells.map((cell) => cell.textContent?.replace(/\s/g, ""))).toEqual([
    "완곡가창50%", "짧은허밍/후렴8%", "대화/소통25%", "BGM17%",
  ]);
});

it("marks the current position", () => {
  const { rerender } = render(<SegmentTimeline segments={SEGMENTS} durationSeconds={1200} currentTime={300} />);
  const cursor = screen.getByTestId("segment-cursor");
  expect(cursor.style.left).toBe("25%");
  expect(cursor).toHaveClass("absolute", "inset-y-0", "w-0.5", "-translate-x-1/2", "bg-on-surface");
  expect(cursor.parentElement).toBe(screen.getByTestId("segment-bar"));

  rerender(<SegmentTimeline segments={SEGMENTS} durationSeconds={1200} currentTime={-50} />);
  expect(cursor.style.left).toBe("0%");
  rerender(<SegmentTimeline segments={SEGMENTS} durationSeconds={1200} currentTime={1500} />);
  expect(cursor.style.left).toBe("100%");
  rerender(<SegmentTimeline segments={SEGMENTS} durationSeconds={1200} currentTime={null} />);
  expect(screen.queryByTestId("segment-cursor")).not.toBeInTheDocument();
});

it("seeks to the clicked time only with a player", () => {
  const onSeek = vi.fn();
  const { rerender } = render(<SegmentTimeline segments={SEGMENTS} durationSeconds={1200} currentTime={null} onSeek={onSeek} />);
  const bar = screen.getByTestId("segment-bar");
  const rect = vi.spyOn(bar, "getBoundingClientRect").mockReturnValue(new DOMRect(0, 0, 400, 40));
  expect(bar).toHaveClass("cursor-pointer");
  expect(screen.getByText("막대를 누르면 그 시각으로 이동해요")).toHaveClass("text-sm", "text-on-surface-variant");
  fireEvent.click(bar, { clientX: 100 });
  expect(onSeek).toHaveBeenLastCalledWith(300);
  fireEvent.click(bar, { clientX: -50 });
  expect(onSeek).toHaveBeenLastCalledWith(0);
  fireEvent.click(bar, { clientX: 500 });
  expect(onSeek).toHaveBeenLastCalledWith(1200);
  rect.mockReturnValue(new DOMRect(100, 0, 400, 40));
  fireEvent.click(bar, { clientX: 200 });
  expect(onSeek).toHaveBeenLastCalledWith(300);
  expect(onSeek).toHaveBeenCalledTimes(4);

  onSeek.mockClear();
  rect.mockClear();
  rerender(<SegmentTimeline segments={SEGMENTS} durationSeconds={1200} currentTime={null} />);
  expect(bar).not.toHaveClass("cursor-pointer");
  expect(screen.queryByText("막대를 누르면 그 시각으로 이동해요")).not.toBeInTheDocument();
  fireEvent.click(bar, { clientX: 100 });
  expect(onSeek).not.toHaveBeenCalled();
  expect(rect).not.toHaveBeenCalled();
});

it("draws one coloured block per segment", () => {
  render(<SegmentTimeline segments={SEGMENTS} durationSeconds={1200} currentTime={null} />);

  expect(screen.getByRole("region", { name: "감지 구간" })).toHaveClass(...CARD.split(" "), "flex", "flex-col", "gap-4", "p-4", "md:p-6");
  const bar = screen.getByTestId("segment-bar");
  expect(bar).toHaveAttribute("aria-hidden", "true");
  expect(bar).toHaveClass("relative", "h-10", "w-full", "overflow-hidden", "rounded-lg", "bg-surface-container");
  const blocks = bar.querySelectorAll("span");
  expect(blocks).toHaveLength(4);
  const positions = [0, 50, 75, 1000 / 12];
  const widths = [50, 25, 100 / 12, 200 / 12];
  const colors = ["bg-secondary", "bg-outline", "bg-secondary/45", "bg-surface-container-highest"];
  blocks.forEach((block, index) => {
    expect(parseFloat(block.style.left)).toBeCloseTo(positions[index]);
    expect(parseFloat(block.style.width)).toBeCloseTo(widths[index]);
    expect(block.style.left).toMatch(/%$/);
    expect(block.style.width).toMatch(/%$/);
    expect(block).toHaveClass("absolute", "inset-y-0", colors[index]);
  });
});

it("shows the legend and five ticks, or nothing without segments", () => {
  const { container, rerender } = render(<SegmentTimeline segments={SEGMENTS} durationSeconds={1200} currentTime={null} />);
  const heading = screen.getByRole("heading", { level: 2, name: "감지 구간" });
  expect(heading).toHaveClass("flex", "items-center", "gap-2", "text-lg", "font-semibold", "text-on-surface");
  expect(heading.querySelector('svg[aria-hidden="true"]')).toHaveClass("lucide-audio-waveform", "size-5", "shrink-0", "text-secondary");
  expect(heading.parentElement).toHaveClass("flex", "flex-wrap", "items-center", "justify-between", "gap-x-4", "gap-y-2");
  const legend = screen.getByRole("list", { name: "범례" });
  expect(legend).toHaveClass("flex", "flex-wrap", "gap-x-3", "gap-y-1", "text-xs", "text-on-surface-variant");
  const items = within(legend).getAllByRole("listitem");
  const labels = ["완곡 가창", "짧은 허밍/후렴", "대화/소통", "BGM"];
  const colors = ["bg-secondary", "bg-secondary/45", "bg-outline", "bg-surface-container-highest"];
  expect(items.map((item) => item.textContent)).toEqual(labels);
  items.forEach((item, index) => {
    expect(item).toHaveClass("inline-flex", "items-center", "gap-1.5");
    expect(item.querySelector('span[aria-hidden="true"]')).toHaveClass("size-2.5", "shrink-0", "rounded-full", colors[index]);
  });
  const ticks = screen.getByText("00:00").parentElement;
  expect(ticks).toHaveAttribute("aria-hidden", "true");
  expect(ticks).toHaveClass("flex", "justify-between", "font-mono", "text-xs", "tabular-nums", "text-on-surface-variant");
  expect(Array.from(ticks?.children ?? [], (tick) => tick.textContent)).toEqual(["00:00", "05:00", "10:00", "15:00", "20:00"]);

  rerender(<SegmentTimeline segments={SEGMENTS} durationSeconds={7200} currentTime={null} />);
  expect(screen.getByText("02:00:00")).toBeInTheDocument();
  rerender(<SegmentTimeline segments={SEGMENTS} durationSeconds={null} currentTime={null} />);
  expect(screen.getByText("20:00")).toBeInTheDocument();
  rerender(<SegmentTimeline segments={[]} durationSeconds={1200} currentTime={null} />);
  expect(container).toBeEmptyDOMElement();
  for (const durationSeconds of [0, -1]) {
    rerender(<SegmentTimeline segments={SEGMENTS} durationSeconds={durationSeconds} currentTime={null} />);
    expect(container).toBeEmptyDOMElement();
  }
});
