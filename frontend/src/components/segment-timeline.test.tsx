import { fireEvent, render, screen, within } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import type { Segment } from "@/lib/segments";
import type { Track } from "@/lib/tracks";
import { SegmentTimeline } from "./segment-timeline";
import { BUTTON_OUTLINE_SM, CARD, FOCUS, ICON } from "./ui";

const SEGMENTS: Segment[] = [
  { startTime: 0, endTime: 600, label: "singing", confidence: null },
  { startTime: 600, endTime: 900, label: "talk", confidence: null },
  { startTime: 900, endTime: 1000, label: "humming", confidence: null },
  { startTime: 1000, endTime: 1200, label: "bgm", confidence: null },
];

afterEach(() => vi.restoreAllMocks());

it("keeps the zoom icons small and the markers light", () => {
  const tracks: Track[] = [{
    id: 1, startTime: 300, endTime: 600, title: "사건의 지평선", artist: "윤하",
    note: null, confidence: null, kind: "song", method: "manual",
  }];
  render(<SegmentTimeline segments={SEGMENTS} durationSeconds={1200} currentTime={null} tracks={tracks} />);
  for (const name of ["확대", "축소"]) {
    const icon = screen.getByRole("button", { name }).querySelector("svg");
    expect(icon).toHaveClass(...ICON.split(" "));
    expect(icon).toHaveAttribute("aria-hidden", "true");
  }
  const marker = screen.getByRole("button", { name: "사건의 지평선 05:00" });
  expect(marker).toHaveClass("top-1", "size-2.5", "rounded-full", "ring-2", "ring-surface-container-lowest");
  for (const oldClass of ["top-0", "rounded-b-sm", "h-3", "w-3"]) expect(marker).not.toHaveClass(oldClass);
});

it("shows a time and label tooltip on hover", () => {
  const segments = [SEGMENTS[0]];
  const { rerender } = render(<SegmentTimeline segments={segments} durationSeconds={1200} currentTime={null} />);
  const bar = screen.getByTestId("segment-bar");
  const rect = vi.spyOn(bar, "getBoundingClientRect").mockReturnValue(new DOMRect(0, 0, 400, 40));
  expect(screen.queryByText(/ · /)).not.toBeInTheDocument();
  fireEvent.mouseMove(bar, { clientX: 100 });
  const tooltip = screen.getByText("05:00 · 완곡 가창");
  expect(tooltip).toHaveAttribute("aria-hidden", "true");
  expect(tooltip.parentElement).toBe(bar);
  expect(tooltip).toHaveClass("pointer-events-none", "absolute", "-top-1", "z-20", "-translate-x-1/2", "-translate-y-full", "rounded-md", "bg-surface-container-highest", "px-2", "py-1", "text-xs", "font-medium", "whitespace-nowrap", "text-on-surface");
  expect(tooltip.style.left).toBe("25%");
  fireEvent.mouseMove(bar, { clientX: 300 });
  expect(screen.getByText("15:00 · 분류 안 됨")).toBe(tooltip);
  expect(tooltip.style.left).toBe("75%");
  fireEvent.mouseMove(bar, { clientX: -10 });
  expect(tooltip).toHaveTextContent("00:00 · 완곡 가창");
  expect(tooltip.style.left).toBe("5%");
  fireEvent.mouseMove(bar, { clientX: 410 });
  expect(tooltip).toHaveTextContent("20:00 · 분류 안 됨");
  expect(tooltip.style.left).toBe("95%");
  fireEvent.mouseLeave(bar);
  expect(tooltip).not.toBeInTheDocument();

  fireEvent.click(screen.getByRole("button", { name: "확대" }));
  fireEvent.click(screen.getByRole("button", { name: "확대" }));
  fireEvent.change(screen.getByRole("slider", { name: "보기 위치" }), { target: { value: "600" } });
  rect.mockReturnValue(new DOMRect(100, 0, 400, 40));
  fireEvent.mouseMove(bar, { clientX: 300 });
  expect(screen.getByText("12:30 · 분류 안 됨").style.left).toBe("50%");
  fireEvent.mouseLeave(bar);
  rerender(<SegmentTimeline segments={segments} durationSeconds={7200} currentTime={null} />);
  fireEvent.mouseMove(bar, { clientX: 300 });
  expect(screen.getByText("00:25:00 · 분류 안 됨")).toBeInTheDocument();
});

