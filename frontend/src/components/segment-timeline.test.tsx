import { fireEvent, render, screen, within } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import type { Segment } from "@/lib/segments";
import type { Track } from "@/lib/tracks";
import { TOOLTIP } from "@/lib/waveform";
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

it("stacks overlapping blocks by priority and lists their labels", () => {
  const segments: Segment[] = [
    { startTime: 0, endTime: 600, label: "talk", confidence: null },
    { startTime: 300, endTime: 900, label: "singing", confidence: null },
  ];
  render(<SegmentTimeline segments={segments} durationSeconds={1200} currentTime={450} loudness={null} />);
  const bar = screen.getByTestId("segment-bar");
  const blocks = bar.querySelectorAll<HTMLSpanElement>("span.border-r");
  expect(blocks).toHaveLength(2);
  expect(blocks[0]).toHaveClass("bg-outline");
  expect(blocks[1]).toHaveClass("bg-secondary");
  expect(blocks[0].style.zIndex).toBe("1");
  expect(blocks[1].style.zIndex).toBe("4");
  expect(screen.getByTestId("segment-cursor")).toHaveClass("z-[5]");
  vi.spyOn(bar, "getBoundingClientRect").mockReturnValue(new DOMRect(0, 0, 400, 40));
  fireEvent.mouseMove(bar, { clientX: 150 });
  expect(screen.getByText("07:30 · 완곡 가창 + 대화/소통")).toBeInTheDocument();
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
  expect(tooltip).toHaveClass(`${TOOLTIP} translate-x-0 bg-surface-container-highest text-on-surface`, { exact: true });
  expect(tooltip.style.left).toBe("25%");
  fireEvent.mouseMove(bar, { clientX: 300 });
  expect(screen.getByText("15:00 · 미분류")).toBe(tooltip);
  expect(tooltip).toHaveClass("-translate-x-full");
  expect(tooltip.style.left).toBe("75%");
  fireEvent.mouseMove(bar, { clientX: -10 });
  expect(tooltip).toHaveTextContent("00:00 · 완곡 가창");
  expect(tooltip).toHaveClass("translate-x-0");
  expect(tooltip.style.left).toBe("0%");
  fireEvent.mouseMove(bar, { clientX: 410 });
  expect(tooltip).toHaveTextContent("20:00 · 미분류");
  expect(tooltip).toHaveClass("-translate-x-full");
  expect(tooltip.style.left).toBe("100%");
  fireEvent.mouseLeave(bar);
  expect(tooltip).not.toBeInTheDocument();

  fireEvent.click(screen.getByRole("button", { name: "확대" }));
  fireEvent.click(screen.getByRole("button", { name: "확대" }));
  fireEvent.change(screen.getByRole("slider", { name: "보기 위치" }), { target: { value: "600" } });
  rect.mockReturnValue(new DOMRect(100, 0, 400, 40));
  fireEvent.mouseMove(bar, { clientX: 300 });
  const centered = screen.getByText("12:30 · 미분류");
  expect(centered).toHaveClass("-translate-x-1/2");
  expect(centered.style.left).toBe("50%");
  fireEvent.mouseLeave(bar);
  rerender(<SegmentTimeline segments={segments} durationSeconds={7200} currentTime={null} />);
  fireEvent.mouseMove(bar, { clientX: 300 });
  expect(screen.getByText("00:25:00 · 미분류")).toBeInTheDocument();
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
  render(<SegmentTimeline segments={SEGMENTS} durationSeconds={1200} currentTime={null} loudness={null} />);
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
  expect(screen.queryByRole("img", { name: /음량 파형/ })).not.toBeInTheDocument();
  const blocks = screen.getByTestId("segment-bar").querySelectorAll("span");
  expect(blocks).toHaveLength(1);
  expect(blocks[0]).toHaveClass("bg-secondary");
  expect(blocks[0]).toHaveStyle({ left: "0%", width: "100%" });
  fireEvent.change(slider, { target: { value: "900" } });
  expect(ticks?.firstElementChild).toHaveTextContent("15:00");
  expect(ticks?.lastElementChild).toHaveTextContent("20:00");
  expect(slider).toHaveValue("900");
  const panned = screen.getByTestId("segment-bar").querySelectorAll("span");
  expect(panned).toHaveLength(2);
  expect(panned[0]).toHaveClass("bg-secondary/45");
  expect(panned[0].style.left).toBe("0%");
  expect(parseFloat(panned[0].style.width)).toBeCloseTo(100 / 3, 3);
  expect(panned[1]).toHaveClass("bg-surface-container-highest");
  expect(parseFloat(panned[1].style.left)).toBeCloseTo(100 / 3, 3);
  expect(parseFloat(panned[1].style.width)).toBeCloseTo(200 / 3, 3);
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
  const hint = screen.getByText("영상 길이 기준");
  expect(hint).toHaveClass("text-xs", "text-on-surface-variant");
  expect(hint.parentElement).toHaveClass("flex", "flex-col", "gap-2");
  expect(hint.previousElementSibling).toBe(shares);

  rerender(<SegmentTimeline segments={SEGMENTS} durationSeconds={2400} currentTime={null} />);
  expect(Array.from(container.querySelectorAll("dl > div")).map((cell) => cell.textContent?.replace(/\s/g, ""))).toEqual([
    "완곡가창25%", "짧은허밍/후렴4%", "대화/소통13%", "BGM8%", "미분류50%",
  ]);
});