it("marks titled tracks and seeks from a marker", () => {
  const track: Track = {
    id: 1, startTime: 872, endTime: 1094, title: "사건의 지평선", artist: "윤하",
    note: null, confidence: null, kind: "song", method: "manual",
  };
  const tracks: Track[] = [track, { ...track, id: 2, startTime: 9000, title: "Sparks" }, { ...track, id: 3, title: null }];
  const onSeek = vi.fn();
  const props = { segments: SEGMENTS, durationSeconds: 15158, currentTime: null, tracks };
  const { rerender } = render(<SegmentTimeline {...props} onSeek={onSeek} />);
  const bar = screen.getByTestId("segment-bar");
  const rect = vi.spyOn(bar, "getBoundingClientRect").mockReturnValue(new DOMRect(0, 0, 400, 40));
  const first = screen.getByRole("button", { name: "사건의 지평선 00:14:32" });
  const second = screen.getByRole("button", { name: "Sparks 02:30:00" });
  expect(within(bar).getAllByRole("button")).toHaveLength(2);
  expect(first.parentElement).toBe(bar);
  expect(first).toHaveAttribute("type", "button");
  expect(first).toHaveClass("absolute", "top-1", "z-10", "size-2.5", "-translate-x-1/2", "rounded-full", "bg-on-surface", "ring-2", "ring-surface-container-lowest", ...FOCUS.split(" "));
  expect(parseFloat(first.style.left)).toBeCloseTo(872 / 15158 * 100);
  expect(parseFloat(second.style.left)).toBeCloseTo(9000 / 15158 * 100);
  fireEvent.click(first);
  expect(onSeek).toHaveBeenCalledExactlyOnceWith(872);
  expect(rect).not.toHaveBeenCalled();
  fireEvent.click(second);
  expect(onSeek).toHaveBeenLastCalledWith(9000);
  expect(onSeek).toHaveBeenCalledTimes(2);
  expect(rect).not.toHaveBeenCalled();

  fireEvent.click(screen.getByRole("button", { name: "확대" }));
  expect(screen.queryByRole("button", { name: "Sparks 02:30:00" })).not.toBeInTheDocument();
  expect(parseFloat(first.style.left)).toBeCloseTo(872 / 7579 * 100);
  fireEvent.change(screen.getByRole("slider", { name: "보기 위치" }), { target: { value: "1000" } });
  expect(screen.queryByRole("button", { name: "사건의 지평선 00:14:32" })).not.toBeInTheDocument();
  fireEvent.change(screen.getByRole("slider", { name: "보기 위치" }), { target: { value: "872" } });
  expect(screen.getByRole("button", { name: "사건의 지평선 00:14:32" }).style.left).toBe("0%");

  onSeek.mockClear();
  rerender(<SegmentTimeline {...props} />);
  const disabled = screen.getByRole("button", { name: "사건의 지평선 00:14:32" });
  expect(disabled).toBeDisabled();
  fireEvent.click(disabled);
  expect(onSeek).not.toHaveBeenCalled();
});

it("zooms and pans the visible window", () => {
  const loudness = Array.from({ length: 1200 }, (_, i) => i < 600 ? 20 : 80);
  render(<SegmentTimeline segments={SEGMENTS} durationSeconds={1200} currentTime={null} loudness={loudness} />);
  const zoomIn = screen.getByRole("button", { name: "확대" });
  const zoomOut = screen.getByRole("button", { name: "축소" });
  expect(zoomOut).toBeDisabled();
  expect(screen.getByText("1×")).toHaveClass("text-xs", "tabular-nums", "text-on-surface-variant");
  expect(screen.queryByRole("slider", { name: "보기 위치" })).not.toBeInTheDocument();
  expect(zoomIn).toHaveClass(...BUTTON_OUTLINE_SM.split(" "));
  expect(zoomOut).toHaveClass(...BUTTON_OUTLINE_SM.split(" "));
  expect(zoomIn.querySelector("svg")).toHaveClass("lucide-zoom-in");
  expect(zoomOut.querySelector("svg")).toHaveClass("lucide-zoom-out");
  fireEvent.click(zoomIn);
  fireEvent.click(zoomIn);
  expect(screen.getByText("4×")).toBeInTheDocument();
  const ticks = screen.getByText("00:00").parentElement;
  expect(ticks?.lastElementChild).toHaveTextContent("05:00");
  const slider = screen.getByRole("slider", { name: "보기 위치" });
  expect(slider).toHaveClass("w-full", "accent-secondary");
  expect(slider).toHaveAttribute("min", "0");
  expect(slider).toHaveAttribute("max", "900");
  expect(slider).toHaveAttribute("step", "15");
  expect(screen.getByRole("img", { name: "음량 파형" }).querySelector("rect")).toHaveAttribute("height", "20");
  fireEvent.change(slider, { target: { value: "900" } });
  expect(ticks?.firstElementChild).toHaveTextContent("15:00");
  expect(ticks?.lastElementChild).toHaveTextContent("20:00");
  expect(slider).toHaveValue("900");
  expect(screen.getByRole("img", { name: "음량 파형" }).querySelector("rect")).toHaveAttribute("height", "80");
  expect(screen.getByRole("img", { name: "음량 파형" }).querySelector("rect")).toHaveClass("fill-secondary/45");
  fireEvent.click(zoomOut);
  expect(slider).toHaveValue("600");
  fireEvent.click(zoomOut);
  expect(screen.getByText("1×")).toBeInTheDocument();
  expect(ticks?.firstElementChild).toHaveTextContent("00:00");
  expect(screen.queryByRole("slider", { name: "보기 위치" })).not.toBeInTheDocument();
  for (let i = 0; i < 4; i++) fireEvent.click(zoomIn);
  expect(screen.getByText("8×")).toBeInTheDocument();
  expect(zoomIn).toBeDisabled();
});

it("seeks within the zoomed window", () => {
  const onSeek = vi.fn();
  const props = { segments: SEGMENTS, durationSeconds: 1200, onSeek };
  const { rerender } = render(<SegmentTimeline {...props} currentTime={300} />);
  fireEvent.click(screen.getByRole("button", { name: "확대" }));
  fireEvent.click(screen.getByRole("button", { name: "확대" }));
  fireEvent.change(screen.getByRole("slider", { name: "보기 위치" }), { target: { value: "600" } });
  expect(screen.queryByTestId("segment-cursor")).not.toBeInTheDocument();
  const bar = screen.getByTestId("segment-bar");
  const blocks = bar.querySelectorAll("span");
  expect(blocks).toHaveLength(1);
  expect(blocks[0]).toHaveClass("bg-outline");
  expect(blocks[0]).toHaveStyle({ left: "0%", width: "100%" });
  vi.spyOn(bar, "getBoundingClientRect").mockReturnValue(new DOMRect(0, 0, 400, 40));
  fireEvent.click(bar, { clientX: 200 });
  expect(onSeek).toHaveBeenLastCalledWith(750);
  for (const [currentTime, left] of [[600, "0%"], [750, "50%"], [900, "100%"]] as const) {
    rerender(<SegmentTimeline {...props} currentTime={currentTime} />);
    expect(screen.getByTestId("segment-cursor").style.left).toBe(left);
  }
  rerender(<SegmentTimeline {...props} currentTime={901} />);
  expect(screen.queryByTestId("segment-cursor")).not.toBeInTheDocument();
  rerender(<SegmentTimeline {...props} currentTime={null} />);
  expect(screen.queryByTestId("segment-cursor")).not.toBeInTheDocument();
});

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
  expect(cursor).toHaveAttribute("aria-hidden", "true");
  expect(cursor.parentElement?.parentElement).toBe(screen.getByTestId("segment-bar"));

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
  expect(bar).not.toHaveAttribute("aria-hidden");
  expect(bar).toHaveClass("relative", "h-14", "w-full");
  expect(bar.firstElementChild).toHaveClass("absolute", "inset-0", "overflow-hidden", "rounded-lg", "bg-surface-container");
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