it("shows shares of the video length with unclassified time", () => {
  const F1_SEGMENTS: Segment[] = [
    { label: "singing", startTime: 0, endTime: 5, confidence: null },
    { label: "singing", startTime: 8, endTime: 30, confidence: null },
    { label: "talk", startTime: 10, endTime: 15, confidence: null },
    { label: "bgm", startTime: 12, endTime: 14, confidence: null },
    { label: "talk", startTime: 14, endTime: 16, confidence: null },
    { label: "humming", startTime: 26, endTime: 27, confidence: null },
    { label: "bgm", startTime: 6, endTime: 7, confidence: null },
    { label: "talk", startTime: 6.5, endTime: 7.5, confidence: null },
  ]; // D = 25.4
  const almostFull: Segment[] = [{ ...SEGMENTS[0], endTime: 3599.9 }];
  const { container, rerender } = render(<SegmentTimeline segments={SEGMENTS} durationSeconds={1200} currentTime={null} />);
  for (const [segments, durationSeconds, expected] of [
    [SEGMENTS, 1200, ["완곡가창50%", "짧은허밍/후렴8%", "대화/소통25%", "BGM17%"]],
    [SEGMENTS, 2400, ["완곡가창25%", "짧은허밍/후렴4%", "대화/소통13%", "BGM8%", "미분류50%"]],
    [F1_SEGMENTS, 25.4, ["완곡가창88%", "짧은허밍/후렴0%", "대화/소통2%", "BGM4%", "미분류6%"]],
    [almostFull, 3600, ["완곡가창100%", "짧은허밍/후렴0%", "대화/소통0%", "BGM0%", "미분류0%"]],
    [SEGMENTS, null, ["완곡가창—", "짧은허밍/후렴—", "대화/소통—", "BGM—"]],
  ] as const) {
    rerender(<SegmentTimeline segments={segments} durationSeconds={durationSeconds} currentTime={null} />);
    const grid = container.querySelector("dl");
    const cells = Array.from(container.querySelectorAll("dl > div"));
    expect(cells.map((cell) => cell.textContent.replace(/\s/g, ""))).toEqual(expected);
    expect(grid).toHaveClass("grid", "grid-cols-2", "gap-2", expected.length === 5 ? "sm:grid-cols-5" : "sm:grid-cols-4");
    expect(grid?.nextElementSibling?.textContent).toBe(
      durationSeconds === null ? "영상 길이를 몰라 비율을 계산하지 않았어요" : "영상 길이 기준",
    );
    if (expected.length === 5) {
      expect(cells[4].querySelector('dt span[aria-hidden="true"]')).toHaveClass("size-2", "shrink-0", "rounded-full", "bg-outline-variant");
    }
  }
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
  const loudness = Array.from({ length: 1200 }, (_, i) => i < 600 ? 20 : 80);
  const props = { segments: SEGMENTS, durationSeconds: 1200, loudness };
  const { rerender } = render(<SegmentTimeline {...props} currentTime={300} />);
  expect(screen.queryByTestId("segment-bar")).not.toBeInTheDocument();
  expect(screen.queryByRole("img", { name: "음량 파형" })).not.toBeInTheDocument();
  expect(screen.queryByText(/이동해요/)).not.toBeInTheDocument();
  expect(screen.queryByRole("button", { name: "현재 위치 따라가기" })).not.toBeInTheDocument();

  function checkOverview() {
    const overview = screen.getByRole("img", { name: "전체 음량 파형" });
    expect(overview).toHaveAttribute("viewBox", "0 -24 240 148");
    const bars = overview.querySelectorAll("rect");
    expect(bars).toHaveLength(240);
    bars.forEach((bar, i) => {
      expect(parseFloat(bar.getAttribute("height")!)).toBeCloseTo(i < 120 ? 20 : 80, 3);
      expect(bar).toHaveClass(i < 120 ? "fill-secondary" : i < 180 ? "fill-outline" : i < 200 ? "fill-secondary/45" : "fill-surface-container-highest");
    });
  }

  function checkDetail(height: number, y: number) {
    const detail = screen.getByRole("img", { name: "상세 음량 파형" });
    expect(detail).toHaveAttribute("viewBox", "0 -24 600 148");
    const bars = detail.querySelectorAll("rect");
    expect(bars).toHaveLength(600);
    bars.forEach((bar) => {
      expect(parseFloat(bar.getAttribute("height")!)).toBeCloseTo(height, 3);
      expect(parseFloat(bar.getAttribute("y")!)).toBeCloseTo(y, 3);
    });
    return bars;
  }

  checkOverview();
  checkDetail(20, 40).forEach((bar) => expect(bar).toHaveClass("fill-secondary"));
  expect(parseFloat(screen.getByTestId("overview-cursor").style.left)).toBeCloseTo(25, 3);
  expect(parseFloat(screen.getByTestId("segment-cursor").style.left)).toBeCloseTo(50, 3);

  rerender(<SegmentTimeline {...props} currentTime={700} />);
  checkOverview();
  const bars = checkDetail(80, 10);
  expect(bars[0]).toHaveClass("fill-outline");
  expect(bars[299]).toHaveClass("fill-outline");
  expect(bars[300]).toHaveClass("fill-secondary/45");
  expect(bars[400]).toHaveClass("fill-surface-container-highest");
  expect(parseFloat(screen.getByTestId("overview-cursor").style.left)).toBeCloseTo(700 / 12, 3);
  expect(parseFloat(screen.getByTestId("segment-cursor").style.left)).toBeCloseTo(100 / 6, 3);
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

it("shows segment lanes and the unclassified legend with loudness", ({ onTestFinished }) => {
  vi.stubGlobal("ResizeObserver", undefined);
  onTestFinished(() => { vi.unstubAllGlobals(); });
  const props = { segments: SEGMENTS, durationSeconds: 3600, loudness: Array.from({ length: 3600 }, () => 50), onSeek: vi.fn() };
  const { rerender } = render(<SegmentTimeline {...props} currentTime={null} />);
  const lanes = screen.getByTestId("segment-lanes");
  expect(lanes.previousElementSibling).toBe(screen.getByTestId("waveform-overview"));
  expect(lanes.nextElementSibling).toBe(screen.getByTestId("waveform-detail").parentElement);

  function checkLanes(expected: ([number, number] | null)[]) {
    const rows = Array.from(screen.getByTestId("segment-lanes").querySelectorAll("[data-lane]"));
    expect(rows.map(row => row.getAttribute("data-lane"))).toEqual(["singing", "humming", "bgm", "talk"]);
    rows.forEach((row, i) => {
      const spans = row.querySelectorAll("span");
      const interval = expected[i];
      expect(spans).toHaveLength(interval ? 1 : 0);
      if (interval) {
        expect(parseFloat(spans[0].style.left)).toBeCloseTo(interval[0], 3);
        expect(parseFloat(spans[0].style.width)).toBeCloseTo(interval[1], 3);
      }
    });
  }

  const legend = () => within(screen.getByRole("list", { name: "범례" })).getAllByRole("listitem");
  const labels = ["완곡 가창", "짧은 허밍/후렴", "대화/소통", "BGM"];
  const colors = ["bg-secondary", "bg-secondary/45", "bg-outline", "bg-surface-container-highest", "bg-outline-variant"];
  const items = legend();
  expect(items.map(item => item.textContent)).toEqual([...labels, "미분류"]);
  items.forEach((item, i) => {
    expect(item.querySelector("span")).toHaveClass("size-2.5", "shrink-0", "rounded-full", colors[i]);
  });
  checkLanes([[0, 100], null, null, null]);
  rerender(<SegmentTimeline {...props} currentTime={1000} />);
  checkLanes([null, [0, 10], [10, 33.333], null]);
  rerender(<SegmentTimeline {...props} currentTime={1000} loudness={null} />);
  expect(legend().map(item => item.textContent)).toEqual(labels);
  expect(screen.queryByTestId("segment-lanes")).not.toBeInTheDocument();
});

it("assembles overview and detail waveforms with spans and following", () => {
  const props = { segments: SEGMENTS, durationSeconds: 3600, loudness: Array.from({ length: 3600 }, () => 50), onSeek: vi.fn() };
  const { rerender } = render(<SegmentTimeline {...props} currentTime={null} />);
  expect(screen.getByRole("img", { name: "전체 음량 파형" }).querySelectorAll("rect")).toHaveLength(240);
  expect(screen.getByRole("img", { name: "상세 음량 파형" }).querySelectorAll("rect")).toHaveLength(600);
  expect(screen.getByText("파형을 누르거나 끌어서 놓으면 그 시각으로 이동해요")).toBeInTheDocument();
  const follow = screen.getByRole("button", { name: "현재 위치 따라가기" });
  expect(follow).toHaveAttribute("aria-pressed", "true");
  expect(follow).toHaveClass(...BUTTON_OUTLINE_SM.split(" "));
  expect(follow.querySelector("svg")).toHaveClass("lucide-locate-fixed", ...ICON.split(" "));
  const zoomIn = screen.getByRole("button", { name: "확대" });
  const zoomOut = screen.getByRole("button", { name: "축소" });
  expect(screen.getByText("10분")).toHaveClass("text-xs", "tabular-nums", "text-on-surface-variant");
  const firstTick = () => screen.getByTestId("waveform-detail").nextElementSibling?.firstElementChild;
  fireEvent.click(zoomIn);
  expect(firstTick()).toHaveTextContent("00:02:30");
  expect(screen.getByText("5분")).toBeInTheDocument();
  expect(screen.queryByRole("slider", { name: "보기 위치" })).not.toBeInTheDocument();
  expect(screen.queryByText(/\d+×/)).not.toBeInTheDocument();
  for (const label of ["2분", "1분"]) {
    fireEvent.click(zoomIn);
    expect(screen.getByText(label)).toBeInTheDocument();
  }
  expect(zoomIn).toBeDisabled();
  for (const label of ["2분", "5분", "10분", "30분", "전체"]) {
    fireEvent.click(zoomOut);
    expect(screen.getByText(label)).toBeInTheDocument();
  }
  expect(zoomOut).toBeDisabled();
  fireEvent.click(zoomIn);
  fireEvent.click(zoomIn);
  rerender(<SegmentTimeline {...props} currentTime={1000} />);
  expect(firstTick()).toHaveTextContent("00:15:40");
  rerender(<SegmentTimeline {...props} currentTime={1700} />);
  expect(firstTick()).toHaveTextContent("00:27:20");

  const overview = screen.getByTestId("waveform-overview");
  overview.getBoundingClientRect = () => new DOMRect(0, 0, 360, 48);
  const captured = new Set<number>();
  overview.setPointerCapture = (id) => { captured.add(id); };
  overview.hasPointerCapture = (id) => captured.has(id);
  overview.releasePointerCapture = (id) => { captured.delete(id); };
  fireEvent.pointerDown(screen.getByTestId("overview-window"), { pointerId: 1, clientX: 180 });
  fireEvent.pointerMove(overview, { pointerId: 1, clientX: 160 });
  fireEvent.pointerUp(overview, { pointerId: 1, clientX: 160 });
  expect(follow).toHaveAttribute("aria-pressed", "false");
  expect(firstTick()).toHaveTextContent("00:24:00");
  rerender(<SegmentTimeline {...props} currentTime={2500} />);
  expect(firstTick()).toHaveTextContent("00:24:00");
  fireEvent.click(follow);
  expect(follow).toHaveAttribute("aria-pressed", "true");
  rerender(<SegmentTimeline {...props} currentTime={2520} />);
  expect(firstTick()).toHaveTextContent("00:41:00");
  expect(props.onSeek).not.toHaveBeenCalled();
});

it("shows the song under both waveforms and distinguishes candidates and chapters", () => {
  const song: Track = {
    id: 1, startTime: 10, endTime: 20, title: "별빛", artist: "하늘",
    note: null, confidence: null, kind: "song", method: "manual",
  };
  const tracks: Track[] = [
    song, { ...song, id: 2, startTime: 20, endTime: null, title: "바람", artist: null },
    { ...song, id: 3, startTime: 30, endTime: 40, kind: "chapter", title: "인사" },
    { ...song, id: 4, startTime: 40, endTime: 50, title: null, suggestions: [{ id: "x", title: "달빛", artist: "밤" }] },
    { ...song, id: 5, startTime: 50, endTime: 60, title: null },
  ];
  render(<SegmentTimeline segments={SEGMENTS} durationSeconds={1200} loudness={Array(1200).fill(60)} tracks={tracks} currentTime={null} />);
  for (const [id, width] of [["waveform-overview", 1200], ["waveform-detail", 600]] as const) {
    const root = screen.getByTestId(id);
    root.getBoundingClientRect = () => new DOMRect(10, 0, width, 60);
    const hover = (time: number) => fireEvent.pointerMove(root, { clientX: time + 10, buttons: 0, pointerType: "mouse" });
    hover(10);
    expect(root).toHaveTextContent("별빛 · 하늘");
    hover(20);
    expect(root).toHaveTextContent("바람");
    expect(root).not.toHaveTextContent("별빛");
    hover(30);
    expect(root).not.toHaveTextContent("인사");
    hover(45);
    expect(root).toHaveTextContent("후보 · 달빛 · 밤");
    hover(55);
    expect(root).toHaveTextContent("곡명 미확인");
    hover(65);
    expect(root).not.toHaveTextContent("곡명 미확인");
    fireEvent.pointerLeave(root);
    expect(root).not.toHaveTextContent("01:05");
  }
});

it("pages by half a view without seeking and clamps both ends", () => {
  const onSeek = vi.fn();
  render(<SegmentTimeline segments={SEGMENTS} durationSeconds={1200} loudness={Array(1200).fill(55)} currentTime={0} onSeek={onSeek} />);
  const prev = screen.getByRole("button", { name: "이전 구간" });
  const next = screen.getByRole("button", { name: "다음 구간" });
  expect(prev).toBeDisabled();
  fireEvent.click(next);
  expect(screen.getByTestId("overview-window")).toHaveStyle({ left: "25%" });
  expect(screen.getByRole("button", { name: "현재 위치 따라가기" })).toHaveAttribute("aria-pressed", "false");
  fireEvent.click(next);
  expect(next).toBeDisabled();
  fireEvent.click(prev);
  expect(screen.getByTestId("overview-window")).toHaveStyle({ left: "25%" });
  expect(onSeek).not.toHaveBeenCalled();
  for (const id of ["waveform-detail", "waveform-overview"]) {
    const root = screen.getByTestId(id);
    root.getBoundingClientRect = () => new DOMRect(0, 0, 300, 50);
    fireEvent.pointerMove(root, { buttons: 0, clientX: 300 });
    expect(root.querySelectorAll("rect[data-hovered]")).toHaveLength(1);
    expect(root.querySelector("rect:last-child")).toHaveAttribute("data-hovered");
    fireEvent.pointerLeave(root);
    expect(root.querySelector("[data-hovered]")).toBeNull();
  }
});

it("keeps wheel input inside a zoomed chart even at its ends", () => {
  const onSeek = vi.fn();
  render(<SegmentTimeline segments={SEGMENTS} durationSeconds={1200} loudness={Array(1200).fill(100)} currentTime={0} onSeek={onSeek} />);
  const detail = screen.getByTestId("waveform-detail");
  detail.getBoundingClientRect = () => new DOMRect(0, 0, 300, 100);
  fireEvent.pointerMove(detail, { buttons: 0, clientX: 150 });
  const wheel = (deltaY: number, options: WheelEventInit = {}) =>
    fireEvent.wheel(detail, { deltaY, cancelable: true, ...options });
  expect(wheel(100, { cancelable: false })).toBe(true);
  expect(detail).toHaveTextContent("05:00 ·");
  expect(wheel(100, { ctrlKey: true })).toBe(true);
  expect(wheel(100, { metaKey: true })).toBe(true);
  expect(wheel(0, { deltaX: 120 })).toBe(true);
  expect(wheel(100, { buttons: 1 })).toBe(true);
  expect(wheel(-1)).toBe(false);
  expect(fireEvent.wheel(screen.getByText("감지 구간"), { deltaY: 120 })).toBe(true);
  expect(wheel(1, { deltaX: 5 })).toBe(false);
  expect(detail).toHaveTextContent("10:00 ·");
  expect(wheel(1, { deltaMode: 1 })).toBe(false);
  expect(detail).toHaveTextContent("15:00 ·");
  expect(wheel(120)).toBe(false);
  expect(wheel(-120)).toBe(false);
  expect(detail).toHaveTextContent("10:00 ·");
  expect(onSeek).not.toHaveBeenCalled();
  fireEvent.click(screen.getByRole("button", { name: "축소" }));
  expect(wheel(120)).toBe(true);
});

it("updates the hovered timestamp on zoomed segment blocks", () => {
  render(<SegmentTimeline segments={SEGMENTS} durationSeconds={1200} currentTime={null} />);
  const bar = screen.getByTestId("segment-bar");
  bar.getBoundingClientRect = () => new DOMRect(0, 0, 300, 100);
  expect(fireEvent.wheel(bar, { deltaY: 100 })).toBe(true);
  fireEvent.click(screen.getByRole("button", { name: "확대" }));
  expect(fireEvent.wheel(bar, { deltaY: -100, cancelable: true })).toBe(false);
  fireEvent.mouseMove(bar, { clientX: 150 });
  fireEvent.wheel(bar, { deltaY: 100 });
  expect(bar).toHaveTextContent("10:00 ·");
});