it("draws a loudness waveform coloured by segment", () => {
  const loudness = Array.from({ length: 1205 }, (_, i) => i === 1204 ? 100 : i % 2 === 0 ? 0 : 80);
  const segments = [SEGMENTS[0]];
  const { rerender } = render(<SegmentTimeline segments={segments} durationSeconds={1200} currentTime={300} loudness={loudness} />);
  const bar = screen.getByTestId("segment-bar");
  const svg = screen.getByRole("img", { name: "음량 파형" });
  expect(bar).toHaveClass("relative", "w-full", "h-20");
  expect(bar).not.toHaveAttribute("aria-hidden");
  expect(svg.parentElement).not.toHaveAttribute("aria-hidden");
  expect(svg.parentElement).toBe(bar.firstElementChild);
  expect(svg).toHaveAttribute("viewBox", "0 0 240 100");
  expect(svg).toHaveAttribute("preserveAspectRatio", "none");
  expect(svg).toHaveClass("absolute", "inset-0", "h-full", "w-full");
  const rects = Array.from(svg.querySelectorAll("rect"));
  expect(rects).toHaveLength(240);
  rects.forEach((rect, i) => {
    expect(rect).toHaveClass(i < 120 ? "fill-secondary" : "fill-outline-variant");
    expect(rect).toHaveAttribute("x", String(i + 0.15));
    expect(rect).toHaveAttribute("width", "0.7");
    expect(rect).toHaveAttribute("height", "80");
    expect(rect).toHaveAttribute("y", "10");
  });
  expect(screen.getByTestId("segment-cursor").style.left).toBe("25%");
  rerender(<SegmentTimeline segments={segments} durationSeconds={1200} currentTime={null} loudness={[0, 100]} />);
  const small = screen.getByRole("img", { name: "음량 파형" });
  expect(small).toHaveAttribute("viewBox", "0 0 2 100");
  expect(small.querySelectorAll("rect")[0]).toHaveAttribute("height", "2");
  expect(small.querySelectorAll("rect")[0]).toHaveAttribute("y", "49");
  expect(small.querySelectorAll("rect")[1]).toHaveAttribute("height", "100");
  expect(small.querySelectorAll("rect")[1]).toHaveAttribute("y", "0");
});

it("polishes the block bar without loudness", () => {
  const segments: Segment[] = [
    { startTime: -10, endTime: 600, label: "singing", confidence: 0.5 },
    { startTime: 600, endTime: 1300, label: "talk", confidence: null },
    { startTime: -100, endTime: 0, label: "bgm", confidence: null },
    { startTime: 1200, endTime: 1300, label: "humming", confidence: null },
  ];
  render(<SegmentTimeline segments={segments} durationSeconds={1200} currentTime={null} loudness={null} />);
  const bar = screen.getByTestId("segment-bar");
  expect(bar).toHaveClass("h-14");
  expect(screen.queryByRole("img", { name: "음량 파형" })).not.toBeInTheDocument();
  const blocks = bar.querySelectorAll("span");
  expect(blocks).toHaveLength(2);
  blocks.forEach((block) => {
    expect(block).toHaveAttribute("aria-hidden", "true");
    expect(block).toHaveClass("absolute", "inset-y-0", "border-r", "border-surface-container");
    expect(block.style.width).toBe("50%");
  });
  expect(blocks[0]).toHaveStyle({ left: "0%" });
  expect(Number(blocks[0].style.opacity)).toBeCloseTo(0.725);
  expect(blocks[1]).toHaveStyle({ left: "50%", opacity: 1 });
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
